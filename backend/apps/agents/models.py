import uuid
from django.db import models
from apps.accounts.models import Workspace


class AgentExecution(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="agent_executions")
    agent_name = models.CharField(max_length=100, db_index=True)
    task = models.CharField(max_length=180)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.COMPLETED)
    model_used = models.CharField(max_length=80, blank=True, default="deterministic")
    input_reference = models.JSONField(default=dict, blank=True)
    output_reference = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True, default="")
    tokens_estimated = models.PositiveIntegerField(default=0)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=10, decimal_places=6, default=0)
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.agent_name} — {self.task} ({self.status})"
