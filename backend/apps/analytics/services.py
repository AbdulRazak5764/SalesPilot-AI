"""Database-driven analytics service (zero hardcoded numbers)."""

from collections import defaultdict
from django.db.models import Count, Q

from apps.campaigns.models import Message
from apps.communications.models import CommunicationEvent
from apps.conversations.models import Reply
from apps.leads.models import Lead
from apps.pipeline.models import Meeting, PipelineAccount


def build_analytics_summary(workspace) -> dict:
    leads_qs = Lead.objects.filter(workspace=workspace)
    msgs_qs = Message.objects.filter(workspace=workspace)
    events_qs = CommunicationEvent.objects.filter(workspace=workspace)
    replies_qs = Reply.objects.filter(workspace=workspace, direction=Reply.Direction.INBOUND)
    meetings_qs = Meeting.objects.filter(workspace=workspace)

    total_leads = leads_qs.count()
    qualified_leads = leads_qs.filter(status__in=[Lead.Status.QUALIFIED, Lead.Status.ACTIVE, Lead.Status.REPLIED, Lead.Status.HANDOFF]).count()
    disqualified_leads = leads_qs.filter(status=Lead.Status.DISQUALIFIED).count()
    suppressed_leads = leads_qs.filter(status=Lead.Status.SUPPRESSED).count()

    messages_drafted = msgs_qs.count()
    messages_approved = msgs_qs.filter(status__in=[Message.Status.APPROVED, Message.Status.SENT, Message.Status.MANUAL_COMPLETED]).count()
    messages_pending = msgs_qs.filter(status=Message.Status.PENDING_APPROVAL).count()
    messages_blocked = msgs_qs.filter(status=Message.Status.BLOCKED).count()

    sent_count = events_qs.filter(counts_as_touch=True).count()
    open_count = events_qs.filter(event_type=CommunicationEvent.EventType.OPENED).count()
    reply_count = replies_qs.count()
    positive_reply_count = replies_qs.filter(
        classification__in=[Reply.Classification.POSITIVE, Reply.Classification.MEETING_REQUEST]
    ).count()
    meetings_booked = meetings_qs.exclude(status=Meeting.Status.CANCELLED).count()

    def pct(n, d):
        return round((n / d) * 100, 1) if d else 0.0

    # Channel performance
    channel_rows = []
    for ch_key, ch_label in [("email", "Email"), ("linkedin_connect", "LinkedIn Connect"), ("linkedin_dm", "LinkedIn DM"), ("phone", "Phone")]:
        ch_sent = events_qs.filter(channel=ch_key, counts_as_touch=True).count()
        ch_open = events_qs.filter(channel=ch_key, event_type=CommunicationEvent.EventType.OPENED).count()
        ch_reply = replies_qs.filter(channel=ch_key).count()
        channel_rows.append({"channel": ch_label, "sent": ch_sent, "opened": ch_open, "replied": ch_reply})

    # Funnel
    funnel = [
        {"stage": "Total Leads", "count": total_leads},
        {"stage": "Qualified", "count": qualified_leads},
        {"stage": "Drafted", "count": messages_drafted},
        {"stage": "Sent", "count": sent_count},
        {"stage": "Opened", "count": open_count},
        {"stage": "Replied", "count": reply_count},
        {"stage": "Meetings", "count": meetings_booked},
    ]

    # Pain point performance
    pain_map = defaultdict(lambda: {"sent": 0, "blocked": 0, "drafted": 0})
    for m in msgs_qs.exclude(pain_point=""):
        key = m.pain_point[:45]
        pain_map[key]["drafted"] += 1
        if m.status in (Message.Status.SENT, Message.Status.MANUAL_COMPLETED):
            pain_map[key]["sent"] += 1
        if m.status == Message.Status.BLOCKED:
            pain_map[key]["blocked"] += 1
    pain_points = [{"pain_point": k, **v} for k, v in pain_map.items()]

    # Message idea performance
    idea_map = defaultdict(lambda: {"sent": 0, "drafted": 0})
    for m in msgs_qs.exclude(message_idea=""):
        idea_map[m.message_idea]["drafted"] += 1
        if m.status in (Message.Status.SENT, Message.Status.MANUAL_COMPLETED):
            idea_map[m.message_idea]["sent"] += 1
    message_ideas = [{"idea": k, **v} for k, v in idea_map.items()]

    # Industry performance
    industry_rows = list(
        leads_qs.values("company__industry")
        .annotate(count=Count("id"), qualified=Count("id", filter=Q(status=Lead.Status.QUALIFIED)))
        .order_by("-count")
    )
    industries = [
        {"industry": r["company__industry"] or "Other", "leads": r["count"], "qualified": r["qualified"]}
        for r in industry_rows
    ]

    # Activity by simulated date
    date_rows = list(
        events_qs.values("simulated_date")
        .annotate(
            sent=Count("id", filter=Q(counts_as_touch=True)),
            blocked=Count("id", filter=Q(event_type=CommunicationEvent.EventType.BLOCKED)),
            opened=Count("id", filter=Q(event_type=CommunicationEvent.EventType.OPENED)),
        )
        .order_by("simulated_date")
    )
    activity_timeline = [
        {"date": str(r["simulated_date"]), "sent": r["sent"], "opened": r["opened"], "blocked": r["blocked"]}
        for r in date_rows
    ]

    pipeline_counts = list(
        PipelineAccount.objects.filter(workspace=workspace)
        .values("stage")
        .annotate(count=Count("id"))
    )

    return {
        "kpis": {
            "total_leads": total_leads,
            "qualified_leads": qualified_leads,
            "disqualified_leads": disqualified_leads,
            "suppressed_leads": suppressed_leads,
            "messages_drafted": messages_drafted,
            "messages_approved": messages_approved,
            "messages_pending": messages_pending,
            "messages_blocked": messages_blocked,
            "sent_count": sent_count,
            "open_count": open_count,
            "reply_count": reply_count,
            "positive_reply_count": positive_reply_count,
            "meetings_booked": meetings_booked,
            "open_rate": pct(open_count, sent_count),
            "reply_rate": pct(reply_count, sent_count),
            "positive_reply_rate": pct(positive_reply_count, reply_count),
            "conversion_rate": pct(meetings_booked, total_leads),
        },
        "funnel": funnel,
        "channels": channel_rows,
        "pain_points": pain_points,
        "message_ideas": message_ideas,
        "industries": industries,
        "activity_timeline": activity_timeline,
        "pipeline_counts": pipeline_counts,
    }
