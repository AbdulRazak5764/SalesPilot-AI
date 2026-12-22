import uuid
from django.conf import settings
from django.db import models
from apps.accounts.models import Workspace


class AuditLog(models.Model):
    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        BLOCKED = "blocked", "Blocked"
        SUCCESS = "success", "Success"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="audit_logs")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs"
    )
    actor_label = models.CharField(max_length=120, default="system")
    action = models.CharField(max_length=100, db_index=True)
    entity_type = models.CharField(max_length=80, db_index=True)
    entity_id = models.CharField(max_length=100, blank=True, default="")
    severity = models.CharField(max_length=20, choices=Severity.choices, default=Severity.INFO)
    summary = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    simulated_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.severity}] {self.action} - {self.summary[:60]}"
