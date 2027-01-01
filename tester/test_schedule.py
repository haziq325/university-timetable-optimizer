import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from ortools.sat.python import cp_model

from backend.cp_sat_scheduler import optimize_schedule
from backend.greedy_scheduler import generate_greedy_schedule
from backend.import_data import import_dataset
from backend.schedule_data import Assignment, Room, ScheduleData, Section, Slot, load_schedule_data
from backend.schedule_quality import schedule_penalty
from backend.schedule_validation import validate_schedule


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def database():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "timetable.db"
        import_dataset(ROOT / "data" / "sample", path)
        yield path


@pytest.fixture
def data(database):
    with closing(sqlite3.connect(database)) as connection:
        return load_schedule_data(connection)


def test_greedy_schedule_assigns_all_sample_sessions(data):
    assignments = generate_greedy_schedule(data)

    assert len(assignments) == 5
    assert assignments == generate_greedy_schedule(data)
    assert validate_schedule(data, assignments) == []


@pytest.mark.parametrize(("assignments", "expected_issues"), [
    (
        [Assignment("S01", 1, "R01", "T01"), Assignment("S03", 1, "R01", "T01")],
        {"room_overlap", "missing_sessions"},
    ),
    (
        [Assignment("S01", 1, "R01", "T01"), Assignment("S02", 1, "R02", "T01")],
        {"instructor_overlap", "cohort_overlap", "missing_sessions"},
    ),
    (
        [Assignment("S02", 1, "R01", "T03")],
        {"room_type", "instructor_unavailable", "missing_sessions"},
    ),
    (
        [Assignment("S02", 1, "R02", "T01"), Assignment("S02", 1, "R02", "T02")],
        {"duplicate_session", "missing_sessions"},
    ),
    (
        [Assignment("S01", 3, "R01", "T01"), Assignment("unknown", 1, "R99", "T99")],
        {"invalid_session", "unknown_section", "unknown_room", "unknown_slot", "missing_sessions"},
    ),
])
def test_validator_checks_proposed_assignments(data, assignments, expected_issues):
    assert {issue.code for issue in validate_schedule(data, assignments)} == expected_issues


def test_room_capacity_is_checked_by_scheduler_and_validator(database):
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("UPDATE rooms SET capacity = 19 WHERE id = 'R01'")
        data = load_schedule_data(connection)

    assignments = generate_greedy_schedule(data)
    assert len(assignments) == 1
    assert {issue.code for issue in validate_schedule(data, assignments)} == {"missing_sessions"}

    invalid_assignment = Assignment("S01", 1, "R01", "T02")
    issues = validate_schedule(data, [*assignments, invalid_assignment])
    assert {issue.code for issue in issues} == {"room_capacity", "missing_sessions"}


@pytest.mark.parametrize(("room_capacity", "exit_code", "status"), [
    (40, 0, "VALID | 5/5 sessions assigned"),
    (19, 1, "INCOMPLETE | 1/5 sessions assigned"),
])
def test_cli_checks_complete_and_impossible_datasets(database, room_capacity, exit_code, status):
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("UPDATE rooms SET capacity = ? WHERE id = 'R01'", (room_capacity,))

    result = subprocess.run(
        [sys.executable, "-m", "backend.schedule", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )

    assert result.returncode == exit_code, result.stderr
    assert result.stdout.splitlines()[0] == status
    if exit_code == 1:
        assert "S01 is missing sessions 1-2." in result.stdout
        assert "S03 is missing sessions 1-2." in result.stdout
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT count(*) FROM assignments").fetchone() == (0,)


def test_cp_sat_improves_early_slot_penalty():
    data = ScheduleData(
        sections={"S01": Section("I01", "C01", 25, 1, "lecture")},
        rooms={
            "R01": Room(30, "lecture"),
            "R02": Room(20, "lecture"),
            "R03": Room(30, "lab"),
        },
        slots={"T01": Slot("Mon", "09:00"), "T02": Slot("Mon", "10:00")},
        availability=frozenset({("I01", "T01"), ("I01", "T02")}),
    )

    baseline = generate_greedy_schedule(data)
    result = optimize_schedule(data, time_limit=5)

    assert result.status == "OPTIMAL"
    assert result.assignments == (Assignment("S01", 1, "R01", "T02"),)
    assert validate_schedule(data, result.assignments) == []
    assert schedule_penalty(data, result.assignments) == 0
    assert schedule_penalty(data, baseline) == 1


@pytest.mark.parametrize("shared_resource", ["room", "instructor", "cohort"])
def test_cp_sat_rejects_unavoidable_overlap(shared_resource):
    instructor = "I01" if shared_resource == "instructor" else "I02"
    cohort = "C01" if shared_resource == "cohort" else "C02"
    rooms = {"R01": Room(30, "lecture")}
    if shared_resource != "room":
        rooms["R02"] = Room(30, "lecture")
    data = ScheduleData(
        sections={
            "S01": Section("I01", "C01", 25, 1, "lecture"),
            "S02": Section(instructor, cohort, 25, 1, "lecture"),
        },
        rooms=rooms,
        slots={"T01": Slot("Mon", "10:00")},
        availability=frozenset({("I01", "T01"), (instructor, "T01")}),
    )

    result = optimize_schedule(data, time_limit=5)

    assert result.status == "INFEASIBLE"
    assert result.assignments == ()


def test_cp_sat_reports_unknown_without_reading_solution(data, monkeypatch):
    def stop_search(solver, model):
        assert solver.parameters.max_time_in_seconds == 0.01
        return cp_model.UNKNOWN

    monkeypatch.setattr(cp_model.CpSolver, "solve", stop_search)
    result = optimize_schedule(data, time_limit=0.01)

    assert result.status == "UNKNOWN"
    assert result.assignments == ()


def test_cp_sat_returns_feasible_schedule_before_optimality_proof(data, monkeypatch):
    solve = cp_model.CpSolver.solve

    def return_feasible(solver, model):
        assert solve(solver, model) == cp_model.OPTIMAL
        return cp_model.FEASIBLE

    monkeypatch.setattr(cp_model.CpSolver, "solve", return_feasible)
    result = optimize_schedule(data, time_limit=5)

    assert result.status == "FEASIBLE"
    assert len(result.assignments) == 5
    assert validate_schedule(data, result.assignments) == []


def test_cli_compares_schedulers(database):
    result = subprocess.run(
        [sys.executable, "-m", "backend.schedule", str(database), "--algorithm", "compare"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "VALID | 5/5 sessions assigned | Early-slot penalty 2 | Runtime" in result.stdout
    assert "OPTIMAL | 5/5 sessions assigned | Early-slot penalty 2 | Runtime" in result.stdout
