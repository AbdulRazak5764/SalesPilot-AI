import uuid
from django.db import models
from apps.accounts.models import Workspace
from apps.campaigns.models import Campaign, Message
from apps.leads.models import Company, Contact


class CommunicationEvent(models.Model):
    """Records every simulated communication attempt (sent, opened, bounced, blocked, etc.)."""

    class EventType(models.TextChoices):
        SENT = "sent", "Sent (Simulated)"
        OPENED = "opened", "Opened"
        REPLIED = "replied", "Replied"
        BOUNCED = "bounced", "Bounced"
        UNSUBSCRIBED = "unsubscribed", "Unsubscribed"
        LINKEDIN_TASK_CREATED = "linkedin_task_created", "LinkedIn Manual Task Created"
        LINKEDIN_ACCEPTED = "linkedin_accepted", "LinkedIn Request Accepted"
        LINKEDIN_MANUAL_SENT = "linkedin_manual_sent", "LinkedIn Manual Send Marked"
        CALL_CONNECTED = "call_connected", "Phone Call Connected"
        CALL_NO_ANSWER = "call_no_answer", "Phone Call No Answer"
        CALL_CALLBACK = "call_callback", "Phone Callback Requested"
        BLOCKED = "blocked", "Blocked by Safety Guard"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="communication_events")
    campaign = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    message = models.ForeignKey(Message, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="communication_events")
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="communication_events")
    channel = models.CharField(max_length=24, db_index=True)
    event_type = models.CharField(max_length=32, choices=EventType.choices, db_index=True)
    counts_as_touch = models.BooleanField(default=False, db_index=True)
    simulated_date = models.DateField(db_index=True)
    message_idea = models.CharField(max_length=160, blank=True, default="")
    pain_point = models.CharField(max_length=200, blank=True, default="")
    detail = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["workspace", "contact", "simulated_date", "counts_as_touch"]),
            models.Index(fields=["workspace", "event_type", "simulated_date"]),
        ]

    def __str__(self):
        return f"{self.event_type} [{self.channel}] {self.contact.email} @ {self.simulated_date}"
