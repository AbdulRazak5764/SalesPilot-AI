from datetime import timedelta
from apps.simulation.models import SimulationClock, SimulationEvent


def get_or_create_clock(workspace) -> SimulationClock:
    clock, _ = SimulationClock.objects.get_or_create(workspace=workspace)
    return clock


def advance_clock(workspace, days: int, note: str = "") -> SimulationClock:
    if days < 1:
        raise ValueError("Days to advance must be at least 1.")
    clock = get_or_create_clock(workspace)
    old_time = clock.current_time
    clock.current_time = clock.current_time + timedelta(days=days)
    clock.day_number += days
    clock.save(update_fields=["current_time", "day_number", "updated_at"])

    SimulationEvent.objects.create(
        workspace=workspace,
        event_type=SimulationEvent.EventType.CLOCK_ADVANCE,
        description=note or f"Advanced simulated clock by {days} day(s) to Day {clock.day_number} ({clock.current_date}).",
        payload={"days": days, "from": old_time.isoformat(), "to": clock.current_time.isoformat()},
        simulated_time=clock.current_time,
    )
    return clock
