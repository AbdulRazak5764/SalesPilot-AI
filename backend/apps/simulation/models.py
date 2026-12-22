import uuid
from datetime import datetime, timezone
from django.db import models
from apps.accounts.models import Workspace


def default_sim_time():
    return datetime(2026, 12, 22, 9, 0, 0, tzinfo=timezone.utc)


class SimulationClock(models.Model):
    """Single centralized simulated clock per workspace."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.OneToOneField(Workspace, on_delete=models.CASCADE, related_name="simulation_clock")
    current_time = models.DateTimeField(default=default_sim_time)
    day_number = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def current_date(self):
        return self.current_time.date()

    def __str__(self):
        return f"Day {self.day_number} ({self.current_time.isoformat()})"


class SimulationEvent(models.Model):
    class EventType(models.TextChoices):
        CLOCK_ADVANCE = "clock_advance", "Clock Advance"
        EMAIL_OPEN = "email_open", "Email Open"
        EMAIL_REPLY = "email_reply", "Email Reply"
        EMAIL_BOUNCE = "email_bounce", "Email Bounce"
        UNSUBSCRIBE = "unsubscribe", "Unsubscribe"
        LINKEDIN_ACCEPT = "linkedin_accept", "LinkedIn Accepted"
        LINKEDIN_REPLY = "linkedin_reply", "LinkedIn Reply"
        PHONE_CALL = "phone_call", "Phone Call"
        MEETING_MISSED = "meeting_missed", "Meeting Missed"
        SCHEDULER_RUN = "scheduler_run", "Scheduler Run"
        RESET = "reset", "Demo Reset"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="simulation_events")
    event_type = models.CharField(max_length=40, choices=EventType.choices, db_index=True)
    description = models.TextField()
    payload = models.JSONField(default=dict, blank=True)
    simulated_time = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.event_type} @ {self.simulated_time.date()}"
