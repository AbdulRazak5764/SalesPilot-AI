import uuid
from django.conf import settings
from django.db import models
from apps.accounts.models import Workspace
from apps.leads.models import Company, Contact


class PipelineAccount(models.Model):
    class Stage(models.TextChoices):
        NEW = "new", "New"
        QUALIFIED = "qualified", "Qualified"
        OUTREACH_DRAFTED = "outreach_drafted", "Outreach Drafted"
        AWAITING_APPROVAL = "awaiting_approval", "Awaiting Approval"
        OUTREACH_ACTIVE = "outreach_active", "Outreach Active"
        REPLIED = "replied", "Replied"
        INTERESTED = "interested", "Interested"
        MEETING_REQUESTED = "meeting_requested", "Meeting Requested"
        MEETING_BOOKED = "meeting_booked", "Meeting Booked"
        NOT_INTERESTED = "not_interested", "Not Interested"
        DISQUALIFIED = "disqualified", "Disqualified"
        DO_NOT_CONTACT = "do_not_contact", "Do Not Contact"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="pipeline_accounts")
    company = models.OneToOneField(Company, on_delete=models.CASCADE, related_name="pipeline_account")
    primary_contact = models.ForeignKey(
        Contact, on_delete=models.SET_NULL, null=True, blank=True, related_name="pipeline_accounts"
    )
    stage = models.CharField(max_length=32, choices=Stage.choices, default=Stage.NEW, db_index=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="owned_accounts"
    )
    next_action = models.CharField(max_length=255, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-updated_at"]


class Meeting(models.Model):
    class Status(models.TextChoices):
        BOOKED = "booked", "Booked"
        RESCHEDULED = "rescheduled", "Rescheduled"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"
        MISSED = "missed", "Missed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="meetings")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="meetings")
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="meetings")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="meetings"
    )
    title = models.CharField(max_length=200)
    scheduled_at = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(default=30)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.BOOKED)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["scheduled_at"]
