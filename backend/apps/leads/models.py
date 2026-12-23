import uuid
from django.db import models
from apps.accounts.models import Workspace
from apps.icp.models import ICP


class Company(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="companies")
    name = models.CharField(max_length=180)
    domain = models.CharField(max_length=180, db_index=True)
    industry = models.CharField(max_length=120, blank=True, default="")
    employee_count = models.PositiveIntegerField(default=50)
    location = models.CharField(max_length=150, blank=True, default="")
    description = models.TextField(blank=True, default="")
    is_fictional = models.BooleanField(default=True)
    is_paused_for_human = models.BooleanField(default=False)
    paused_reason = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        unique_together = ("workspace", "domain")

    def __str__(self):
        return f"{self.name} ({self.domain})"


class Contact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="contacts")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="contacts")
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(db_index=True)
    job_title = models.CharField(max_length=150)
    linkedin_url = models.URLField(blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    sequence_paused = models.BooleanField(default=False)
    pause_reason = models.CharField(max_length=255, blank=True, default="")
    is_fictional = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["company__name", "last_name"]
        unique_together = ("workspace", "email")

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self):
        return f"{self.full_name} <{self.email}>"


class BuyingSignal(models.Model):
    class SignalType(models.TextChoices):
        HIRING = "hiring", "Hiring Surge"
        EXPANSION = "expansion", "Team Expansion"
        TECH_SHIFT = "tech_shift", "Process Change"
        FUNDING = "funding", "Growth Milestone"
        JOB_POST = "job_post", "Recruiter Job Post"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="buying_signals")
    signal_type = models.CharField(max_length=32, choices=SignalType.choices, default=SignalType.HIRING)
    summary = models.CharField(max_length=255)
    evidence = models.TextField(blank=True, default="")
    strength = models.PositiveIntegerField(default=15)  # 1-20
    detected_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.company.name}: {self.summary}"


class Lead(models.Model):
    class Source(models.TextChoices):
        DISCOVERY = "discovery", "AI Discovery"
        INBOUND = "inbound", "Inbound Form"
        CSV_IMPORT = "csv_import", "CSV Import"
        MANUAL = "manual", "Manual Entry"

    class Status(models.TextChoices):
        NEW = "new", "New"
        QUALIFIED = "qualified", "Qualified"
        DISQUALIFIED = "disqualified", "Disqualified"
        SUPPRESSED = "suppressed", "Suppressed / DNC"
        ACTIVE = "active", "Outreach Active"
        REPLIED = "replied", "Replied"
        HANDOFF = "handoff", "Human Handoff"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="leads")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="leads")
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="leads")
    icp = models.ForeignKey(ICP, on_delete=models.SET_NULL, null=True, blank=True, related_name="leads")
    source = models.CharField(max_length=24, choices=Source.choices, default=Source.DISCOVERY)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.NEW, db_index=True)
    score = models.PositiveIntegerField(default=0, db_index=True)
    explanation = models.TextField(blank=True, default="")
    pain_point = models.CharField(max_length=255, blank=True, default="")
    is_duplicate = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-score", "-created_at"]
        unique_together = ("workspace", "contact")

    def __str__(self):
        return f"{self.contact.full_name} @ {self.company.name} (Score {self.score})"


class LeadScore(models.Model):
    """Deterministic explainable score breakdown (max 100)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lead = models.OneToOneField(Lead, on_delete=models.CASCADE, related_name="score_detail")
    industry_fit = models.PositiveIntegerField(default=0)        # /25
    company_size_fit = models.PositiveIntegerField(default=0)    # /20
    job_title_relevance = models.PositiveIntegerField(default=0) # /15
    pain_point_relevance = models.PositiveIntegerField(default=0)# /20
    buying_signal_strength = models.PositiveIntegerField(default=0) # /20
    total_score = models.PositiveIntegerField(default=0)
    breakdown_notes = models.JSONField(default=dict)
    scored_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Score({self.lead.contact.full_name}: {self.total_score}/100)"


class SuppressionRecord(models.Model):
    """Do-Not-Contact list enforced at ingestion, drafting, approval, and sending."""

    class Reason(models.TextChoices):
        CUSTOMER = "customer", "Existing Customer"
        COMPETITOR = "competitor", "Competitor"
        UNSUBSCRIBED = "unsubscribed", "Unsubscribed"
        BOUNCED = "bounced", "Bounced"
        MANUAL = "manual", "Manual Suppression"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="suppressions")
    email = models.EmailField(blank=True, default="", db_index=True)
    domain = models.CharField(max_length=180, blank=True, default="", db_index=True)
    company_name = models.CharField(max_length=180, blank=True, default="")
    reason = models.CharField(max_length=32, choices=Reason.choices, db_index=True)
    notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        target = self.email or self.domain or self.company_name
        return f"DNC[{self.reason}]: {target}"


class CompanyResearch(models.Model):
    """Stores real web research results with source attribution & prompt-injection flags."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="company_researches")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="research_records")
    query = models.CharField(max_length=255)
    provider = models.CharField(max_length=40, default="duckduckgo")
    summary = models.TextField(blank=True, default="unknown")
    sources = models.JSONField(default=list, blank=True)  # [{title, url, snippet}]
    extracted_facts = models.JSONField(default=dict, blank=True)
    prompt_injection_detected = models.BooleanField(default=False)
    injection_notes = models.TextField(blank=True, default="")
    llm_model_used = models.CharField(max_length=80, blank=True, default="")
    researched_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-researched_at"]

    def __str__(self):
        return f"Research({self.company.name} via {self.provider})"
