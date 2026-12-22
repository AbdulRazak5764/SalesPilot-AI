"""
Clean provider interfaces for all external services + safe simulated adapters.

No real outreach is ever performed. To integrate a real provider later
(e.g., Apollo, SES/SendGrid, Twilio, HubSpot), implement the corresponding
abstract base class and swap the factory in `get_providers()`.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class ProviderResult:
    success: bool
    provider_name: str
    external_id: str
    status: str
    detail: str = ""
    raw: dict[str, Any] | None = None


class LeadProvider(ABC):
    @abstractmethod
    def discover_companies(self, icp_data: dict) -> list[dict]:
        """Return candidate companies matching the ICP."""


class EmailProvider(ABC):
    @abstractmethod
    def send_email(self, *, to_email: str, subject: str, body: str, message_id: str) -> ProviderResult:
        """Send an email (simulated in this assignment)."""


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
    def send_email(self, *, to_email: str, subject: str, body: str, message_id: str) -> ProviderResult:
        return ProviderResult(
            success=True,
            provider_name="SimulatedEmailProvider",
            external_id=f"sim-email-{message_id[:8]}",
            status="delivered_simulated",
            detail=f"Simulated email delivered to fictional mailbox {to_email}.",
            raw={"to": to_email, "subject": subject, "simulated": True},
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
            detail=f"Simulated text-based call initiated to fictional number {phone}.",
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


def get_providers():
    return {
        "email": SimulatedEmailProvider(),
        "linkedin": SimulatedLinkedInTaskProvider(),
        "phone": SimulatedPhoneProvider(),
        "crm": SimulatedCRMProvider(),
        "meeting": SimulatedMeetingProvider(),
    }
