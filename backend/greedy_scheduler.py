from backend.schedule_data import Assignment, ScheduleData, eligible_resources


def generate_greedy_schedule(data: ScheduleData) -> list[Assignment]:
    """Assign each section's meetings greedily, returning any partial schedule."""
    eligibility = eligible_resources(data)

    # Give sections with fewer eligible placements first choice.
    section_order = sorted(
        data.sections,
        key=lambda section_id: (
            len(eligibility[section_id][0]) * len(eligibility[section_id][1]),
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
        rooms, slots = eligibility[section_id]
        session_number = 1
        for slot_id in slots:
            instructor_slot = (section.instructor_id, slot_id)
            cohort_slot = (section.cohort_id, slot_id)
            if instructor_slot in occupied_instructors or cohort_slot in occupied_cohorts:
                continue
            room_id = next(
                (room_id for room_id in rooms if (room_id, slot_id) not in occupied_rooms),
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
