import sqlite3
from dataclasses import dataclass


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class Section:
    instructor_id: str
    cohort_id: str
    cohort_size: int
    sessions_per_week: int
    room_type: str


@dataclass(frozen=True)
class Room:
    capacity: int
    room_type: str


@dataclass(frozen=True)
class Slot:
    weekday: str
    start_time: str


@dataclass(frozen=True)
class Assignment:
    section_id: str
    session_number: int
    room_id: str
    slot_id: str


@dataclass(frozen=True)
class ScheduleData:
    sections: dict[str, Section]
    rooms: dict[str, Room]
    slots: dict[str, Slot]
    availability: frozenset[tuple[str, str]]


def eligible_resources(data: ScheduleData) -> dict[str, tuple[list[str], list[str]]]:
    """Return eligible rooms and slots for each section, in placement order."""
    room_order = sorted(
        data.rooms, key=lambda room_id: (data.rooms[room_id].capacity, room_id),
    )
    slot_order = sorted(
        data.slots,
        key=lambda slot_id: (
            WEEKDAYS.index(data.slots[slot_id].weekday), data.slots[slot_id].start_time,
        ),
    )
    eligibility = {}
    for section_id, section in data.sections.items():
        rooms = [
            room_id for room_id in room_order
            if data.rooms[room_id].room_type == section.room_type
            and data.rooms[room_id].capacity >= section.cohort_size
        ]
        slots = [
            slot_id for slot_id in slot_order
            if (section.instructor_id, slot_id) in data.availability
        ]
        eligibility[section_id] = rooms, slots
    return eligibility


def load_schedule_data(connection: sqlite3.Connection) -> ScheduleData:
    """Load the scheduling inputs from a Day 1 database."""
    sections = {
        section_id: Section(instructor, cohort, size, sessions, room_type)
        for section_id, instructor, cohort, size, sessions, room_type in connection.execute(
            """
            SELECT sections.id, instructor_id, cohort_id, cohorts.size,
                   sessions_per_week, room_type
            FROM sections
            JOIN cohorts ON cohorts.id = sections.cohort_id
            """
        )
    }
    rooms = {
        room_id: Room(capacity, room_type)
        for room_id, capacity, room_type in connection.execute(
            "SELECT id, capacity, room_type FROM rooms"
        )
    }
    slots = {
        slot_id: Slot(weekday, start_time)
        for slot_id, weekday, start_time in connection.execute(
            "SELECT id, weekday, start_time FROM slots"
        )
    }
    availability = frozenset(connection.execute(
        "SELECT instructor_id, slot_id FROM instructor_availability"
    ))
    return ScheduleData(sections, rooms, slots, availability)
