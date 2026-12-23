import uuid
from django.conf import settings
from django.db import models
from apps.accounts.models import Workspace
from apps.icp.models import ICP
from apps.leads.models import Company, Contact, Lead


class Campaign(models.Model):
    class Mode(models.TextChoices):
        APPROVAL_FIRST = "approval_first", "Approval First (Human Control)"
        AUTOMATIC = "automatic", "Automatic Within Limits"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="campaigns")
    icp = models.ForeignKey(ICP, on_delete=models.SET_NULL, null=True, blank=True, related_name="campaigns")
    name = models.CharField(max_length=180)
    description = models.TextField(blank=True, default="")
    mode = models.CharField(max_length=24, choices=Mode.choices, default=Mode.APPROVAL_FIRST)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    daily_limit = models.PositiveIntegerField(default=5)
    total_limit = models.PositiveIntegerField(default=50)
    auto_mode_confirmed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.mode}, {self.status})"


class CampaignLead(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="campaign_leads")
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="campaign_enrollments")
    current_step = models.PositiveIntegerField(default=1)
    is_paused = models.BooleanField(default=False)
    pause_reason = models.CharField(max_length=255, blank=True, default="")
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("campaign", "lead")


class OutreachSequence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.OneToOneField(Campaign, on_delete=models.CASCADE, related_name="sequence")
    name = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)


class SequenceStep(models.Model):
    class Channel(models.TextChoices):
        EMAIL = "email", "Email"
        WHATSAPP = "whatsapp", "WhatsApp (Sandbox)"
        LINKEDIN_CONNECT = "linkedin_connect", "LinkedIn Connection (Manual)"
        LINKEDIN_DM = "linkedin_dm", "LinkedIn DM (Manual)"
        PHONE = "phone", "Phone Call (Simulated)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sequence = models.ForeignKey(OutreachSequence, on_delete=models.CASCADE, related_name="steps")
    step_order = models.PositiveIntegerField()
    channel = models.CharField(max_length=24, choices=Channel.choices)
    delay_days = models.PositiveIntegerField(default=0)
    purpose = models.CharField(max_length=160, blank=True, default="")

    class Meta:
        ordering = ["step_order"]
        unique_together = ("sequence", "step_order")


class Message(models.Model):
    class Channel(models.TextChoices):
        EMAIL = "email", "Email"
        WHATSAPP = "whatsapp", "WhatsApp (Sandbox)"
        LINKEDIN_CONNECT = "linkedin_connect", "LinkedIn Connection (Manual)"
        LINKEDIN_DM = "linkedin_dm", "LinkedIn DM (Manual)"
        PHONE = "phone", "Phone Call (Simulated)"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING_APPROVAL = "pending_approval", "Awaiting Approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        SENT = "sent", "Sent (Simulated)"
        MANUAL_TASK = "manual_task", "Manual LinkedIn Task"
        MANUAL_COMPLETED = "manual_completed", "Manual Task Completed"
        BLOCKED = "blocked", "Blocked by Safety Guard"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="messages")
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="messages")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="messages")
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="messages")
    channel = models.CharField(max_length=24, choices=Channel.choices, db_index=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING_APPROVAL, db_index=True)
    current_version = models.PositiveIntegerField(default=1)
    subject = models.CharField(max_length=255, blank=True, default="")
    body = models.TextField()
    message_idea = models.CharField(max_length=160, blank=True, default="")
    pain_point = models.CharField(max_length=200, blank=True, default="")
    cited_fact_codes = models.JSONField(default=list, blank=True)
    scheduled_day = models.PositiveIntegerField(default=1)
    blocked_reason = models.TextField(blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)
    sent_simulated_date = models.DateField(null=True, blank=True)
    outcome = models.CharField(max_length=60, blank=True, default="")
    # Round 2: Idempotency & real sandbox provider delivery metadata
    idempotency_key = models.CharField(max_length=120, blank=True, default="", db_index=True)
    provider_name = models.CharField(max_length=80, blank=True, default="")
    provider_message_id = models.CharField(max_length=160, blank=True, default="")
    delivery_status = models.CharField(max_length=40, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.channel}] {self.contact.full_name} v{self.current_version} ({self.status})"


class MessageVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField()
    subject = models.CharField(max_length=255, blank=True, default="")
    body = models.TextField()
    edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    edit_note = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version_number"]
        unique_together = ("message", "version_number")


class Approval(models.Model):
    """Exact version-bound human approval decision."""

    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="approvals")
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="approvals")
    message_version = models.PositiveIntegerField()
    decision = models.CharField(max_length=20, choices=Decision.choices)
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approvals"
    )
    note = models.TextField(blank=True, default="")
    is_batch = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
