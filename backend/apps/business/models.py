import uuid
from django.db import models
from apps.accounts.models import Workspace


class BusinessProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.OneToOneField(Workspace, on_delete=models.CASCADE, related_name="business_profile")
    name = models.CharField(max_length=150)
    website = models.URLField(blank=True, default="")
    tagline = models.CharField(max_length=255, blank=True, default="")
    description = models.TextField()
    industry = models.CharField(max_length=100, default="B2B Software")
    target_region = models.CharField(max_length=120, default="North America & Europe")
    value_proposition = models.TextField(blank=True, default="")
    is_fictional = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class KnowledgeSource(models.Model):
    class SourceType(models.TextChoices):
        WEBSITE = "website", "Website"
        PRODUCT_DOC = "product_doc", "Product Doc"
        MANUAL = "manual", "Manual Entry"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="knowledge_sources")
    title = models.CharField(max_length=200)
    source_type = models.CharField(max_length=32, choices=SourceType.choices, default=SourceType.MANUAL)
    url = models.URLField(blank=True, default="")
    content = models.TextField(blank=True, default="")
    is_approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class KnowledgeFact(models.Model):
    """Approved factual statements used by the No-Invention guard."""

    class Category(models.TextChoices):
        CAPABILITY = "capability", "Capability"
        WORKFLOW = "workflow", "Workflow"
        FEATURE = "feature", "Feature"
        CONSTRAINT = "constraint", "Constraint"
        POSITIONING = "positioning", "Positioning"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="knowledge_facts")
    source = models.ForeignKey(
        KnowledgeSource, on_delete=models.SET_NULL, null=True, blank=True, related_name="facts"
    )
    fact_code = models.CharField(max_length=50, db_index=True)
    category = models.CharField(max_length=32, choices=Category.choices, default=Category.CAPABILITY)
    statement = models.TextField()
    keywords = models.JSONField(default=list, blank=True)
    is_approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["fact_code"]
        unique_together = ("workspace", "fact_code")

    def __str__(self):
        return f"{self.fact_code}: {self.statement[:60]}"
