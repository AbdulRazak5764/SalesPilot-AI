from django.utils import timezone
from rest_framework import decorators, serializers, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from django.urls import include, path

from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from apps.icp.models import ICP, ICPVersion


class ICPVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ICPVersion
        fields = ["id", "version_number", "snapshot", "change_note", "created_at"]


class ICPSerializer(serializers.ModelSerializer):
    versions = ICPVersionSerializer(many=True, read_only=True)
    approved_by_name = serializers.CharField(source="approved_by.full_name", read_only=True, default=None)

    class Meta:
        model = ICP
        fields = [
            "id", "name", "status", "target_industries", "company_size_min",
            "company_size_max", "buyer_personas", "pain_points", "buying_signals",
            "exclusions", "rationale", "current_version", "approved_by",
            "approved_by_name", "approved_at", "versions", "created_at", "updated_at",
        ]


class ICPViewSet(viewsets.ModelViewSet):
    serializer_class = ICPSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ICP.objects.filter(workspace=self.request.user.workspace).prefetch_related("versions")

    def perform_create(self, serializer):
        icp = serializer.save(workspace=self.request.user.workspace)
        ICPVersion.objects.create(
            icp=icp, version_number=1, snapshot=ICPSerializer(icp).data,
            change_note="Initial version", created_by=self.request.user,
        )

    def perform_update(self, serializer):
        icp = serializer.save()
        icp.current_version += 1
        icp.status = ICP.Status.PENDING
        icp.save(update_fields=["current_version", "status", "updated_at"])
        ICPVersion.objects.create(
            icp=icp, version_number=icp.current_version,
            snapshot={
                "name": icp.name,
                "target_industries": icp.target_industries,
                "company_size_min": icp.company_size_min,
                "company_size_max": icp.company_size_max,
                "buyer_personas": icp.buyer_personas,
                "pain_points": icp.pain_points,
                "buying_signals": icp.buying_signals,
            },
            change_note="Updated — awaiting re-approval",
            created_by=self.request.user,
        )

    @decorators.action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        icp = self.get_object()
        icp.status = ICP.Status.APPROVED
        icp.approved_by = request.user
        icp.approved_at = timezone.now()
        icp.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
        log_audit(
            request.user.workspace, "ICP_APPROVED", "ICP",
            f"Approved ICP '{icp.name}' (v{icp.current_version}).",
            severity=AuditLog.Severity.SUCCESS, actor=request.user, entity_id=str(icp.id),
        )
        return Response(ICPSerializer(icp).data)


router = DefaultRouter()
router.register("icp", ICPViewSet, basename="icp")

urlpatterns = [path("", include(router.urls))]
