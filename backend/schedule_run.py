from dataclasses import asdict
from time import perf_counter

from backend.cp_sat_scheduler import optimize_schedule
from backend.greedy_scheduler import generate_greedy_schedule
from backend.schedule_data import ScheduleData
from backend.schedule_quality import schedule_penalty
from backend.schedule_validation import validate_schedule


def run_schedule(data: ScheduleData, algorithm: str, time_limit: float = 5) -> dict:
    started = perf_counter()
    detail = ""
    if algorithm == "greedy":
        assignments = generate_greedy_schedule(data)
        status = "VALID"
    elif algorithm == "cp-sat":
        result = optimize_schedule(data, time_limit)
        assignments = result.assignments
        status = result.status
        detail = result.detail
    else:
        raise ValueError(f"Unknown algorithm {algorithm}")
    runtime = (perf_counter() - started) * 1000

    issues = validate_schedule(data, assignments)
    conflicts = sum(issue.code != "missing_sessions" for issue in issues)
    if status == "VALID" and issues:
        status = "INVALID" if conflicts else "INCOMPLETE"
    elif status in {"OPTIMAL", "FEASIBLE"} and issues:
        status = "INVALID"
    valid = status in {"VALID", "OPTIMAL", "FEASIBLE"}
    required = sum(section.sessions_per_week for section in data.sections.values())
    return {
        "algorithm": algorithm,
        "status": status,
        "valid": valid,
        "detail": detail,
        "metrics": {
            "required": required,
            "assigned": len(assignments),
            "unassigned": max(0, required - len(assignments)),
            "hard_conflicts": conflicts,
            "runtime_ms": runtime,
            "early_penalty": schedule_penalty(data, assignments) if valid else None,
        },
        "issues": [asdict(issue) for issue in issues],
        "assignments": [asdict(assignment) for assignment in assignments],
    }
