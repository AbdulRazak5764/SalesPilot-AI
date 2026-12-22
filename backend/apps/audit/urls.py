from rest_framework import serializers, views
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.urls import path

from apps.audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            "id", "actor_label", "action", "entity_type", "entity_id",
            "severity", "summary", "metadata", "simulated_date", "created_at",
        ]


class AuditLogListView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = AuditLog.objects.filter(workspace=request.user.workspace)
        severity = request.query_params.get("severity")
        q = request.query_params.get("q")
        if severity:
            qs = qs.filter(severity=severity)
        if q:
            qs = qs.filter(summary__icontains=q) | qs.filter(action__icontains=q)
        return Response(AuditLogSerializer(qs[:200], many=True).data)


urlpatterns = [path("audit/", AuditLogListView.as_view(), name="audit-logs")]
