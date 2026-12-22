from rest_framework import serializers, views
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.urls import path

from apps.communications.models import CommunicationEvent


class CommunicationEventSerializer(serializers.ModelSerializer):
    contact_name = serializers.CharField(source="contact.full_name", read_only=True)
    contact_email = serializers.CharField(source="contact.email", read_only=True)
    company_name = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = CommunicationEvent
        fields = [
            "id", "campaign", "message", "company_name", "contact_name",
            "contact_email", "channel", "event_type", "counts_as_touch",
            "simulated_date", "message_idea", "pain_point", "detail",
            "metadata", "created_at",
        ]


class CommunicationEventListView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = CommunicationEvent.objects.filter(workspace=request.user.workspace).select_related("company", "contact")
        channel = request.query_params.get("channel")
        ev_type = request.query_params.get("event_type")
        if channel:
            qs = qs.filter(channel=channel)
        if ev_type:
            qs = qs.filter(event_type=ev_type)
        return Response(CommunicationEventSerializer(qs[:150], many=True).data)


urlpatterns = [path("communications/", CommunicationEventListView.as_view(), name="communications-list")]
