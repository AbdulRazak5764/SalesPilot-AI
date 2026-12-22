from rest_framework import decorators, serializers, views, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from django.urls import include, path

from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from apps.communications.providers import get_providers
from apps.pipeline.models import Meeting, PipelineAccount
from apps.simulation.services import get_or_create_clock


class PipelineAccountSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)
    industry = serializers.CharField(source="company.industry", read_only=True)
    is_paused_for_human = serializers.BooleanField(source="company.is_paused_for_human", read_only=True)
    contact_name = serializers.CharField(source="primary_contact.full_name", read_only=True, default="")
    owner_name = serializers.CharField(source="owner.full_name", read_only=True, default=None)

    class Meta:
        model = PipelineAccount
        fields = [
            "id", "company", "company_name", "industry", "is_paused_for_human",
            "primary_contact", "contact_name", "stage", "owner", "owner_name",
            "next_action", "notes", "updated_at",
        ]


class MeetingSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)
    contact_name = serializers.CharField(source="contact.full_name", read_only=True)
    contact_email = serializers.CharField(source="contact.email", read_only=True)
    owner_name = serializers.CharField(source="owner.full_name", read_only=True, default=None)

    class Meta:
        model = Meeting
        fields = [
            "id", "company", "company_name", "contact", "contact_name", "contact_email",
            "owner", "owner_name", "title", "scheduled_at", "duration_minutes",
            "status", "notes", "created_at",
        ]


class PipelineViewSet(viewsets.ModelViewSet):
    serializer_class = PipelineAccountSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return PipelineAccount.objects.filter(workspace=self.request.user.workspace).select_related(
            "company", "primary_contact", "owner"
        )

    def perform_update(self, serializer):
        acc = serializer.save()
        log_audit(
            self.request.user.workspace, "PIPELINE_UPDATED", "PipelineAccount",
            f"Account '{acc.company.name}' moved to stage '{acc.stage}'.",
            actor=self.request.user, entity_id=str(acc.id),
        )


class MeetingViewSet(viewsets.ModelViewSet):
    serializer_class = MeetingSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Meeting.objects.filter(workspace=self.request.user.workspace).select_related(
            "company", "contact", "owner"
        )

    def perform_create(self, serializer):
        mtg = serializer.save(workspace=self.request.user.workspace, owner=self.request.user)
        PipelineAccount.objects.filter(workspace=self.request.user.workspace, company=mtg.company).update(
            stage=PipelineAccount.Stage.MEETING_BOOKED,
            next_action=f"Prepare for meeting on {mtg.scheduled_at.strftime('%Y-%m-%d %H:%M UTC')}",
        )
        log_audit(
            self.request.user.workspace, "MEETING_BOOKED", "Meeting",
            f"Simulated meeting '{mtg.title}' booked with {mtg.contact.full_name} @ {mtg.company.name}.",
            severity=AuditLog.Severity.SUCCESS, actor=self.request.user, entity_id=str(mtg.id),
        )

    @decorators.action(detail=False, methods=["get"])
    def slots(self, request):
        clock = get_or_create_clock(request.user.workspace)
        return Response(get_providers()["meeting"].list_slots(clock.current_date))


router = DefaultRouter()
router.register("pipeline", PipelineViewSet, basename="pipeline")
router.register("meetings", MeetingViewSet, basename="meetings")

urlpatterns = [path("", include(router.urls))]
