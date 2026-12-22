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
        fields = ["id", "email", "full_name", "role", "workspace", "is_active", "created_at"]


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
        if User.objects.filter(email=email).exists():
            return Response({"detail": "Email already registered."}, status=400)
        ws = Workspace.objects.first()
        if not ws:
            ws = Workspace.objects.create(name="SalesPilot Workspace", slug="salespilot-default", is_demo=True)
            WorkspaceSettings.objects.create(workspace=ws)
            get_or_create_clock(ws)
        user = User.objects.create_user(email=email, password=password, full_name=full_name, workspace=ws, role=User.Role.REP)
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
        email = (request.data.get("email") or "").strip().lower()
        full_name = (request.data.get("full_name") or "").strip()
        role = request.data.get("role", User.Role.REP)
        password = request.data.get("password") or "DemoPass123!"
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
        obj, _ = WorkspaceSettings.objects.get_or_create(workspace=request.user.workspace)
        return Response(WorkspaceSettingsSerializer(obj).data)

    def patch(self, request):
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


urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/team/", TeamListView.as_view(), name="auth-team"),
    path("settings/", SettingsView.as_view(), name="workspace-settings"),
]
