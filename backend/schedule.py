import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from backend.greedy_scheduler import generate_greedy_schedule
from backend.schedule_data import load_schedule_data
from backend.schedule_validation import validate_schedule


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate and check a greedy timetable from a local SQLite dataset.",
    )
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    try:
        database = args.database.resolve().as_uri()
        with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
            connection.execute("BEGIN")
            data = load_schedule_data(connection)
    except (OSError, sqlite3.Error) as error:
        parser.exit(2, f"Could not read {args.database}: {error}\n")

    assignments = generate_greedy_schedule(data)
    issues = validate_schedule(data, assignments)
    required = sum(section.sessions_per_week for section in data.sections.values())
    if not issues:
        status = "VALID"
    elif all(issue.code == "missing_sessions" for issue in issues):
        status = "INCOMPLETE"
    else:
        status = "INVALID"
    print(f"{status} | {len(assignments)}/{required} sessions assigned")
    for assignment in assignments:
        slot = data.slots[assignment.slot_id]
        print(
            f"{assignment.section_id} session {assignment.session_number} | "
            f"{slot.weekday} {slot.start_time} | {assignment.room_id}"
        )
    for issue in issues:
        print(f"- {issue.message}")
    if issues:
        parser.exit(1)


if __name__ == "__main__":
    main()
