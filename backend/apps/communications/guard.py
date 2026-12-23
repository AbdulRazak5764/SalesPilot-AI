"""
Centralized Fail-Closed Safety Engine: CommunicationGuard

Enforces all 8 mandatory rules in code before ANY simulated send:
  1. Human Approval (exact version bound; edited messages require fresh approval)
  2. One Touch Per Day (cross-channel, atomic DB check inside transaction)
  3. Stop On Reply (contact pause on any reply; account pause on positive reply)
  4. No Invention (rejects unsupported claims, fabricated figures, unapproved prices/customers)
  5. Do Not Contact (customers, competitors, unsubscribed, bounced, manual)
  6. Daily & Monthly Limits (workspace + campaign limits apply even in automatic mode)
  7. Traceability (every send stores campaign, contact, channel, message_idea, pain_point)
  8. Explainability (every allow/block returns a clear human-readable reason and writes AuditLog)

Also strictly blocks any automated LinkedIn send attempt.
"""

import re
from dataclasses import dataclass, field
from typing import Iterable

from django.conf import settings as django_settings
from django.db import transaction
from django.utils import timezone


def _is_simulated_email_provider() -> bool:
    return (getattr(django_settings, "EMAIL_PROVIDER", "simulated") or "simulated").lower() != "mailtrap"


def _is_simulated_wa_provider() -> bool:
    return (getattr(django_settings, "WHATSAPP_PROVIDER", "simulated") or "simulated").lower() != "twilio"

from apps.accounts.models import WorkspaceSettings
from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from apps.business.models import KnowledgeFact
from apps.campaigns.models import Approval, Campaign, Message
from apps.communications.models import CommunicationEvent
from apps.communications.providers import get_providers
from apps.communications.recipient_guard import RecipientSafetyGuard
from apps.leads.models import Company, Contact, SuppressionRecord
from apps.simulation.services import get_or_create_clock


class SafetyViolation(Exception):
    def __init__(self, rule: str, reason: str):
        self.rule = rule
        self.reason = reason
        super().__init__(f"[{rule}] {reason}")


@dataclass
class GuardResult:
    allowed: bool
    rule: str = "OK"
    reason: str = "All safety checks passed."
    checks_passed: list[str] = field(default_factory=list)
    event: CommunicationEvent | None = None


# Heuristic patterns that indicate fabricated pricing, guarantees, or numeric stats
# unless directly supported by an approved KnowledgeFact.
SUSPICIOUS_CLAIM_PATTERNS = [
    (r"\$\s?\d+", "pricing/dollar figure"),
    (r"\b\d+\s?%", "percentage statistic"),
    (r"\b\d+x\b", "multiplier statistic"),
    (r"\bSOC\s?2\b|\bHIPAA\b|\bISO\s?27001\b", "compliance certification claim"),
    (r"\b(guarantees?|guaranteed|100%\s+accurate)\b", "guarantee claim"),
    (r"\b(customers?\s+like|trusted\s+by|case\s+study\s+with)\s+[A-Z][a-z]+", "customer name claim"),
    (r"\b(integrates?\s+with|integration\s+with)\s+(Workday|Greenhouse|Lever|Salesforce|BambooHR|SAP)\b", "unapproved integration claim"),
]


class CommunicationGuard:
    """Fail-closed guard wrapping all outbound communication attempts."""

    @staticmethod
    def is_suppressed(workspace, email: str = "", domain: str = "") -> SuppressionRecord | None:
        email_l = (email or "").strip().lower()
        domain_l = (domain or "").strip().lower()
        qs = SuppressionRecord.objects.filter(workspace=workspace, is_active=True)
        if email_l:
            hit = qs.filter(email__iexact=email_l).first()
            if hit:
                return hit
        if domain_l:
            hit = qs.filter(domain__iexact=domain_l).first()
            if hit:
                return hit
        return None

    @staticmethod
    def check_no_invention(workspace, text: str, cited_fact_codes: Iterable[str] | None = None) -> tuple[bool, str]:
        approved_facts = list(
            KnowledgeFact.objects.filter(workspace=workspace, is_approved=True)
        )
        approved_corpus = " ".join(f.statement.lower() for f in approved_facts)
        approved_codes = {f.fact_code for f in approved_facts}

        # Verify explicitly cited fact codes exist and are approved
        if cited_fact_codes:
            missing = [c for c in cited_fact_codes if c not in approved_codes]
            if missing:
                return False, f"Unapproved or unknown fact code(s) cited: {', '.join(missing)}."

        # Check for risky fabricated claims not grounded in approved knowledge
        for pattern, label in SUSPICIOUS_CLAIM_PATTERNS:
            match = re.search(pattern, text or "", flags=re.IGNORECASE)
            if match:
                snippet = match.group(0)
                if snippet.lower() not in approved_corpus:
                    return (
                        False,
                        f"Unsupported {label} detected ('{snippet}') — not found in approved product knowledge base.",
                    )

        return True, "Grounded in approved product knowledge."

    @classmethod
    def check_message_rules(
        cls,
        message: Message,
        *,
        is_automated_attempt: bool = False,
        allow_manual_linkedin: bool = False,
        actor=None,
    ) -> GuardResult:
        workspace = message.workspace
        campaign = message.campaign
        company: Company = message.company
        contact: Contact = message.contact
        settings_obj, _ = WorkspaceSettings.objects.get_or_create(workspace=workspace)
        clock = get_or_create_clock(workspace)
        sim_date = clock.current_date
        passed = []

        # Rule 0: Never automate LinkedIn
        if message.channel in (Message.Channel.LINKEDIN_CONNECT, Message.Channel.LINKEDIN_DM):
            if is_automated_attempt and not allow_manual_linkedin:
                return cls._block(
                    message,
                    "LINKEDIN_NO_AUTOMATION",
                    "LinkedIn connection requests and DMs cannot be automated. Complete manually via LinkedIn Manual Tasks.",
                    actor=actor,
                )
        passed.append("linkedin_manual_policy")

        # Round 2 Onboarding Gate: Outbound disabled until user finishes setup
        if actor is not None and hasattr(actor, "onboarding_completed") and not actor.onboarding_completed:
            return cls._block(
                message,
                "ONBOARDING_INCOMPLETE",
                "Blocked: Complete first-time onboarding setup before any outbound communication is enabled.",
                actor=actor,
            )
        passed.append("onboarding_gate")

        # Round 2 RULE 9: Strict Sandbox Mode & Test-Recipient Allowlist
        mode_check = RecipientSafetyGuard.assert_sandbox_mode()
        if not mode_check.allowed:
            return cls._block(message, mode_check.rule, mode_check.reason, actor=actor)
        if message.channel in (Message.Channel.EMAIL, Message.Channel.WHATSAPP):
            target = message.contact.email if message.channel == Message.Channel.EMAIL else message.contact.phone
            allow_sim = (
                (message.channel == Message.Channel.EMAIL and getattr(settings_obj, "simulation_only", True) and _is_simulated_email_provider())
                or (message.channel == Message.Channel.WHATSAPP and getattr(settings_obj, "simulation_only", True) and _is_simulated_wa_provider())
            )
            rec_check = RecipientSafetyGuard.check_recipient(message.channel, target, allow_simulated_only=allow_sim)
            if not rec_check.allowed:
                return cls._block(message, rec_check.rule, rec_check.reason, actor=actor)
        passed.append("rule_9_recipient_allowlist")

        # Rule 5: Do Not Contact (Suppression check)
        supp = cls.is_suppressed(workspace, email=contact.email, domain=company.domain)
        if supp:
            return cls._block(
                message,
                "DO_NOT_CONTACT",
                f"Blocked: {contact.email} / {company.domain} is on the Do Not Contact list ({supp.get_reason_display()}).",
                actor=actor,
            )
        passed.append("do_not_contact")

        # Rule 3: Stop on Reply (contact-level and account-level human handoff)
        if company.is_paused_for_human:
            return cls._block(
                message,
                "STOP_ON_REPLY_ACCOUNT",
                f"Blocked: Account '{company.name}' is paused for human handoff ({company.paused_reason or 'positive reply'}).",
                actor=actor,
            )
        if contact.sequence_paused:
            return cls._block(
                message,
                "STOP_ON_REPLY_CONTACT",
                f"Blocked: Contact '{contact.full_name}' sequence is paused ({contact.pause_reason or 'replied'}).",
                actor=actor,
            )
        passed.append("stop_on_reply")

        # Rule 1: Human Approval (unless campaign explicitly in automatic mode & allowed by workspace)
        auto_ok = (
            campaign.mode == Campaign.Mode.AUTOMATIC
            and settings_obj.auto_mode_allowed
            and campaign.auto_mode_confirmed_at is not None
        )
        if not auto_ok:
            if message.status != Message.Status.APPROVED:
                return cls._block(
                    message,
                    "APPROVAL_REQUIRED",
                    f"Blocked: Message status is '{message.status}'. Exact version v{message.current_version} must be approved by a human first.",
                    actor=actor,
                )
            has_version_approval = Approval.objects.filter(
                workspace=workspace,
                message=message,
                message_version=message.current_version,
                decision=Approval.Decision.APPROVED,
            ).exists()
            if not has_version_approval:
                return cls._block(
                    message,
                    "APPROVAL_VERSION_MISMATCH",
                    f"Blocked: No human approval exists for exact message version v{message.current_version}. Edited messages require re-approval.",
                    actor=actor,
                )
        passed.append("human_approval")

        # Rule 4: No Invention
        if settings_obj.strict_no_invention:
            ok, reason = cls.check_no_invention(
                workspace,
                f"{message.subject}\n{message.body}",
                cited_fact_codes=message.cited_fact_codes,
            )
            if not ok:
                return cls._block(message, "NO_INVENTION", f"Blocked: {reason}", actor=actor)
        passed.append("no_invention")

        # Rule 2: One Touch Per Day (cross-channel)
        if settings_obj.one_touch_per_day:
            already_touched = CommunicationEvent.objects.filter(
                workspace=workspace,
                contact=contact,
                simulated_date=sim_date,
                counts_as_touch=True,
            ).exists()
            if already_touched:
                return cls._block(
                    message,
                    "ONE_TOUCH_PER_DAY",
                    f"Blocked: {contact.full_name} already received a touch on simulated date {sim_date}. Limit is 1 touch per day across all channels.",
                    actor=actor,
                )
        passed.append("one_touch_per_day")

        # Rule 6: Daily & Monthly Limits (enforced even in automatic mode!)
        daily_sent = CommunicationEvent.objects.filter(
            workspace=workspace,
            simulated_date=sim_date,
            counts_as_touch=True,
        ).count()
        if daily_sent >= settings_obj.daily_send_limit:
            return cls._block(
                message,
                "DAILY_LIMIT",
                f"Blocked: Workspace daily send limit reached ({daily_sent}/{settings_obj.daily_send_limit}) on {sim_date}.",
                actor=actor,
            )

        monthly_sent = CommunicationEvent.objects.filter(
            workspace=workspace,
            simulated_date__year=sim_date.year,
            simulated_date__month=sim_date.month,
            counts_as_touch=True,
        ).count()
        if monthly_sent >= settings_obj.monthly_send_limit:
            return cls._block(
                message,
                "MONTHLY_LIMIT",
                f"Blocked: Workspace monthly send limit reached ({monthly_sent}/{settings_obj.monthly_send_limit}) for {sim_date.strftime('%Y-%m')}.",
                actor=actor,
            )

        campaign_daily = CommunicationEvent.objects.filter(
            workspace=workspace,
            campaign=campaign,
            simulated_date=sim_date,
            counts_as_touch=True,
        ).count()
        if campaign_daily >= campaign.daily_limit:
            return cls._block(
                message,
                "CAMPAIGN_DAILY_LIMIT",
                f"Blocked: Campaign daily limit reached ({campaign_daily}/{campaign.daily_limit}) on {sim_date}.",
                actor=actor,
            )
        passed.append("rate_limits")

        return GuardResult(allowed=True, checks_passed=passed)

    @classmethod
    def _block(cls, message: Message, rule: str, reason: str, actor=None) -> GuardResult:
        clock = get_or_create_clock(message.workspace)
        message.status = Message.Status.BLOCKED
        message.blocked_reason = f"[{rule}] {reason}"
        message.save(update_fields=["status", "blocked_reason", "updated_at"])

        event = CommunicationEvent.objects.create(
            workspace=message.workspace,
            campaign=message.campaign,
            message=message,
            company=message.company,
            contact=message.contact,
            channel=message.channel,
            event_type=CommunicationEvent.EventType.BLOCKED,
            counts_as_touch=False,
            simulated_date=clock.current_date,
            message_idea=message.message_idea,
            pain_point=message.pain_point,
            detail=f"[{rule}] {reason}",
            metadata={"rule": rule},
        )

        log_audit(
            message.workspace,
            action=f"GUARD_BLOCKED:{rule}",
            entity_type="Message",
            entity_id=str(message.id),
            summary=f"{message.contact.full_name} ({message.channel}): {reason}",
            severity=AuditLog.Severity.BLOCKED,
            actor=actor,
            metadata={"rule": rule, "channel": message.channel, "contact": message.contact.email},
        )
        return GuardResult(allowed=False, rule=rule, reason=reason, event=event)

    @classmethod
    def send_message(
        cls,
        message: Message,
        *,
        is_automated_attempt: bool = False,
        allow_manual_linkedin: bool = False,
        actor=None,
    ) -> GuardResult:
        """
        Atomically validate and execute a simulated send.
        Uses SELECT ... FOR UPDATE on the Contact row to prevent concurrent
        one-touch-per-day race conditions in MySQL (and safe serialization elsewhere).
        """
        with transaction.atomic():
            # Lock the contact row so concurrent send attempts serialize safely
            Contact.objects.select_for_update().get(pk=message.contact_id)
            message.refresh_from_db()

            # Idempotency check FIRST — never re-send or overwrite an already-sent message!
            idem_key = message.idempotency_key or f"msg-{message.id}-v{message.current_version}"
            if message.status in (Message.Status.SENT, Message.Status.MANUAL_COMPLETED) and message.provider_message_id:
                return GuardResult(
                    allowed=True,
                    rule="IDEMPOTENT_DUPLICATE_SKIPPED",
                    reason=f"Already sent (provider ID: {message.provider_message_id}). Duplicate delivery prevented.",
                    checks_passed=["idempotency"],
                )

            check = cls.check_message_rules(
                message,
                is_automated_attempt=is_automated_attempt,
                allow_manual_linkedin=allow_manual_linkedin,
                actor=actor,
            )
            if not check.allowed:
                return check

            clock = get_or_create_clock(message.workspace)
            providers = get_providers()

            if message.channel == Message.Channel.EMAIL:
                result = providers["email"].send_email(
                    to_email=message.contact.email,
                    subject=message.subject,
                    body=message.body,
                    message_id=str(message.id),
                    idempotency_key=idem_key,
                )
                event_type = CommunicationEvent.EventType.SENT if result.success else CommunicationEvent.EventType.BLOCKED
                new_status = Message.Status.SENT if result.success else Message.Status.BLOCKED
            elif message.channel == Message.Channel.WHATSAPP:
                result = providers["whatsapp"].send_whatsapp(
                    to_phone=message.contact.phone or "",
                    body=message.body,
                    message_id=str(message.id),
                    idempotency_key=idem_key,
                )
                event_type = CommunicationEvent.EventType.SENT if result.success else CommunicationEvent.EventType.BLOCKED
                new_status = Message.Status.SENT if result.success else Message.Status.BLOCKED
            elif message.channel in (Message.Channel.LINKEDIN_CONNECT, Message.Channel.LINKEDIN_DM):
                result = providers["linkedin"].create_manual_task(
                    linkedin_url=message.contact.linkedin_url,
                    draft_text=message.body,
                    task_type=message.channel,
                    message_id=str(message.id),
                )
                event_type = CommunicationEvent.EventType.LINKEDIN_MANUAL_SENT
                new_status = Message.Status.MANUAL_COMPLETED
            elif message.channel == Message.Channel.PHONE:
                result = providers["phone"].start_call(
                    phone=message.contact.phone or "+1-555-0100",
                    script=message.body,
                    message_id=str(message.id),
                )
                event_type = CommunicationEvent.EventType.CALL_CONNECTED
                new_status = Message.Status.SENT
            else:
                return cls._block(message, "INVALID_CHANNEL", f"Unsupported channel: {message.channel}", actor=actor)

            message.status = new_status
            message.sent_at = timezone.now() if result.success else None
            message.sent_simulated_date = clock.current_date if result.success else None
            message.blocked_reason = "" if result.success else result.detail
            message.outcome = result.status
            message.idempotency_key = idem_key
            message.provider_name = result.provider_name
            message.provider_message_id = result.external_id
            message.delivery_status = result.status
            message.save(update_fields=[
                "status", "sent_at", "sent_simulated_date", "blocked_reason", "outcome",
                "idempotency_key", "provider_name", "provider_message_id", "delivery_status", "updated_at",
            ])

            event = CommunicationEvent.objects.create(
                workspace=message.workspace,
                campaign=message.campaign,
                message=message,
                company=message.company,
                contact=message.contact,
                channel=message.channel,
                event_type=event_type,
                counts_as_touch=bool(result.success),
                simulated_date=clock.current_date,
                message_idea=message.message_idea,
                pain_point=message.pain_point,
                detail=result.detail,
                metadata={
                    "provider": result.provider_name,
                    "external_id": result.external_id,
                    "message_version": message.current_version,
                    "checks_passed": check.checks_passed,
                },
            )

            sent_action = (
                "MESSAGE_SENT_SIMULATED"
                if result.provider_name.startswith("Simulated")
                else "MESSAGE_SENT"
            )
            log_audit(
                message.workspace,
                action=sent_action if result.success else "MESSAGE_SEND_FAILED",
                entity_type="Message",
                entity_id=str(message.id),
                summary=(
                    f"{message.channel} sent via {result.provider_name} to {message.contact.full_name} (idea: '{message.message_idea}')."
                    if result.success
                    else f"{message.channel} send FAILED for {message.contact.full_name}: {result.detail}"
                ),
                severity=AuditLog.Severity.SUCCESS if result.success else AuditLog.Severity.BLOCKED,
                actor=actor,
                metadata={"event_id": str(event.id), "provider": result.provider_name, "success": bool(result.success)},
            )
            return GuardResult(
                allowed=bool(result.success),
                rule="OK" if result.success else (result.raw or {}).get("rule", result.status.upper()),
                reason=result.detail,
                checks_passed=check.checks_passed,
                event=event,
            )
