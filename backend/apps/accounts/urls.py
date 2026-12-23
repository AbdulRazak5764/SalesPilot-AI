from rest_framework import serializers, status, views
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.urls import path

from apps.accounts.models import User, Workspace, WorkspaceSettings
from apps.audit.services import log_audit
from apps.simulation.services import get_or_create_clock


class WorkspaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ["id", "name", "slug", "is_demo", "created_at"]


class UserSerializer(serializers.ModelSerializer):
    workspace = WorkspaceSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "full_name", "role", "workspace", "is_active",
            "onboarding_completed", "onboarding_step", "onboarding_data",
            "onboarding_completed_at", "created_at",
        ]


class WorkspaceSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkspaceSettings
        fields = [
            "id", "daily_send_limit", "monthly_send_limit", "default_campaign_limit",
            "one_touch_per_day", "require_human_approval", "strict_no_invention",
            "auto_mode_allowed", "simulation_only", "llm_provider", "llm_model", "updated_at",
        ]


class LoginView(views.APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        user = authenticate(request, email=email, password=password)
        if not user:
            return Response({"detail": "Invalid email or password."}, status=status.HTTP_401_UNAUTHORIZED)
        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
        })


class RegisterView(views.APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        full_name = (request.data.get("full_name") or "").strip()
        if not email or not password or not full_name:
            return Response({"detail": "email, password, and full_name are required."}, status=400)
        if User.objects.filter(email__iexact=email).exists():
            return Response({"detail": "Email already registered."}, status=400)
        # SECURITY FIX #1: NEVER attach newly registered users to an existing workspace!
        user = User.objects.create_user(
            email=email,
            password=password,
            full_name=full_name,
            workspace=None,
            role=User.Role.OWNER,
            email_verified=False,
            onboarding_completed=False,
            onboarding_step=1,
        )
        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
        }, status=201)


class MeView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class TeamListView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        users = User.objects.filter(workspace=request.user.workspace).order_by("created_at")
        return Response(UserSerializer(users, many=True).data)

    def post(self, request):
        import secrets
        # SECURITY FIX #2: Only workspace OWNER may invite/create team members
        if request.user.role != User.Role.OWNER:
            return Response({"detail": "Only a workspace Owner may add team members."}, status=403)
        if not request.user.workspace_id:
            return Response({"detail": "Create a workspace first."}, status=400)
        email = (request.data.get("email") or "").strip().lower()
        full_name = (request.data.get("full_name") or "").strip()
        role = request.data.get("role", User.Role.REP)
        password = (request.data.get("password") or "").strip() or secrets.token_urlsafe(16)
        if not email or not full_name:
            return Response({"detail": "email and full_name are required."}, status=400)
        if User.objects.filter(email=email).exists():
            return Response({"detail": "Team member email already exists."}, status=400)
        member = User.objects.create_user(
            email=email, full_name=full_name, role=role, password=password, workspace=request.user.workspace
        )
        log_audit(
            request.user.workspace, "TEAM_MEMBER_ADDED", "User",
            f"Added team member {member.full_name} ({member.role}).",
            actor=request.user, entity_id=str(member.id),
        )
        return Response(UserSerializer(member).data, status=201)


class SettingsView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.workspace_id:
            return Response({"detail": "Create a workspace first."}, status=400)
        obj, _ = WorkspaceSettings.objects.get_or_create(workspace=request.user.workspace)
        return Response(WorkspaceSettingsSerializer(obj).data)

    def patch(self, request):
        # SECURITY FIX #2: Only workspace OWNER may change safety rules & limits
        if not request.user.workspace_id:
            return Response({"detail": "Create a workspace first."}, status=400)
        if request.user.role != User.Role.OWNER:
            return Response({"detail": "Only a workspace Owner may modify safety settings."}, status=403)
        obj, _ = WorkspaceSettings.objects.get_or_create(workspace=request.user.workspace)
        ser = WorkspaceSettingsSerializer(obj, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        log_audit(
            request.user.workspace, "SETTINGS_UPDATED", "WorkspaceSettings",
            f"Updated workspace safety/limit settings (daily={obj.daily_send_limit}, monthly={obj.monthly_send_limit}, auto_allowed={obj.auto_mode_allowed}).",
            actor=request.user, entity_id=str(obj.id),
        )
        return Response(ser.data)


class OnboardingView(views.APIView):
    """Persistent 7-step first-time user onboarding API."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.communications.providers import get_provider_status
        u = request.user
        return Response({
            "onboarding_completed": u.onboarding_completed,
            "onboarding_step": u.onboarding_step,
            "onboarding_data": u.onboarding_data or {},
            "onboarding_completed_at": u.onboarding_completed_at,
            "integrations": get_provider_status(),
        })

    def patch(self, request):
        u = request.user
        step = request.data.get("onboarding_step")
        data = request.data.get("onboarding_data")
        if step is not None:
            u.onboarding_step = max(1, min(7, int(step)))
        if isinstance(data, dict):
            merged = dict(u.onboarding_data or {})
            merged.update(data)
            u.onboarding_data = merged
        u.save(update_fields=["onboarding_step", "onboarding_data", "updated_at"])
        return Response({
            "onboarding_completed": u.onboarding_completed,
            "onboarding_step": u.onboarding_step,
            "onboarding_data": u.onboarding_data,
        })


class OnboardingCompleteView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from django.utils import timezone
        from apps.business.models import BusinessProfile, KnowledgeFact
        from apps.communications.recipient_guard import is_valid_email, is_valid_phone

        u = request.user
        if not u.workspace_id:
            return Response({"detail": "Create a workspace before completing onboarding."}, status=400)
        data = dict(u.onboarding_data or {})
        if isinstance(request.data.get("onboarding_data"), dict):
            data.update(request.data["onboarding_data"])

        # Validate test recipients if provided
        test_email = (data.get("test_email") or "").strip()
        test_phone = (data.get("test_phone") or "").strip()
        # FIX #6: Never allow empty onboarding to complete and unlock outbound sending!
        biz_name = (data.get("business_name") or "").strip()
        desc = (data.get("description") or "").strip()
        approved_fact = (data.get("approved_fact") or "").strip()
        if not biz_name or not desc or not approved_fact:
            return Response(
                {"detail": "Onboarding requires business_name, description, and at least one approved_fact before outbound sending is unlocked."},
                status=400,
            )

        if test_email and not is_valid_email(test_email):
            return Response({"detail": f"Invalid test email address: '{test_email}'."}, status=400)
        if test_phone and not is_valid_phone(test_phone):
            return Response({"detail": f"Invalid test phone number (use E.164 like +14155550100): '{test_phone}'."}, status=400)

        # Persist business profile, approved fact & limits ONLY for workspace OWNER
        # (prevents REP from overwriting business profile, injecting approved facts, or raising limits)
        if u.role == User.Role.OWNER:
            BusinessProfile.objects.update_or_create(
                workspace=u.workspace,
                defaults={
                    "name": biz_name,
                    "industry": data.get("industry", "B2B Software"),
                    "website": data.get("website", ""),
                    "description": desc,
                    "value_proposition": data.get("value_proposition", ""),
                },
            )

            KnowledgeFact.objects.get_or_create(
                workspace=u.workspace,
                fact_code="ONB-001",
                defaults={
                    "category": KnowledgeFact.Category.CAPABILITY,
                    "statement": approved_fact,
                    "is_approved": True,
                },
            )

            ws_settings, _ = WorkspaceSettings.objects.get_or_create(workspace=u.workspace)
            if data.get("daily_send_limit"):
                ws_settings.daily_send_limit = max(1, min(1000, int(data["daily_send_limit"])))
            if data.get("monthly_send_limit"):
                ws_settings.monthly_send_limit = max(1, min(10000, int(data["monthly_send_limit"])))
            ws_settings.require_human_approval = True
            ws_settings.save()

        u.onboarding_data = data
        u.onboarding_step = 7
        u.onboarding_completed = True
        u.onboarding_completed_at = timezone.now()
        u.save(update_fields=["onboarding_data", "onboarding_step", "onboarding_completed", "onboarding_completed_at", "updated_at"])

        log_audit(
            u.workspace, "ONBOARDING_COMPLETED", "User",
            f"{u.full_name} completed 7-step first-time setup. Sandbox outbound unlocked (Rule 9 active).",
            actor=u, entity_id=str(u.id),
        )
        return Response({
            "onboarding_completed": True,
            "onboarding_completed_at": u.onboarding_completed_at,
            "user": UserSerializer(u).data,
        })


class IntegrationsStatusView(views.APIView):
    """Returns safe, secret-free integration & Rule 9 allowlist status."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.communications.providers import get_provider_status
        return Response(get_provider_status())


urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/team/", TeamListView.as_view(), name="auth-team"),
    path("settings/", SettingsView.as_view(), name="workspace-settings"),
    path("onboarding/", OnboardingView.as_view(), name="onboarding"),
    path("onboarding/complete/", OnboardingCompleteView.as_view(), name="onboarding-complete"),
    path("integrations/", IntegrationsStatusView.as_view(), name="integrations-status"),
]
