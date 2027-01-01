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
