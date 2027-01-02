import argparse
import csv
import platform
import sys
from statistics import median

import ortools

from backend.schedule_data import Room, ScheduleData, Section, Slot, WEEKDAYS
from backend.schedule_run import run_schedule


def synthetic_data(meetings: int) -> ScheduleData:
    slots = {
        f"{weekday}-{hour}": Slot(weekday, hour)
        for weekday in WEEKDAYS[:5]
        for hour in ("09:00", "10:00", "11:00", "13:00")
    }
    sections = {
        f"S{index:02}": Section(
            f"I{index % 10}", f"C{index % 12}", 20 + 5 * (index % 4), 1,
            ("lecture", "lab")[index % 2],
        )
        for index in range(meetings)
    }
    rooms = {
        f"{kind}-{capacity}": Room(capacity, kind)
        for kind in ("lecture", "lab")
        for capacity in (25, 35, 45)
    }
    availability = frozenset(
        (f"I{instructor}", slot)
        for instructor in range(10)
        for index, slot in enumerate(slots)
        if (instructor + index) % 5 != 0
    )
    return ScheduleData(sections, rooms, slots, availability)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark both schedulers on deterministic inputs.")
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    print(f"Python {platform.python_version()}, OR-Tools {ortools.__version__}, {platform.system()}",
          file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow((
        "meetings", "algorithm", "status", "median_runtime_ms", "unassigned",
        "hard_conflicts", "early_penalty",
    ))
    for meetings in (10, 30, 60):
        data = synthetic_data(meetings)
        for algorithm in ("greedy", "cp-sat"):
            runs = [run_schedule(data, algorithm) for _ in range(args.repeats)]
            # Report each outcome separately if a time-limited search varies across runs.
            outcomes = {}
            for run in runs:
                metrics = run["metrics"]
                key = (
                    run["status"], metrics["unassigned"], metrics["hard_conflicts"],
                    metrics["early_penalty"],
                )
                outcomes.setdefault(key, []).append(metrics["runtime_ms"])
            for (status, unassigned, conflicts, penalty), runtimes in outcomes.items():
                writer.writerow((
                    meetings, algorithm, status, f"{median(runtimes):.3f}", unassigned,
                    conflicts, penalty,
                ))


if __name__ == "__main__":
    main()
