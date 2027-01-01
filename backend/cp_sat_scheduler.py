from collections import defaultdict
from dataclasses import dataclass
from math import isfinite

from ortools.sat.python import cp_model

from backend.schedule_data import Assignment, ScheduleData, eligible_resources
from backend.schedule_quality import early_slot_penalty


@dataclass(frozen=True)
class OptimizationResult:
    status: str
    assignments: tuple[Assignment, ...] = ()
    detail: str = ""


def optimize_schedule(data: ScheduleData, time_limit: float) -> OptimizationResult:
    """Find a complete schedule with as few early meetings as possible."""
    if not isfinite(time_limit) or time_limit <= 0:
        raise ValueError("The solver time limit must be positive and finite.")

    model = cp_model.CpModel()
    eligibility = eligible_resources(data)
    sections = sorted(eligibility.items())
    for section_id, (rooms, slots) in sections:
        required = data.sections[section_id].sessions_per_week
        if (not rooms and required) or len(slots) < required:
            return OptimizationResult(
                "INFEASIBLE",
                detail=f"{section_id} requires {required} meetings and has "
                f"{len(rooms)} eligible rooms and {len(slots)} available slots.",
            )

    placements: dict[Assignment, cp_model.IntVar] = {}
    rooms_by_slot: dict[tuple[str, str], list[cp_model.IntVar]] = defaultdict(list)
    instructors_by_slot: dict[tuple[str, str], list[cp_model.IntVar]] = defaultdict(list)
    cohorts_by_slot: dict[tuple[str, str], list[cp_model.IntVar]] = defaultdict(list)
    early_placements: list[cp_model.IntVar] = []

    for section_id, (rooms, slots) in sections:
        section = data.sections[section_id]
        # Meetings of a section are interchangeable. Number them by time to
        # avoid exploring every permutation of an identical timetable.
        previous_slot = None
        for session_number in range(1, section.sessions_per_week + 1):
            meeting_placements = []
            slot_terms = []
            for slot_index, slot_id in enumerate(slots):
                for room_id in rooms:
                    assignment = Assignment(section_id, session_number, room_id, slot_id)
                    placement = model.new_bool_var(f"placement_{len(placements)}")
                    placements[assignment] = placement
                    meeting_placements.append(placement)
                    slot_terms.append(slot_index * placement)
                    rooms_by_slot[room_id, slot_id].append(placement)
                    instructors_by_slot[section.instructor_id, slot_id].append(placement)
                    cohorts_by_slot[section.cohort_id, slot_id].append(placement)
                    if early_slot_penalty(data.slots[slot_id]):
                        early_placements.append(placement)
            model.add_exactly_one(meeting_placements)
            meeting_slot = sum(slot_terms)
            if previous_slot is not None:
                model.add(previous_slot < meeting_slot)
            previous_slot = meeting_slot

    for resource in (rooms_by_slot, instructors_by_slot, cohorts_by_slot):
        for same_slot in resource.values():
            if len(same_slot) > 1:
                model.add_at_most_one(same_slot)
    model.minimize(sum(early_placements))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status == cp_model.MODEL_INVALID:
        return OptimizationResult("MODEL_INVALID", detail=model.validate())
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        assignments = tuple(
            assignment for assignment, placement in placements.items()
            if solver.boolean_value(placement)
        )
        return OptimizationResult(solver.status_name(status), assignments)
    return OptimizationResult(solver.status_name(status))
