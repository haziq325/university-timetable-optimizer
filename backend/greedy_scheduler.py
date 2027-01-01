from backend.schedule_data import Assignment, ScheduleData, WEEKDAYS


def generate_greedy_schedule(data: ScheduleData) -> list[Assignment]:
    """Assign each section's meetings greedily, returning any partial schedule."""
    room_order = sorted(
        data.rooms, key=lambda room_id: (data.rooms[room_id].capacity, room_id),
    )
    slot_order = sorted(
        data.slots,
        key=lambda slot_id: (
            WEEKDAYS.index(data.slots[slot_id].weekday), data.slots[slot_id].start_time,
        ),
    )
    eligible_rooms: dict[str, list[str]] = {}
    available_slots: dict[str, list[str]] = {}
    for section_id, section in data.sections.items():
        eligible_rooms[section_id] = [
            room_id for room_id in room_order
            if data.rooms[room_id].room_type == section.room_type
            and data.rooms[room_id].capacity >= section.cohort_size
        ]
        available_slots[section_id] = [
            slot_id for slot_id in slot_order
            if (section.instructor_id, slot_id) in data.availability
        ]

    # Give sections with fewer eligible placements first choice.
    section_order = sorted(
        data.sections,
        key=lambda section_id: (
            len(eligible_rooms[section_id]) * len(available_slots[section_id]),
            -data.sections[section_id].sessions_per_week,
            section_id,
        ),
    )
    occupied_rooms: set[tuple[str, str]] = set()
    occupied_instructors: set[tuple[str, str]] = set()
    occupied_cohorts: set[tuple[str, str]] = set()
    assignments: list[Assignment] = []
    for section_id in section_order:
        section = data.sections[section_id]
        session_number = 1
        for slot_id in available_slots[section_id]:
            instructor_slot = (section.instructor_id, slot_id)
            cohort_slot = (section.cohort_id, slot_id)
            if instructor_slot in occupied_instructors or cohort_slot in occupied_cohorts:
                continue
            room_id = next(
                (
                    room for room in eligible_rooms[section_id]
                    if (room, slot_id) not in occupied_rooms
                ),
                None,
            )
            if room_id is None:
                continue
            assignments.append(Assignment(section_id, session_number, room_id, slot_id))
            occupied_rooms.add((room_id, slot_id))
            occupied_instructors.add(instructor_slot)
            occupied_cohorts.add(cohort_slot)
            if session_number == section.sessions_per_week:
                break
            session_number += 1
    return assignments
