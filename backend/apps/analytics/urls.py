from django.utils import timezone
from rest_framework import decorators, serializers, views, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from django.urls import include, path

from apps.analytics.models import LearningRecommendation
from apps.analytics.services import build_analytics_summary
from apps.audit.models import AuditLog
from apps.audit.services import log_audit


class LearningRecommendationSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningRecommendation
        fields = [
            "id", "category", "title", "rationale", "suggested_change",
            "evidence_metrics", "status", "reviewed_at", "created_at",
        ]


class AnalyticsSummaryView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(build_analytics_summary(request.user.workspace))


class LearningRecommendationViewSet(viewsets.ModelViewSet):
    serializer_class = LearningRecommendationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return LearningRecommendation.objects.filter(workspace=self.request.user.workspace)

    @decorators.action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        rec = self.get_object()
        rec.status = LearningRecommendation.Status.APPROVED
        rec.reviewed_by = request.user
        rec.reviewed_at = timezone.now()
        rec.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        log_audit(
            request.user.workspace, "LEARNING_APPROVED", "LearningRecommendation",
            f"Human approved learning recommendation: {rec.title}",
            severity=AuditLog.Severity.SUCCESS, actor=request.user, entity_id=str(rec.id),
        )
        return Response(LearningRecommendationSerializer(rec).data)

    @decorators.action(detail=True, methods=["post"])
    def dismiss(self, request, pk=None):
        rec = self.get_object()
        rec.status = LearningRecommendation.Status.DISMISSED
        rec.reviewed_by = request.user
        rec.reviewed_at = timezone.now()
        rec.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        return Response(LearningRecommendationSerializer(rec).data)


router = DefaultRouter()
router.register("learning", LearningRecommendationViewSet, basename="learning")

urlpatterns = [
    path("analytics/", AnalyticsSummaryView.as_view(), name="analytics-summary"),
    path("", include(router.urls)),
]
