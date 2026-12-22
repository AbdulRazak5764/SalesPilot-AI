from apps.audit.models import AuditLog
from apps.simulation.models import SimulationClock


def log_audit(
    workspace,
    action: str,
    entity_type: str,
    summary: str,
    *,
    actor=None,
    actor_label: str = "system",
    entity_id: str = "",
    severity: str = AuditLog.Severity.INFO,
    metadata: dict | None = None,
):
    clock = SimulationClock.objects.filter(workspace=workspace).first()
    sim_date = clock.current_date if clock else None
    return AuditLog.objects.create(
        workspace=workspace,
        actor=actor,
        actor_label=actor.full_name if actor else actor_label,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        severity=severity,
        summary=summary,
        metadata=metadata or {},
        simulated_date=sim_date,
    )
