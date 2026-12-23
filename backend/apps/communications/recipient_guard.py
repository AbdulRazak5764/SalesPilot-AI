"""
RULE 9 — ABSOLUTE REQUIREMENT: RecipientSafetyGuard

Ensures NO real prospect can EVER receive an email or WhatsApp message
through any code path (API, Celery task, retry, or direct provider call).

Guarantees:
  1. Only OUTBOUND_MODE='sandbox' is allowed. Production mode fails closed.
  2. Missing/empty allowlist fails closed.
  3. Emails must exactly match normalized ALLOWED_TEST_EMAILS.
  4. Phone numbers must normalize to valid E.164 and match ALLOWED_TEST_PHONE_NUMBERS.
  5. LinkedIn automation is always forbidden.
"""

from dataclasses import dataclass
import re

from django.conf import settings

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")


@dataclass
class RecipientCheckResult:
    allowed: bool
    rule: str
    reason: str
    normalized_recipient: str = ""


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def normalize_phone(phone: str) -> str:
    """Normalize phone strings like 'whatsapp:+1 (415) 555-0100' -> '+14155550100'."""
    raw = (phone or "").strip()
    if raw.lower().startswith("whatsapp:"):
        raw = raw[len("whatsapp:"):].strip()
    # Keep leading '+' and digits only
    has_plus = raw.startswith("+")
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    return f"+{digits}" if has_plus else f"+{digits}"


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(normalize_email(email)))


def is_valid_phone(phone: str) -> bool:
    norm = normalize_phone(phone)
    return bool(E164_RE.match(norm))


class RecipientSafetyGuard:
    """Fail-closed Rule 9 guard enforced at EVERY provider call boundary."""

    @staticmethod
    def assert_sandbox_mode() -> RecipientCheckResult:
        mode = (getattr(settings, "OUTBOUND_MODE", "sandbox") or "").strip().lower()
        if mode != "sandbox":
            return RecipientCheckResult(
                allowed=False,
                rule="PRODUCTION_MODE_FORBIDDEN",
                reason=(
                    f"Blocked by Rule 9: OUTBOUND_MODE='{mode}' is forbidden. "
                    "Only OUTBOUND_MODE='sandbox' is permitted in this evaluation system."
                ),
            )
        return RecipientCheckResult(allowed=True, rule="OK", reason="Sandbox mode active.")

    @classmethod
    def check_email(cls, email: str, *, allow_simulated_only: bool = False) -> RecipientCheckResult:
        mode_check = cls.assert_sandbox_mode()
        if not mode_check.allowed:
            return mode_check

        norm = normalize_email(email)
        if not norm or not EMAIL_RE.match(norm):
            return RecipientCheckResult(
                allowed=False,
                rule="INVALID_EMAIL",
                reason=f"Blocked by Rule 9: Invalid email address '{email}'.",
                normalized_recipient=norm,
            )

        # For real sandbox providers (e.g., Mailtrap), strict allowlist is MANDATORY.
        allowlist = {
            normalize_email(e)
            for e in (getattr(settings, "ALLOWED_TEST_EMAILS", None) or [])
            if normalize_email(e)
        }
        if not allow_simulated_only:
            if not allowlist:
                return RecipientCheckResult(
                    allowed=False,
                    rule="ALLOWLIST_EMPTY",
                    reason="Blocked by Rule 9: ALLOWED_TEST_EMAILS is empty. Missing allowlist fails closed.",
                    normalized_recipient=norm,
                )
            if norm not in allowlist:
                return RecipientCheckResult(
                    allowed=False,
                    rule="RECIPIENT_NOT_ALLOWLISTED",
                    reason=f"Blocked by Rule 9: Email '{norm}' is NOT in ALLOWED_TEST_EMAILS.",
                    normalized_recipient=norm,
                )
        elif allowlist and norm not in allowlist:
            # In simulated mode, allowlist still enforces when explicitly configured
            return RecipientCheckResult(
                allowed=False,
                rule="RECIPIENT_NOT_ALLOWLISTED",
                reason=f"Blocked by Rule 9: Email '{norm}' is NOT in ALLOWED_TEST_EMAILS.",
                normalized_recipient=norm,
            )

        return RecipientCheckResult(
            allowed=True,
            rule="OK",
            reason=f"Email '{norm}' verified against sandbox allowlist.",
            normalized_recipient=norm,
        )

    @classmethod
    def check_phone(cls, phone: str, *, allow_simulated_only: bool = False) -> RecipientCheckResult:
        mode_check = cls.assert_sandbox_mode()
        if not mode_check.allowed:
            return mode_check

        norm = normalize_phone(phone)
        if not norm or not E164_RE.match(norm):
            return RecipientCheckResult(
                allowed=False,
                rule="INVALID_PHONE_NUMBER",
                reason=f"Blocked by Rule 9: Invalid phone number '{phone}' (expected E.164 format like +14155550100).",
                normalized_recipient=norm,
            )

        allowlist = {
            normalize_phone(p)
            for p in (getattr(settings, "ALLOWED_TEST_PHONE_NUMBERS", None) or [])
            if normalize_phone(p)
        }
        if not allow_simulated_only:
            if not allowlist:
                return RecipientCheckResult(
                    allowed=False,
                    rule="ALLOWLIST_EMPTY",
                    reason="Blocked by Rule 9: ALLOWED_TEST_PHONE_NUMBERS is empty. Missing allowlist fails closed.",
                    normalized_recipient=norm,
                )
            if norm not in allowlist:
                return RecipientCheckResult(
                    allowed=False,
                    rule="RECIPIENT_NOT_ALLOWLISTED",
                    reason=f"Blocked by Rule 9: Phone '{norm}' is NOT in ALLOWED_TEST_PHONE_NUMBERS.",
                    normalized_recipient=norm,
                )
        elif allowlist and norm not in allowlist:
            return RecipientCheckResult(
                allowed=False,
                rule="RECIPIENT_NOT_ALLOWLISTED",
                reason=f"Blocked by Rule 9: Phone '{norm}' is NOT in ALLOWED_TEST_PHONE_NUMBERS.",
                normalized_recipient=norm,
            )

        return RecipientCheckResult(
            allowed=True,
            rule="OK",
            reason=f"Phone '{norm}' verified against sandbox allowlist.",
            normalized_recipient=norm,
        )

    @classmethod
    def check_recipient(cls, channel: str, recipient: str, *, allow_simulated_only: bool = False) -> RecipientCheckResult:
        ch = (channel or "").lower()
        if ch in ("linkedin_connect", "linkedin_dm", "linkedin"):
            return RecipientCheckResult(
                allowed=False,
                rule="LINKEDIN_NO_AUTOMATION",
                reason="LinkedIn automation is forbidden. Keep LinkedIn manual.",
            )
        if ch == "email":
            return cls.check_email(recipient, allow_simulated_only=allow_simulated_only)
        if ch in ("whatsapp", "phone"):
            return cls.check_phone(recipient, allow_simulated_only=allow_simulated_only)
        return RecipientCheckResult(
            allowed=False,
            rule="INVALID_CHANNEL",
            reason=f"Unsupported channel '{channel}'.",
        )
