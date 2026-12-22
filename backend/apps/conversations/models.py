import uuid
from django.conf import settings
from django.db import models
from apps.accounts.models import Workspace
from apps.leads.models import Company, Contact


class Conversation(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        NEEDS_HUMAN = "needs_human", "Needs Human Attention"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="conversations")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="conversations")
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="conversations")
    channel = models.CharField(max_length=24, default="email")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.OPEN)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="conversations"
    )
    last_message_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-last_message_at"]


class Reply(models.Model):
    class Classification(models.TextChoices):
        POSITIVE = "positive", "Positive"
        NEGATIVE = "negative", "Negative"
        OBJECTION = "objection", "Objection"
        INFO_REQUEST = "info_request", "Information Request"
        MEETING_REQUEST = "meeting_request", "Meeting Request"
        OUT_OF_OFFICE = "out_of_office", "Out of Office"
        UNSUBSCRIBE = "unsubscribe", "Unsubscribe"
        UNCLEAR = "unclear", "Unclear"

    class Direction(models.TextChoices):
        INBOUND = "inbound", "Inbound (Prospect)"
        OUTBOUND = "outbound", "Outbound (Team)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="replies")
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="replies")
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="replies")
    channel = models.CharField(max_length=24, default="email")
    direction = models.CharField(max_length=16, choices=Direction.choices, default=Direction.INBOUND)
    body = models.TextField()
    classification = models.CharField(
        max_length=24, choices=Classification.choices, default=Classification.UNCLEAR, db_index=True
    )
    confidence = models.FloatField(default=0.85)
    recommended_action = models.CharField(max_length=255, blank=True, default="")
    drafted_response = models.TextField(blank=True, default="")
    simulated_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
