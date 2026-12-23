"""
Provider Interfaces + Safe Simulated & Real Sandbox Adapters.

Round 2 REAL SANDBOX CHANNELS:
  - MailtrapEmailSandboxProvider  (EMAIL_PROVIDER=mailtrap)
  - TwilioWhatsAppSandboxProvider (WHATSAPP_PROVIDER=twilio)

SECURITY GUARANTEE (RULE 9):
  Every real sandbox adapter validates the recipient through `RecipientSafetyGuard`
  INSIDE the adapter right before the HTTP call. There is NO bypass via API,
  Celery task, retry, or alternate caller.
  LinkedIn remains strictly manual (automation raises PermissionError).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import logging
import time
from typing import Any

from django.conf import settings
import requests

from apps.communications.recipient_guard import RecipientSafetyGuard, normalize_phone

logger = logging.getLogger(__name__)


@dataclass
class ProviderResult:
    success: bool
    provider_name: str
    external_id: str
    status: str
    detail: str = ""
    raw: dict[str, Any] | None = None
    attempts: int = 1
    cost_usd: float = 0.0


class LeadProvider(ABC):
    @abstractmethod
    def discover_companies(self, icp_data: dict) -> list[dict]:
        """Return candidate companies matching the ICP."""


class EmailProvider(ABC):
    @abstractmethod
    def send_email(self, *, to_email: str, subject: str, body: str, message_id: str, idempotency_key: str = "") -> ProviderResult:
        """Send an email (simulated or Mailtrap Email Sandbox)."""


class WhatsAppProvider(ABC):
    @abstractmethod
    def send_whatsapp(self, *, to_phone: str, body: str, message_id: str, idempotency_key: str = "") -> ProviderResult:
        """Send a WhatsApp message (simulated or Twilio WhatsApp Sandbox)."""


class LinkedInTaskProvider(ABC):
    @abstractmethod
    def create_manual_task(self, *, linkedin_url: str, draft_text: str, task_type: str, message_id: str) -> ProviderResult:
        """Create a manual LinkedIn task for a human. Never automates sending."""


class PhoneProvider(ABC):
    @abstractmethod
    def start_call(self, *, phone: str, script: str, message_id: str) -> ProviderResult:
        """Initiate a call (simulated text conversation)."""


class CRMProvider(ABC):
    @abstractmethod
    def sync_account(self, *, company_name: str, stage: str, owner_email: str) -> ProviderResult:
        """Sync account stage to CRM."""


class MeetingProvider(ABC):
    @abstractmethod
    def list_slots(self, base_date) -> list[dict]:
        """Return available meeting slots."""

    @abstractmethod
    def book_meeting(self, *, contact_email: str, title: str, scheduled_at: str) -> ProviderResult:
        """Book a calendar meeting."""


# =====================================================================
# Safe Simulated Adapters (ZERO real external outreach)
# =====================================================================

class SimulatedEmailProvider(EmailProvider):
    def send_email(self, *, to_email: str, subject: str, body: str, message_id: str, idempotency_key: str = "") -> ProviderResult:
        return ProviderResult(
            success=True,
            provider_name="SimulatedEmailProvider",
            external_id=f"sim-email-{message_id[:8]}",
            status="delivered_simulated",
            detail=f"Simulated email delivered to {to_email}.",
            raw={"to": to_email, "subject": subject, "simulated": True, "idempotency_key": idempotency_key},
        )


class SimulatedWhatsAppProvider(WhatsAppProvider):
    def send_whatsapp(self, *, to_phone: str, body: str, message_id: str, idempotency_key: str = "") -> ProviderResult:
        return ProviderResult(
            success=True,
            provider_name="SimulatedWhatsAppProvider",
            external_id=f"sim-wa-{message_id[:8]}",
            status="delivered_simulated",
            detail=f"Simulated WhatsApp message delivered to {to_phone}.",
            raw={"to": to_phone, "simulated": True, "idempotency_key": idempotency_key},
        )


class SimulatedLinkedInTaskProvider(LinkedInTaskProvider):
    def create_manual_task(self, *, linkedin_url: str, draft_text: str, task_type: str, message_id: str) -> ProviderResult:
        return ProviderResult(
            success=True,
            provider_name="SimulatedLinkedInTaskProvider",
            external_id=f"sim-li-task-{message_id[:8]}",
            status="manual_task_created",
            detail=f"Manual LinkedIn {task_type} task queued for human execution (automation disabled).",
            raw={"linkedin_url": linkedin_url, "task_type": task_type, "automated": False},
        )

    def send_automated(self, *args, **kwargs):
        raise PermissionError("LinkedIn automation is strictly prohibited. Use create_manual_task() instead.")


class SimulatedPhoneProvider(PhoneProvider):
    def start_call(self, *, phone: str, script: str, message_id: str) -> ProviderResult:
        return ProviderResult(
            success=True,
            provider_name="SimulatedPhoneProvider",
            external_id=f"sim-call-{message_id[:8]}",
            status="call_simulated",
            detail=f"Simulated text-based call initiated to {phone}.",
            raw={"phone": phone, "simulated": True},
        )


class SimulatedCRMProvider(CRMProvider):
    def sync_account(self, *, company_name: str, stage: str, owner_email: str) -> ProviderResult:
        return ProviderResult(
            success=True,
            provider_name="SimulatedCRMProvider",
            external_id=f"sim-crm-{company_name.lower().replace(' ', '-')[:16]}",
            status="synced_simulated",
            detail=f"Simulated CRM updated {company_name} to stage '{stage}'.",
        )


class SimulatedMeetingProvider(MeetingProvider):
    def list_slots(self, base_date) -> list[dict]:
        from datetime import timedelta
        slots = []
        for offset in (1, 2, 3, 4):
            d = base_date + timedelta(days=offset)
            for hour in (10, 14, 16):
                slots.append({
                    "slot_id": f"slot-{d.isoformat()}-{hour:02d}",
                    "scheduled_at": f"{d.isoformat()}T{hour:02d}:00:00Z",
                    "label": f"{d.strftime('%a, %b %d')} at {hour:02d}:00 UTC",
                })
        return slots

    def book_meeting(self, *, contact_email: str, title: str, scheduled_at: str) -> ProviderResult:
        return ProviderResult(
            success=True,
            provider_name="SimulatedMeetingProvider",
            external_id=f"sim-mtg-{scheduled_at[:10]}",
            status="booked_simulated",
            detail=f"Simulated meeting '{title}' booked with {contact_email} for {scheduled_at}.",
        )


# =====================================================================
# Real Sandbox Adapters (Protected by Rule 9 RecipientSafetyGuard)
# =====================================================================

class MailtrapEmailSandboxProvider(EmailProvider):
    """Real Mailtrap Email Sandbox adapter (`POST https://sandbox.api.mailtrap.io/api/send/{inbox_id}`)."""

    def send_email(self, *, to_email: str, subject: str, body: str, message_id: str, idempotency_key: str = "") -> ProviderResult:
        # RULE 9 enforced INSIDE the adapter — cannot be bypassed by any caller!
        check = RecipientSafetyGuard.check_email(to_email, allow_simulated_only=False)
        if not check.allowed:
            return ProviderResult(
                success=False,
                provider_name="MailtrapEmailSandboxProvider",
                external_id="",
                status="blocked_rule_9",
                detail=check.reason,
                raw={"rule": check.rule},
            )

        token = getattr(settings, "MAILTRAP_API_TOKEN", "")
        inbox_id = getattr(settings, "MAILTRAP_INBOX_ID", "")
        smtp_user = getattr(settings, "MAILTRAP_SMTP_USER", "")
        smtp_pass = getattr(settings, "MAILTRAP_SMTP_PASSWORD", "")
        smtp_host = getattr(settings, "MAILTRAP_SMTP_HOST", "sandbox.smtp.mailtrap.io")
        smtp_port = int(getattr(settings, "MAILTRAP_SMTP_PORT", 2525))

        # Support Mailtrap SMTP Sandbox cleanly when SMTP credentials are provided
        if not (token and inbox_id) and (smtp_user and smtp_pass):
            from email.message import EmailMessage
            import smtplib
            try:
                em = EmailMessage()
                sender_email = getattr(settings, "MAILTRAP_SENDER_EMAIL", "sandbox@hireflow.example")
                sender_name = getattr(settings, "MAILTRAP_SENDER_NAME", "SalesPilot AI Sandbox")
                em["From"] = f"{sender_name} <{sender_email}>"
                em["To"] = check.normalized_recipient
                em["Subject"] = f"[SANDBOX] {subject}"
                if idempotency_key:
                    em["X-Idempotency-Key"] = idempotency_key
                em.set_content(body)
                timeout = int(getattr(settings, "PROVIDER_TIMEOUT_SECONDS", 15))
                with smtplib.SMTP(smtp_host, smtp_port, timeout=timeout) as server:
                    server.ehlo()
                    try:
                        server.starttls()
                        server.ehlo()
                    except smtplib.SMTPException:
                        pass
                    server.login(smtp_user, smtp_pass)
                    server.send_message(em)
                ext_id = f"mailtrap-smtp-{message_id[:8]}"
                return ProviderResult(
                    success=True,
                    provider_name="MailtrapEmailSandboxProvider(SMTP)",
                    external_id=ext_id,
                    status="delivered_sandbox",
                    detail=f"Delivered via Mailtrap SMTP Sandbox ({smtp_host}:{smtp_port}) to {check.normalized_recipient}.",
                    raw={"smtp_host": smtp_host, "sandbox": True, "idempotency_key": idempotency_key},
                    cost_usd=0.0,
                )
            except Exception as exc:
                return ProviderResult(
                    success=False,
                    provider_name="MailtrapEmailSandboxProvider(SMTP)",
                    external_id="",
                    status="delivery_failed",
                    detail=f"Mailtrap SMTP error: {str(exc)[:200]}",
                )

        if not token or not inbox_id:
            return ProviderResult(
                success=False,
                provider_name="MailtrapEmailSandboxProvider",
                external_id="",
                status="missing_credentials",
                detail="Mailtrap sandbox credentials (API token/inbox OR SMTP user/password) are not configured.",
            )

        timeout = int(getattr(settings, "PROVIDER_TIMEOUT_SECONDS", 15))
        max_retries = max(0, int(getattr(settings, "PROVIDER_MAX_RETRIES", 2)))
        url = f"https://sandbox.api.mailtrap.io/api/send/{inbox_id}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        payload = {
            "from": {
                "email": getattr(settings, "MAILTRAP_SENDER_EMAIL", "sandbox@hireflow.example"),
                "name": getattr(settings, "MAILTRAP_SENDER_NAME", "SalesPilot AI Sandbox"),
            },
            "to": [{"email": check.normalized_recipient}],
            "subject": f"[SANDBOX] {subject}",
            "text": body,
            "category": "salespilot-round2-sandbox",
        }

        last_err = ""
        for attempt in range(1, max_retries + 2):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_err = f"Mailtrap HTTP {resp.status_code}"
                    if attempt <= max_retries:
                        time.sleep(min(3.0, 0.5 * (2 ** (attempt - 1))))
                        continue
                    break
                if resp.status_code >= 400:
                    return ProviderResult(
                        success=False,
                        provider_name="MailtrapEmailSandboxProvider",
                        external_id="",
                        status="provider_error",
                        detail=f"Mailtrap rejected request (HTTP {resp.status_code}): {resp.text[:200]}",
                        attempts=attempt,
                    )
                data = resp.json() if resp.content else {}
                msg_ids = data.get("message_ids") or []
                ext_id = str(msg_ids[0]) if msg_ids else f"mailtrap-{message_id[:8]}"
                return ProviderResult(
                    success=True,
                    provider_name="MailtrapEmailSandboxProvider",
                    external_id=ext_id,
                    status="delivered_sandbox",
                    detail=f"Delivered to Mailtrap Sandbox inbox {inbox_id} for {check.normalized_recipient}.",
                    raw={"message_ids": msg_ids, "sandbox": True, "idempotency_key": idempotency_key},
                    attempts=attempt,
                    cost_usd=0.0,
                )
            except requests.Timeout:
                last_err = f"Mailtrap timeout after {timeout}s"
                if attempt <= max_retries:
                    time.sleep(min(3.0, 0.5 * (2 ** (attempt - 1))))
                    continue
            except Exception as exc:
                last_err = str(exc)[:200]
                break

        return ProviderResult(
            success=False,
            provider_name="MailtrapEmailSandboxProvider",
            external_id="",
            status="delivery_failed",
            detail=last_err or "Mailtrap delivery failed.",
            attempts=max_retries + 1,
        )


class TwilioWhatsAppSandboxProvider(WhatsAppProvider):
    """Real Twilio WhatsApp Sandbox adapter (`POST /2010-04-01/Accounts/{SID}/Messages.json`)."""

    def send_whatsapp(self, *, to_phone: str, body: str, message_id: str, idempotency_key: str = "") -> ProviderResult:
        # RULE 9 enforced INSIDE the adapter — cannot be bypassed by any caller!
        check = RecipientSafetyGuard.check_phone(to_phone, allow_simulated_only=False)
        if not check.allowed:
            return ProviderResult(
                success=False,
                provider_name="TwilioWhatsAppSandboxProvider",
                external_id="",
                status="blocked_rule_9",
                detail=check.reason,
                raw={"rule": check.rule},
            )

        sid = getattr(settings, "TWILIO_ACCOUNT_SID", "")
        token = getattr(settings, "TWILIO_AUTH_TOKEN", "")
        sender = getattr(settings, "TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
        if not sid or not token:
            return ProviderResult(
                success=False,
                provider_name="TwilioWhatsAppSandboxProvider",
                external_id="",
                status="missing_credentials",
                detail="Twilio WhatsApp sandbox credentials (TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN) are not configured.",
            )

        timeout = int(getattr(settings, "PROVIDER_TIMEOUT_SECONDS", 15))
        max_retries = max(0, int(getattr(settings, "PROVIDER_MAX_RETRIES", 2)))
        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        to_wa = f"whatsapp:{normalize_phone(check.normalized_recipient)}"
        from_wa = sender if sender.startswith("whatsapp:") else f"whatsapp:{normalize_phone(sender)}"
        content_sid = (getattr(settings, "TWILIO_CONTENT_SID", "") or "").strip()
        form_data = {"From": from_wa, "To": to_wa}
        if content_sid:
            import json
            form_data["ContentSid"] = content_sid
            form_data["ContentVariables"] = json.dumps({"1": "SalesPilot AI", "2": body[:100]})
        else:
            form_data["Body"] = f"[SANDBOX] {body}"

        last_err = ""
        for attempt in range(1, max_retries + 2):
            try:
                resp = requests.post(
                    url,
                    auth=(sid, token),
                    data=form_data,
                    timeout=timeout,
                )
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_err = f"Twilio HTTP {resp.status_code}"
                    if attempt <= max_retries:
                        time.sleep(min(3.0, 0.5 * (2 ** (attempt - 1))))
                        continue
                    break
                if resp.status_code >= 400:
                    return ProviderResult(
                        success=False,
                        provider_name="TwilioWhatsAppSandboxProvider",
                        external_id="",
                        status="provider_error",
                        detail=f"Twilio rejected request (HTTP {resp.status_code}): {resp.text[:200]}",
                        attempts=attempt,
                    )
                data = resp.json() if resp.content else {}
                ext_id = str(data.get("sid") or f"twilio-{message_id[:8]}")
                return ProviderResult(
                    success=True,
                    provider_name="TwilioWhatsAppSandboxProvider",
                    external_id=ext_id,
                    status=str(data.get("status") or "queued"),
                    detail=f"Sent via Twilio WhatsApp Sandbox to {check.normalized_recipient} (SID: {ext_id}).",
                    raw={"sid": ext_id, "status": data.get("status"), "sandbox": True, "idempotency_key": idempotency_key},
                    attempts=attempt,
                    cost_usd=0.005,  # Indicative Twilio sandbox/session message estimate
                )
            except requests.Timeout:
                last_err = f"Twilio timeout after {timeout}s"
                if attempt <= max_retries:
                    time.sleep(min(3.0, 0.5 * (2 ** (attempt - 1))))
                    continue
            except Exception as exc:
                last_err = str(exc)[:200]
                break

        return ProviderResult(
            success=False,
            provider_name="TwilioWhatsAppSandboxProvider",
            external_id="",
            status="delivery_failed",
            detail=last_err or "Twilio WhatsApp delivery failed.",
            attempts=max_retries + 1,
        )


def get_provider_status() -> dict:
    """Return safe, secret-free connection status for the Integrations & Onboarding UI."""
    email_mode = getattr(settings, "EMAIL_PROVIDER", "simulated").lower()
    wa_mode = getattr(settings, "WHATSAPP_PROVIDER", "simulated").lower()
    mailtrap_ready = bool(
        (getattr(settings, "MAILTRAP_API_TOKEN", "") and getattr(settings, "MAILTRAP_INBOX_ID", ""))
        or (getattr(settings, "MAILTRAP_SMTP_USER", "") and getattr(settings, "MAILTRAP_SMTP_PASSWORD", ""))
    )
    twilio_ready = bool(getattr(settings, "TWILIO_ACCOUNT_SID", "") and getattr(settings, "TWILIO_AUTH_TOKEN", ""))
    gemini_ready = bool(getattr(settings, "GEMINI_API_KEY", ""))
    openai_ready = bool(getattr(settings, "OPENAI_API_KEY", ""))
    return {
        "outbound_mode": getattr(settings, "OUTBOUND_MODE", "sandbox"),
        "allowed_test_emails": list(getattr(settings, "ALLOWED_TEST_EMAILS", [])),
        "allowed_test_phone_numbers": list(getattr(settings, "ALLOWED_TEST_PHONE_NUMBERS", [])),
        "email": {
            "mode": email_mode,
            "configured": mailtrap_ready if email_mode == "mailtrap" else True,
            "provider": "MailtrapEmailSandboxProvider" if email_mode == "mailtrap" else "SimulatedEmailProvider",
        },
        "whatsapp": {
            "mode": wa_mode,
            "configured": twilio_ready if wa_mode == "twilio" else True,
            "provider": "TwilioWhatsAppSandboxProvider" if wa_mode == "twilio" else "SimulatedWhatsAppProvider",
        },
        "linkedin": {"mode": "manual_only", "configured": True, "provider": "SimulatedLinkedInTaskProvider"},
        "web_research": {
            "provider": getattr(settings, "WEB_SEARCH_PROVIDER", "duckduckgo"),
            "configured": True,
        },
        "llm": {
            "provider": getattr(settings, "LLM_PROVIDER", "gemini"),
            "model": getattr(settings, "GEMINI_MODEL", "gemini-4-hydrogen")
            if getattr(settings, "LLM_PROVIDER", "gemini") == "gemini"
            else getattr(settings, "OPENAI_MODEL", "gpt-4o-mini"),
            "configured": gemini_ready or openai_ready,
        },
    }


def get_providers():
    email_mode = getattr(settings, "EMAIL_PROVIDER", "simulated").lower()
    wa_mode = getattr(settings, "WHATSAPP_PROVIDER", "simulated").lower()
    return {
        "email": MailtrapEmailSandboxProvider() if email_mode == "mailtrap" else SimulatedEmailProvider(),
        "whatsapp": TwilioWhatsAppSandboxProvider() if wa_mode == "twilio" else SimulatedWhatsAppProvider(),
        "linkedin": SimulatedLinkedInTaskProvider(),
        "phone": SimulatedPhoneProvider(),
        "crm": SimulatedCRMProvider(),
        "meeting": SimulatedMeetingProvider(),
    }
