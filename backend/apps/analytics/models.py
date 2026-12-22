import uuid
from django.conf import settings
from django.db import models
from apps.accounts.models import Workspace
from apps.campaigns.models import Campaign


class CampaignMetrics(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="campaign_metrics")
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="metrics_snapshots")
    snapshot_date = models.DateField()
    sent_count = models.PositiveIntegerField(default=0)
    open_count = models.PositiveIntegerField(default=0)
    reply_count = models.PositiveIntegerField(default=0)
    positive_reply_count = models.PositiveIntegerField(default=0)
    meeting_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-snapshot_date"]


class LearningRecommendation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending Review"
        APPROVED = "approved", "Approved"
        DISMISSED = "dismissed", "Dismissed"

    class Category(models.TextChoices):
        ICP = "icp", "ICP Refinement"
        MESSAGING = "messaging", "Messaging Angle"
        CHANNEL = "channel", "Channel Mix"
        PAIN_POINT = "pain_point", "Pain Point Focus"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="learning_recommendations")
    category = models.CharField(max_length=24, choices=Category.choices, default=Category.MESSAGING)
    title = models.CharField(max_length=180)
    rationale = models.TextField()
    suggested_change = models.JSONField(default=dict, blank=True)
    evidence_metrics = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
