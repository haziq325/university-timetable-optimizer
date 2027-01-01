from collections.abc import Iterable

from backend.schedule_data import Assignment, ScheduleData, Slot


def early_slot_penalty(slot: Slot) -> int:
    """Charge one point for a meeting that starts before 10:00."""
    return int(slot.start_time < "10:00")


def schedule_penalty(data: ScheduleData, assignments: Iterable[Assignment]) -> int:
    return sum(early_slot_penalty(data.slots[assignment.slot_id]) for assignment in assignments)
