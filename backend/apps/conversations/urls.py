from rest_framework import decorators, serializers, views, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from django.urls import include, path

from apps.conversations.models import Conversation, Reply
from apps.conversations.services import process_inbound_reply
from apps.leads.models import Contact
from apps.simulation.services import get_or_create_clock


class ReplySerializer(serializers.ModelSerializer):
    contact_name = serializers.CharField(source="contact.full_name", read_only=True)

    class Meta:
        model = Reply
        fields = [
            "id", "conversation", "contact", "contact_name", "channel",
            "direction", "body", "classification", "confidence",
            "recommended_action", "drafted_response", "simulated_date", "created_at",
        ]


class ConversationSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)
    contact_name = serializers.CharField(source="contact.full_name", read_only=True)
    contact_email = serializers.CharField(source="contact.email", read_only=True)
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default=None)
    replies = ReplySerializer(many=True, read_only=True)

    class Meta:
        model = Conversation
        fields = [
            "id", "company", "company_name", "contact", "contact_name",
            "contact_email", "channel", "status", "assigned_to_name",
            "replies", "last_message_at", "created_at",
        ]


class ConversationViewSet(viewsets.ModelViewSet):
    serializer_class = ConversationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Conversation.objects.filter(workspace=self.request.user.workspace).select_related(
            "company", "contact", "assigned_to"
        ).prefetch_related("replies")

    @decorators.action(detail=True, methods=["post"], url_path="send-human-reply")
    def send_human_reply(self, request, pk=None):
        conv = self.get_object()
        body = (request.data.get("body") or "").strip()
        if not body:
            return Response({"detail": "Reply body is required."}, status=400)
        clock = get_or_create_clock(request.user.workspace)
        reply = Reply.objects.create(
            workspace=request.user.workspace,
            conversation=conv,
            contact=conv.contact,
            channel=conv.channel,
            direction=Reply.Direction.OUTBOUND,
            body=body,
            classification=Reply.Classification.POSITIVE,
            confidence=1.0,
            simulated_date=clock.current_date,
        )
        return Response(ReplySerializer(reply).data, status=201)


class SimulateReplyView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        contact_id = request.data.get("contact_id")
        body = (request.data.get("body") or "").strip()
        channel = request.data.get("channel", "email")
        if not contact_id or not body:
            return Response({"detail": "contact_id and body are required."}, status=400)
        contact = Contact.objects.filter(workspace=request.user.workspace, pk=contact_id).first()
        if not contact:
            return Response({"detail": "Contact not found."}, status=404)
        reply = process_inbound_reply(request.user.workspace, contact, body, channel=channel, actor=request.user)
        return Response(ReplySerializer(reply).data, status=201)


router = DefaultRouter()
router.register("conversations", ConversationViewSet, basename="conversations")

urlpatterns = [
    path("conversations/simulate-reply/", SimulateReplyView.as_view(), name="simulate-reply"),
    path("", include(router.urls)),
]
