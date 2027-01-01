
# University Timetable Optimizer

An automated scheduling system designed to generate
conflict-free university timetables using constraint
optimization algorithms.

## Day 1 status

Day 1 covers the FastAPI and React scaffolds, the SQLite data model, and local
CSV import. The sample contains three sections that require five weekly
meetings. Import validation checks the CSV structure, field values, uniqueness,
and foreign keys. The tests verify that an invalid import rolls back and the
database can then accept a corrected dataset.

- [SQLite schema](backend/schema.sql)
- [Scheduling constraints](code/constraints.md)
- [Import validation tests](tester/test_import_data.py)

## Day 2 greedy scheduler

Generate and validate a timetable from an imported database. From the
repository root in PowerShell, run the following command. Use the existing
`timetable.db` if you already imported the sample.

```powershell
.\.venv\Scripts\python.exe -m backend.schedule timetable.db
```

The sample returns `VALID | 5/5 sessions assigned`. The command reads the
database and prints the assignments. The scheduler prioritizes sections with
fewer eligible room and slot combinations. It tries the earliest slots and
smallest eligible rooms first.

The independent checker reports placement conflicts and missing sessions.
The command exits with code 0 for `VALID`, 1 for `INCOMPLETE` or `INVALID`,
and 2 when it cannot read the database. An incomplete greedy result can come
from an impossible dataset or from earlier choices in a dataset that has a
feasible schedule.

- [Greedy scheduler](backend/greedy_scheduler.py)
- [Independent checker](backend/schedule_validation.py)
- [Day 2 tests](tester/test_schedule.py)

## Day 3 CP-SAT optimizer

Run the optimizer and compare it with the greedy baseline from the repository
root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m backend.schedule timetable.db --algorithm cp-sat --time-limit 5
.\.venv\Scripts\python.exe -m backend.schedule timetable.db --algorithm compare --time-limit 5
```

The optimizer minimizes the number of meetings that start before 10:00.
Comparison mode reports that penalty for each independently validated complete
schedule and measures the runtime of each algorithm. CP-SAT runtime includes
model construction and search. The time limit applies to the search and
defaults to five seconds. Both algorithms assign all five sample meetings with
a penalty of 2. The sample test suite also includes a case where CP-SAT lowers
the greedy score from 1 to 0.

- `OPTIMAL` means CP-SAT found a valid schedule and proved the minimum penalty.
- `FEASIBLE` means CP-SAT found a valid schedule and optimality is unproven.
- `INFEASIBLE` means the hard constraints rule out a complete schedule.
- `UNKNOWN` means the search ended without a schedule or an infeasibility proof.

Comparison mode uses the optimizer's result for its exit status. Exit code 0
means it returned an independently validated complete schedule.

- [CP-SAT model](backend/cp_sat_scheduler.py)
- [Scheduling tests](tester/test_schedule.py)

## Planned features

- Automated timetable generation
- Instructor conflict detection
- Classroom allocation
- Classroom capacity validation
- Student cohort conflict detection
- Schedule optimization
- Interactive timetable visualization
- CSV export

## Technology Stack

- Frontend: React, Vite
- Backend: Python, FastAPI
- Database: SQLite
- Optimization: Google OR-Tools
- Testing: Pytest
- Version Control: Git and GitHub

## Project Objectives

- Automate university timetable scheduling.
- Eliminate scheduling conflicts.
- Optimize classroom utilization.
- Compare greedy and constraint-based algorithms.

## Project layout

| Directory | Contents |
| --- | --- |
| `backend/` | FastAPI, SQLite, CSV import, and scheduling and validation modules |
| `frontend/` | React and Vite starter |
| `code/` | Scheduling rules for the algorithm implementation |
| `tester/` | Import, scheduler, and conflict-checker tests |
| `data/sample/` | Synthetic CSV dataset |

## Local setup

Use Python 3.12 or 3.13 and Node.js 22.12 or newer. From the repository root
in PowerShell, create the Python environment and install dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt -r tester/requirements.txt
```

The CSV importer uses Python's standard library. Load the sample fixture into a
new database and run the tests from the repository root.

```powershell
.\.venv\Scripts\python.exe -m backend.import_data data/sample timetable.db
.\.venv\Scripts\python.exe -m pytest tester
```

The sample import creates 3 courses, 2 instructors, 2 cohorts, 2 rooms, 5 slots,
3 sections, and 6 instructor availability records. The assignment table starts
empty. If `timetable.db` already contains the sample, use it as-is or pass a
different filename to import again. An invalid row reports its CSV filename and
line number, and the import transaction rolls back.

To run the FastAPI scaffold locally, start Uvicorn from the repository root
and open `http://127.0.0.1:8000/health`.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

In a separate terminal, start the React scaffold and open
`http://localhost:5173`.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Run `npm.cmd run build` from `frontend/` to verify the production build.

## CSV format

An import directory must contain all seven UTF-8 CSV files. Use the headers
and column order in `data/sample/`. IDs are case-sensitive and unique within
their table. Sizes, capacities, and session counts are positive whole numbers.
Use `lecture` or `lab` for room types, `Mon` through `Sun` for weekdays, and
whole-hour starts in 24-hour `HH:00` format. A section references one course,
one instructor, and one cohort. Each listed instructor/slot pair is a slot that
instructor can teach.

See [scheduling constraints](code/constraints.md) for the meeting and room
allocation rules.

## Screenshots

Coming soon.

## Author

Haziq Hussain

## License

MIT
