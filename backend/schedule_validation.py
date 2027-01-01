from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import chain

from backend.schedule_data import Assignment, ScheduleData


@dataclass(frozen=True)
class ScheduleIssue:
    code: str
    message: str


def validate_schedule(
    data: ScheduleData, assignments: Iterable[Assignment],
) -> list[ScheduleIssue]:
    """Check candidate assignments independently of the algorithm that generated them."""
    issues: list[ScheduleIssue] = []
    sessions_by_section: dict[str, set[int]] = defaultdict(set)
    resource_usage: dict[tuple[str, str, str], list[str]] = defaultdict(list)

    for assignment in assignments:
        section_id = assignment.section_id
        session_number = assignment.session_number
        room_id = assignment.room_id
        slot_id = assignment.slot_id
        meeting = f"{section_id} session {session_number}"
        section = data.sections.get(section_id)
        room = data.rooms.get(room_id)
        known_slot = slot_id in data.slots

        if room is None:
            issues.append(ScheduleIssue("unknown_room", f"{meeting} uses unknown room {room_id}."))
        if not known_slot:
            issues.append(ScheduleIssue("unknown_slot", f"{meeting} uses unknown slot {slot_id}."))
        if room is not None and known_slot:
            resource_usage["room", room_id, slot_id].append(meeting)
        if section is None:
            issues.append(ScheduleIssue("unknown_section", f"{meeting} uses an unknown section."))
            continue

        if type(session_number) is not int or not 1 <= session_number <= section.sessions_per_week:
            issues.append(ScheduleIssue(
                "invalid_session", f"{meeting} is outside the section's required sessions.",
            ))
        elif session_number in sessions_by_section[section_id]:
            issues.append(ScheduleIssue("duplicate_session", f"{meeting} has multiple assignments."))
        else:
            sessions_by_section[section_id].add(session_number)

        if room is not None:
            if room.capacity < section.cohort_size:
                issues.append(ScheduleIssue("room_capacity", f"{room_id} is too small for {meeting}."))
            if room.room_type != section.room_type:
                issues.append(ScheduleIssue(
                    "room_type",
                    f"{meeting} needs a {section.room_type} room, but {room_id} is {room.room_type}.",
                ))
        if known_slot:
            if (section.instructor_id, slot_id) not in data.availability:
                issues.append(ScheduleIssue(
                    "instructor_unavailable",
                    f"{section.instructor_id} is unavailable at {slot_id} for {meeting}.",
                ))
            resource_usage["instructor", section.instructor_id, slot_id].append(meeting)
            resource_usage["cohort", section.cohort_id, slot_id].append(meeting)

    for (resource, resource_id, slot_id), meetings in resource_usage.items():
        if len(meetings) > 1:
            issues.append(ScheduleIssue(
                f"{resource}_overlap",
                f"{resource.capitalize()} {resource_id} is double-booked at {slot_id} "
                f"for {', '.join(meetings)}.",
            ))

    for section_id, section in sorted(data.sections.items()):
        next_session = 1
        # Include a value past the end to report any missing tail in the same loop.
        assigned_sessions = sorted(sessions_by_section[section_id])
        for assigned in chain(assigned_sessions, (section.sessions_per_week + 1,)):
            if next_session < assigned:
                missing = f"sessions {next_session}-{assigned - 1}"
                if next_session == assigned - 1:
                    missing = f"session {next_session}"
                issues.append(ScheduleIssue("missing_sessions", f"{section_id} is missing {missing}."))
            next_session = assigned + 1
    return issues
