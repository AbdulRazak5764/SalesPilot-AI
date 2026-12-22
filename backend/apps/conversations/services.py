"""
Handles incoming replies (from Email/LinkedIn/Phone simulations):
  - Classifies reply using ReplyIntelligenceAgent
  - Stops contact sequence on ANY reply
  - Pauses entire account and assigns human owner on POSITIVE / MEETING_REQUEST reply
  - Adds to SuppressionRecord on UNSUBSCRIBE
  - Updates PipelineAccount stage and writes AuditLog
"""

from django.db import transaction

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from apps.campaigns.models import CampaignLead
from apps.communications.models import CommunicationEvent
from apps.conversations.models import Conversation, Reply
from apps.leads.models import Lead, SuppressionRecord
from apps.pipeline.models import PipelineAccount
from apps.simulation.services import get_or_create_clock


@transaction.atomic
def process_inbound_reply(
    workspace,
    contact,
    body: str,
    *,
    channel: str = "email",
    forced_classification: str | None = None,
    actor=None,
) -> Reply:
    from apps.agents.services import ReplyIntelligenceAgent

    clock = get_or_create_clock(workspace)
    company = contact.company

    agent = ReplyIntelligenceAgent(workspace)
    intel = agent.run(body=body, contact_name=contact.full_name, company_name=company.name)
    classification = forced_classification or intel["classification"]

    conversation, _ = Conversation.objects.get_or_create(
        workspace=workspace,
        company=company,
        contact=contact,
        channel=channel,
        defaults={"status": Conversation.Status.OPEN},
    )

    reply = Reply.objects.create(
        workspace=workspace,
        conversation=conversation,
        contact=contact,
        channel=channel,
        direction=Reply.Direction.INBOUND,
        body=body,
        classification=classification,
        confidence=intel["confidence"],
        recommended_action=intel["recommended_action"],
        drafted_response=intel["drafted_response"],
        simulated_date=clock.current_date,
    )

    CommunicationEvent.objects.create(
        workspace=workspace,
        company=company,
        contact=contact,
        channel=channel,
        event_type=CommunicationEvent.EventType.REPLIED,
        counts_as_touch=False,
        simulated_date=clock.current_date,
        detail=f"Reply classified as '{classification}': {body[:120]}",
        metadata={"classification": classification, "reply_id": str(reply.id)},
    )

    # RULE 3: ANY reply immediately pauses the contact sequence
    contact.sequence_paused = True
    contact.pause_reason = f"Replied ({classification}) on {clock.current_date}"
    contact.save(update_fields=["sequence_paused", "pause_reason", "updated_at"])

    CampaignLead.objects.filter(lead__contact=contact).update(
        is_paused=True,
        pause_reason=f"Contact replied ({classification})",
    )

    lead = Lead.objects.filter(workspace=workspace, contact=contact).first()
    owner = actor or User.objects.filter(workspace=workspace, role=User.Role.OWNER).first()

    pipeline_acc, _ = PipelineAccount.objects.get_or_create(
        workspace=workspace,
        company=company,
        defaults={"primary_contact": contact, "owner": owner},
    )

    if classification in (Reply.Classification.POSITIVE, Reply.Classification.MEETING_REQUEST):
        # RULE 3 (account-level): positive reply hands WHOLE account to a human
        company.is_paused_for_human = True
        company.paused_reason = f"Positive reply from {contact.full_name} — human handoff active"
        company.save(update_fields=["is_paused_for_human", "paused_reason", "updated_at"])

        CampaignLead.objects.filter(lead__company=company).update(
            is_paused=True,
            pause_reason="Account paused for human handoff (positive reply)",
        )
        conversation.status = Conversation.Status.NEEDS_HUMAN
        conversation.assigned_to = owner
        conversation.save(update_fields=["status", "assigned_to", "last_message_at"])

        pipeline_acc.stage = (
            PipelineAccount.Stage.MEETING_REQUESTED
            if classification == Reply.Classification.MEETING_REQUEST
            else PipelineAccount.Stage.INTERESTED
        )
        pipeline_acc.owner = owner
        pipeline_acc.next_action = f"Human follow-up: review reply from {contact.full_name} & book meeting"
        pipeline_acc.save(update_fields=["stage", "owner", "next_action", "updated_at"])

        if lead:
            lead.status = Lead.Status.HANDOFF
            lead.save(update_fields=["status", "updated_at"])

        log_audit(
            workspace,
            action="HUMAN_HANDOFF_TRIGGERED",
            entity_type="Company",
            entity_id=str(company.id),
            summary=f"Positive reply from {contact.full_name} paused ALL outreach for {company.name} and assigned to {owner.full_name if owner else 'owner'}.",
            severity=AuditLog.Severity.SUCCESS,
            actor=actor,
        )
    elif classification == Reply.Classification.UNSUBSCRIBE:
        SuppressionRecord.objects.get_or_create(
            workspace=workspace,
            email=contact.email.lower(),
            defaults={
                "domain": "",
                "company_name": company.name,
                "reason": SuppressionRecord.Reason.UNSUBSCRIBED,
                "notes": f"Auto-added from inbound unsubscribe reply on {clock.current_date}.",
                "is_active": True,
            },
        )
        pipeline_acc.stage = PipelineAccount.Stage.DO_NOT_CONTACT
        pipeline_acc.next_action = "None — unsubscribed (suppressed)"
        pipeline_acc.save(update_fields=["stage", "next_action", "updated_at"])
        if lead:
            lead.status = Lead.Status.SUPPRESSED
            lead.save(update_fields=["status", "updated_at"])

        log_audit(
            workspace,
            action="CONTACT_UNSUBSCRIBED",
            entity_type="Contact",
            entity_id=str(contact.id),
            summary=f"{contact.email} unsubscribed and was added to the Do Not Contact list.",
            severity=AuditLog.Severity.WARNING,
            actor=actor,
        )
    elif classification == Reply.Classification.NEGATIVE:
        pipeline_acc.stage = PipelineAccount.Stage.NOT_INTERESTED
        pipeline_acc.next_action = "Sequence stopped — not interested"
        pipeline_acc.save(update_fields=["stage", "next_action", "updated_at"])
        if lead:
            lead.status = Lead.Status.REPLIED
            lead.save(update_fields=["status", "updated_at"])
    else:
        pipeline_acc.stage = PipelineAccount.Stage.REPLIED
        pipeline_acc.next_action = f"Review {classification} reply from {contact.full_name}"
        pipeline_acc.save(update_fields=["stage", "next_action", "updated_at"])
        if lead:
            lead.status = Lead.Status.REPLIED
            lead.save(update_fields=["status", "updated_at"])

    log_audit(
        workspace,
        action="REPLY_PROCESSED",
        entity_type="Reply",
        entity_id=str(reply.id),
        summary=f"Sequence paused for {contact.full_name} after '{classification}' reply on {channel}.",
        severity=AuditLog.Severity.INFO,
        actor=actor,
    )
    return reply
