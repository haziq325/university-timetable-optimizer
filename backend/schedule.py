import argparse
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from math import isfinite
from pathlib import Path
from time import perf_counter

from backend.greedy_scheduler import generate_greedy_schedule
from backend.schedule_data import Assignment, ScheduleData, load_schedule_data
from backend.schedule_quality import schedule_penalty
from backend.schedule_validation import validate_schedule


def print_schedule(
    data: ScheduleData,
    assignments: Sequence[Assignment],
    solver_status: str = "VALID",
    elapsed: float | None = None,
) -> bool:
    issues = validate_schedule(data, assignments)
    required = sum(section.sessions_per_week for section in data.sections.values())
    if not issues:
        status = solver_status
    elif all(issue.code == "missing_sessions" for issue in issues):
        status = "INCOMPLETE"
    else:
        status = "INVALID"
    summary = f"{status} | {len(assignments)}/{required} sessions assigned"
    if elapsed is not None:
        penalty = "n/a" if issues else str(schedule_penalty(data, assignments))
        summary += f" | Early-slot penalty {penalty} | Runtime {elapsed * 1000:.2f} ms"
    print(summary)
    if not issues or solver_status == "VALID":
        for assignment in assignments:
            slot = data.slots.get(assignment.slot_id)
            placement = f"{slot.weekday} {slot.start_time}" if slot else assignment.slot_id
            print(
                f"{assignment.section_id} session {assignment.session_number} | "
                f"{placement} | {assignment.room_id}"
            )
    for issue in issues:
        print(f"- {issue.message}")
    return not issues


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate and check a timetable from a local SQLite dataset.",
    )
    parser.add_argument("database", type=Path)
    parser.add_argument("--algorithm", choices=("greedy", "cp-sat", "compare"), default="greedy")
    parser.add_argument(
        "--time-limit", type=float, default=5.0, metavar="SECONDS",
        help="CP-SAT solver time limit in seconds (default: %(default)s).",
    )
    args = parser.parse_args()
    if not isfinite(args.time_limit) or args.time_limit <= 0:
        parser.error("--time-limit must be positive and finite")
    try:
        database = args.database.resolve().as_uri()
        with closing(sqlite3.connect(f"{database}?mode=ro", uri=True)) as connection:
            connection.execute("BEGIN")
            data = load_schedule_data(connection)
    except (OSError, sqlite3.Error) as error:
        parser.exit(2, f"Could not read {args.database}: {error}\n")

    if args.algorithm == "greedy":
        if not print_schedule(data, generate_greedy_schedule(data)):
            parser.exit(1)
        return

    if args.algorithm == "compare":
        print("Greedy")
        started = perf_counter()
        assignments = generate_greedy_schedule(data)
        print_schedule(data, assignments, elapsed=perf_counter() - started)
        print()

    # Import outside the timed comparison so it measures schedule generation.
    from backend.cp_sat_scheduler import optimize_schedule

    print("CP-SAT")
    started = perf_counter()
    result = optimize_schedule(data, args.time_limit)
    elapsed = perf_counter() - started
    if result.status in ("OPTIMAL", "FEASIBLE"):
        if not print_schedule(data, result.assignments, result.status, elapsed):
            parser.exit(1)
    else:
        print(f"{result.status} | No schedule returned | Runtime {elapsed * 1000:.2f} ms")
        if result.detail:
            print(result.detail)
        parser.exit(1)


if __name__ == "__main__":
    main()
