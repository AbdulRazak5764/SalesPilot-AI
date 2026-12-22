from django.core.management import call_command
from rest_framework import serializers, views
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.urls import path

from apps.campaigns.models import Message
from apps.communications.models import CommunicationEvent
from apps.conversations.services import process_inbound_reply
from apps.leads.models import Contact, SuppressionRecord
from apps.pipeline.models import Meeting
from apps.simulation.models import SimulationEvent
from apps.simulation.services import advance_clock, get_or_create_clock


class SimulationEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationEvent
        fields = ["id", "event_type", "description", "payload", "simulated_time", "created_at"]


class SimulationStatusView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        ws = request.user.workspace
        clock = get_or_create_clock(ws)
        events = SimulationEvent.objects.filter(workspace=ws)[:40]
        pending_approvals = Message.objects.filter(workspace=ws, status=Message.Status.PENDING_APPROVAL).count()
        pending_li = Message.objects.filter(workspace=ws, status=Message.Status.MANUAL_TASK).count()
        return Response({
            "clock": {
                "current_time": clock.current_time.isoformat(),
                "current_date": str(clock.current_date),
                "day_number": clock.day_number,
            },
            "pending_approvals": pending_approvals,
            "pending_linkedin_tasks": pending_li,
            "recent_events": SimulationEventSerializer(events, many=True).data,
        })


class SimulationAdvanceView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        days = int(request.data.get("days", 1))
        if days < 1 or days > 90:
            return Response({"detail": "days must be between 1 and 90."}, status=400)
        clock = advance_clock(request.user.workspace, days)
        return Response({
            "current_time": clock.current_time.isoformat(),
            "current_date": str(clock.current_date),
            "day_number": clock.day_number,
        })


class SimulationTriggerEventView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ws = request.user.workspace
        clock = get_or_create_clock(ws)
        event_type = request.data.get("event_type", "")
        contact_id = request.data.get("contact_id")
        note = request.data.get("body", "")

        contact = Contact.objects.filter(workspace=ws, pk=contact_id).first() if contact_id else Contact.objects.filter(workspace=ws).first()
        if not contact:
            return Response({"detail": "No fictional contact found to simulate."}, status=400)

        if event_type == "email_open":
            ev = CommunicationEvent.objects.create(
                workspace=ws, company=contact.company, contact=contact, channel="email",
                event_type=CommunicationEvent.EventType.OPENED, counts_as_touch=False,
                simulated_date=clock.current_date, detail=f"Simulated email opened by {contact.full_name}.",
            )
            desc = f"Simulated email open by {contact.full_name}"
        elif event_type in ("positive_reply", "negative_reply", "objection_reply", "unsubscribe_reply", "meeting_reply"):
            sample_bodies = {
                "positive_reply": "Sounds good — we are very interested in seeing how HireFlow AI organizes screening workflows!",
                "negative_reply": "Thanks for reaching out, not interested right now.",
                "objection_reply": "We are too busy with hiring this quarter and already use spreadsheets.",
                "unsubscribe_reply": "Please unsubscribe me from future emails.",
                "meeting_reply": "Happy to chat! Can we schedule a call next Tuesday?",
            }
            cls_map = {
                "positive_reply": "positive",
                "negative_reply": "negative",
                "objection_reply": "objection",
                "unsubscribe_reply": "unsubscribe",
                "meeting_reply": "meeting_request",
            }
            reply = process_inbound_reply(
                ws, contact, note or sample_bodies[event_type],
                channel="email", forced_classification=cls_map[event_type], actor=request.user,
            )
            desc = f"Simulated {reply.classification} reply from {contact.full_name}"
        elif event_type == "email_bounce":
            SuppressionRecord.objects.get_or_create(
                workspace=ws, email=contact.email.lower(),
                defaults={"company_name": contact.company.name, "reason": SuppressionRecord.Reason.BOUNCED, "notes": "Simulated hard bounce."},
            )
            CommunicationEvent.objects.create(
                workspace=ws, company=contact.company, contact=contact, channel="email",
                event_type=CommunicationEvent.EventType.BOUNCED, counts_as_touch=False,
                simulated_date=clock.current_date, detail=f"Simulated hard bounce for {contact.email}. Added to DNC.",
            )
            desc = f"Simulated bounce for {contact.email} (suppressed)"
        elif event_type == "linkedin_accept":
            CommunicationEvent.objects.create(
                workspace=ws, company=contact.company, contact=contact, channel="linkedin_connect",
                event_type=CommunicationEvent.EventType.LINKEDIN_ACCEPTED, counts_as_touch=False,
                simulated_date=clock.current_date, detail=f"{contact.full_name} accepted your manual LinkedIn connection request.",
            )
            desc = f"Simulated LinkedIn acceptance by {contact.full_name}"
        elif event_type == "missed_meeting":
            mtg = Meeting.objects.filter(workspace=ws, status=Meeting.Status.BOOKED).first()
            if mtg:
                mtg.status = Meeting.Status.MISSED
                mtg.save(update_fields=["status", "updated_at"])
                desc = f"Marked meeting '{mtg.title}' as missed."
            else:
                desc = "No booked meeting found to mark missed."
        else:
            return Response({"detail": f"Unsupported simulation event_type: {event_type}"}, status=400)

        SimulationEvent.objects.create(
            workspace=ws,
            event_type=event_type if event_type in dict(SimulationEvent.EventType.choices) else SimulationEvent.EventType.EMAIL_REPLY,
            description=desc,
            payload={"contact_id": str(contact.id), "contact": contact.email},
            simulated_time=clock.current_time,
        )
        return Response({"status": "ok", "description": desc})


class SimulationResetView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        call_command("seed_hireflow", "--reset")
        return Response({"status": "reset_complete", "detail": "HireFlow AI demo environment reset."})


urlpatterns = [
    path("simulation/", SimulationStatusView.as_view(), name="sim-status"),
    path("simulation/advance/", SimulationAdvanceView.as_view(), name="sim-advance"),
    path("simulation/trigger/", SimulationTriggerEventView.as_view(), name="sim-trigger"),
    path("simulation/reset/", SimulationResetView.as_view(), name="sim-reset"),
]
