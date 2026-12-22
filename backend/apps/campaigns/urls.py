from django.utils import timezone
from rest_framework import decorators, serializers, views, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from django.urls import include, path

from apps.accounts.models import WorkspaceSettings
from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from apps.campaigns.models import Approval, Campaign, Message, MessageVersion
from apps.communications.guard import CommunicationGuard
from apps.leads.models import Lead


class MessageVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageVersion
        fields = ["id", "version_number", "subject", "body", "edit_note", "created_at"]


class ApprovalSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(source="reviewer.full_name", read_only=True, default="System")

    class Meta:
        model = Approval
        fields = ["id", "message", "message_version", "decision", "reviewer_name", "note", "is_batch", "created_at"]


class MessageSerializer(serializers.ModelSerializer):
    contact_name = serializers.CharField(source="contact.full_name", read_only=True)
    contact_email = serializers.CharField(source="contact.email", read_only=True)
    company_name = serializers.CharField(source="company.name", read_only=True)
    campaign_name = serializers.CharField(source="campaign.name", read_only=True)
    linkedin_url = serializers.CharField(source="contact.linkedin_url", read_only=True)
    phone = serializers.CharField(source="contact.phone", read_only=True)
    versions = MessageVersionSerializer(many=True, read_only=True)

    class Meta:
        model = Message
        fields = [
            "id", "campaign", "campaign_name", "company", "company_name",
            "contact", "contact_name", "contact_email", "linkedin_url", "phone",
            "channel", "status", "current_version", "subject", "body",
            "message_idea", "pain_point", "cited_fact_codes", "scheduled_day",
            "blocked_reason", "sent_at", "sent_simulated_date", "outcome",
            "versions", "created_at", "updated_at",
        ]


class CampaignSerializer(serializers.ModelSerializer):
    messages_count = serializers.IntegerField(source="messages.count", read_only=True)
    icp_name = serializers.CharField(source="icp.name", read_only=True, default=None)

    class Meta:
        model = Campaign
        fields = [
            "id", "name", "description", "icp", "icp_name", "mode", "status",
            "daily_limit", "total_limit", "auto_mode_confirmed_at",
            "messages_count", "created_at", "updated_at",
        ]


class CampaignViewSet(viewsets.ModelViewSet):
    serializer_class = CampaignSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Campaign.objects.filter(workspace=self.request.user.workspace)

    def perform_create(self, serializer):
        serializer.save(workspace=self.request.user.workspace, created_by=self.request.user)

    @decorators.action(detail=True, methods=["post"], url_path="toggle-mode")
    def toggle_mode(self, request, pk=None):
        campaign = self.get_object()
        mode = request.data.get("mode", Campaign.Mode.APPROVAL_FIRST)
        settings_obj, _ = WorkspaceSettings.objects.get_or_create(workspace=request.user.workspace)
        if mode == Campaign.Mode.AUTOMATIC and not settings_obj.auto_mode_allowed:
            return Response(
                {"detail": "Automatic mode is disabled in Workspace Settings. Enable it first."},
                status=400,
            )
        campaign.mode = mode
        campaign.auto_mode_confirmed_at = timezone.now() if mode == Campaign.Mode.AUTOMATIC else None
        campaign.save(update_fields=["mode", "auto_mode_confirmed_at", "updated_at"])
        log_audit(
            request.user.workspace, "CAMPAIGN_MODE_CHANGED", "Campaign",
            f"Campaign '{campaign.name}' switched to {mode}.",
            actor=request.user, entity_id=str(campaign.id),
        )
        return Response(CampaignSerializer(campaign).data)

    @decorators.action(detail=True, methods=["post"], url_path="generate-drafts")
    def generate_drafts(self, request, pk=None):
        from apps.agents.services import SalesOrchestrator
        campaign = self.get_object()
        channel = request.data.get("channel", Message.Channel.EMAIL)
        lead_ids = request.data.get("lead_ids")
        if lead_ids:
            leads = list(Lead.objects.filter(workspace=request.user.workspace, id__in=lead_ids))
        else:
            leads = list(Lead.objects.filter(workspace=request.user.workspace, status=Lead.Status.QUALIFIED)[:6])
        result = SalesOrchestrator(request.user.workspace).run_outreach_drafting(campaign, leads, channel=channel)
        return Response(result)


class OutreachViewSet(viewsets.ModelViewSet):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        qs = Message.objects.filter(workspace=self.request.user.workspace).select_related(
            "campaign", "company", "contact"
        ).prefetch_related("versions")
        status_f = self.request.query_params.get("status")
        channel_f = self.request.query_params.get("channel")
        if status_f:
            qs = qs.filter(status=status_f)
        if channel_f:
            qs = qs.filter(channel=channel_f)
        return qs

    def partial_update(self, request, *args, **kwargs):
        """Editing a message creates a new version and forces fresh human approval."""
        msg = self.get_object()
        new_subject = request.data.get("subject", msg.subject)
        new_body = request.data.get("body", msg.body)
        if new_subject != msg.subject or new_body != msg.body:
            msg.subject = new_subject
            msg.body = new_body
            msg.current_version += 1
            if msg.channel in (Message.Channel.LINKEDIN_CONNECT, Message.Channel.LINKEDIN_DM):
                msg.status = Message.Status.MANUAL_TASK
            else:
                msg.status = Message.Status.PENDING_APPROVAL
            msg.blocked_reason = ""
            msg.save()
            MessageVersion.objects.create(
                message=msg,
                version_number=msg.current_version,
                subject=msg.subject,
                body=msg.body,
                edited_by=request.user,
                edit_note=request.data.get("edit_note", "Edited by human — re-approval required"),
            )
            log_audit(
                request.user.workspace, "MESSAGE_EDITED", "Message",
                f"Message to {msg.contact.full_name} edited to v{msg.current_version}; approval reset.",
                severity=AuditLog.Severity.WARNING, actor=request.user, entity_id=str(msg.id),
            )
        return Response(MessageSerializer(msg).data)

    @decorators.action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        msg = self.get_object()
        supp = CommunicationGuard.is_suppressed(request.user.workspace, email=msg.contact.email, domain=msg.company.domain)
        if supp:
            return Response(
                {"detail": f"Cannot approve: {msg.contact.email} is on the Do Not Contact list ({supp.get_reason_display()})."},
                status=400,
            )
        ok, reason = CommunicationGuard.check_no_invention(
            request.user.workspace, f"{msg.subject}\n{msg.body}", msg.cited_fact_codes
        )
        if not ok:
            return Response({"detail": f"Cannot approve — No-Invention guard: {reason}"}, status=400)

        Approval.objects.create(
            workspace=request.user.workspace,
            message=msg,
            message_version=msg.current_version,
            decision=Approval.Decision.APPROVED,
            reviewer=request.user,
            note=request.data.get("note", ""),
        )
        msg.status = Message.Status.APPROVED
        msg.blocked_reason = ""
        msg.save(update_fields=["status", "blocked_reason", "updated_at"])
        log_audit(
            request.user.workspace, "MESSAGE_APPROVED", "Message",
            f"Approved v{msg.current_version} for {msg.contact.full_name} ({msg.channel}).",
            severity=AuditLog.Severity.SUCCESS, actor=request.user, entity_id=str(msg.id),
        )
        return Response(MessageSerializer(msg).data)

    @decorators.action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        msg = self.get_object()
        Approval.objects.create(
            workspace=request.user.workspace,
            message=msg,
            message_version=msg.current_version,
            decision=Approval.Decision.REJECTED,
            reviewer=request.user,
            note=request.data.get("note", "Rejected by human reviewer."),
        )
        msg.status = Message.Status.REJECTED
        msg.save(update_fields=["status", "updated_at"])
        log_audit(
            request.user.workspace, "MESSAGE_REJECTED", "Message",
            f"Rejected v{msg.current_version} for {msg.contact.full_name}.",
            severity=AuditLog.Severity.WARNING, actor=request.user, entity_id=str(msg.id),
        )
        return Response(MessageSerializer(msg).data)

    @decorators.action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        msg = self.get_object()
        allow_manual_li = bool(request.data.get("manual_linkedin_completed", False))
        is_auto = bool(request.data.get("automated", False))
        res = CommunicationGuard.send_message(
            msg,
            is_automated_attempt=is_auto,
            allow_manual_linkedin=allow_manual_li,
            actor=request.user,
        )
        msg.refresh_from_db()
        return Response(
            {
                "allowed": res.allowed,
                "rule": res.rule,
                "reason": res.reason,
                "checks_passed": res.checks_passed,
                "message": MessageSerializer(msg).data,
            },
            status=200 if res.allowed else 400,
        )


class BatchApproveView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ids = request.data.get("message_ids", [])
        approved, blocked = [], []
        for msg in Message.objects.filter(workspace=request.user.workspace, id__in=ids):
            supp = CommunicationGuard.is_suppressed(request.user.workspace, email=msg.contact.email, domain=msg.company.domain)
            if supp:
                blocked.append({"id": str(msg.id), "reason": f"DNC ({supp.get_reason_display()})"})
                continue
            ok, reason = CommunicationGuard.check_no_invention(
                request.user.workspace, f"{msg.subject}\n{msg.body}", msg.cited_fact_codes
            )
            if not ok:
                blocked.append({"id": str(msg.id), "reason": reason})
                continue
            Approval.objects.create(
                workspace=request.user.workspace, message=msg,
                message_version=msg.current_version, decision=Approval.Decision.APPROVED,
                reviewer=request.user, is_batch=True,
            )
            msg.status = Message.Status.APPROVED
            msg.save(update_fields=["status", "updated_at"])
            approved.append(str(msg.id))
        return Response({"approved": approved, "blocked": blocked})


class ApprovalHistoryView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Approval.objects.filter(workspace=request.user.workspace).select_related("reviewer")[:100]
        return Response(ApprovalSerializer(qs, many=True).data)


router = DefaultRouter()
router.register("campaigns", CampaignViewSet, basename="campaigns")
router.register("outreach", OutreachViewSet, basename="outreach")

urlpatterns = [
    path("approvals/", ApprovalHistoryView.as_view(), name="approvals-history"),
    path("approvals/batch/", BatchApproveView.as_view(), name="approvals-batch"),
    path("", include(router.urls)),
]
