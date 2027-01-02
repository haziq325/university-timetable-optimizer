# University Timetable Optimizer

Upload a university dataset, generate a conflict-checked weekly timetable, filter
it by cohort, instructor, or room, and export it as CSV.

![Optimized weekly timetable for the sample dataset](docs/timetable.png)

[Two-minute walkthrough](docs/walkthrough.webm)

## Run locally

Use Python 3.12 or 3.13 and Node.js 22.12 or newer. From the repository root in
PowerShell, install the dependencies and start FastAPI.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt -r tester/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

Open a second terminal in the repository root and start React.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [the timetable app](http://localhost:5173). Select all seven CSVs from
`data/sample/`, keep **CP-SAT optimizer** selected, and click **Generate
timetable**. The sample has five meetings and returns **OPTIMAL** with no hard
conflicts. Filtering changes the grid. **Export CSV** downloads the full
schedule. The browser URL includes the saved schedule ID so the timetable can
be reopened while the local API is running.

## Free Hugging Face demo

The [Static Space package](space-demo/) displays the five-meeting sample solved
with CP-SAT. Visitors can filter the timetable and download the sample CSV.
Generating schedules from new CSV files requires the local app described above.

Create a [Hugging Face Space](https://huggingface.co/new-space) with the
**Static** SDK. From the repository root in PowerShell, install the CLI, log in
with a [write token](https://huggingface.co/settings/tokens), and upload the
contents of `space-demo/`. Replace `YOUR_USERNAME/YOUR_SPACE` with the Space ID.

```powershell
.\.venv\Scripts\python.exe -m pip install -U huggingface_hub
.\.venv\Scripts\hf.exe auth login
.\.venv\Scripts\hf.exe upload YOUR_USERNAME/YOUR_SPACE space-demo . --repo-type space
```

Open the Space's **App** tab after the upload. To rebuild the static site after
frontend changes, use this command from the project root.

```powershell
npm.cmd --prefix frontend run build -- --mode space --outDir ../space-demo/site --emptyOutDir
```

## How it works

- **Greedy first-fit** schedules sections with fewer eligible placements first and takes
  the earliest free slot with the smallest eligible room. It is a fast baseline and
  can return an incomplete schedule.
- **OR-Tools CP-SAT** chooses a room and slot for every meeting together. It enforces
  all hard constraints and minimizes the number of meetings that begin before 10:00.
  `OPTIMAL` means the minimum was proved. `FEASIBLE` means the solver found a
  valid timetable and optimality is unproven.
- **Independent checker** verifies room type and capacity, instructor availability,
  room, instructor and cohort overlaps, and meeting counts. Export requires a
  complete schedule that passes this check.

```mermaid
flowchart LR
    CSV[Seven CSV files] --> UI[React timetable]
    UI --> API[FastAPI]
    API --> DB[(SQLite datasets and results)]
    API --> Solver[Greedy first-fit or CP-SAT]
    Solver --> Validator[Independent conflict checker]
    Validator --> API
    API --> UI
```

| Directory | Contents |
| --- | --- |
| `backend/` | Import, scheduling algorithms, conflict checker, API, and SQLite storage |
| `frontend/` | React timetable, filters, and export |
| `code/` | Scheduling rules and constraints |
| `tester/` | Tests, browser smoke test, and benchmark |
| `data/sample/` | Synthetic CSV dataset |

Interactive [API documentation](http://localhost:8000/docs) lists
`POST /datasets`, `POST /schedules`, `GET /schedules/{id}`, and
`GET /schedules/{id}/csv`. Dataset upload accepts the seven CSV texts in a
`files` object keyed by filename. The app stores data and results in
`app_data/` by default. Set `TIMETABLE_DATA_DIR` to use a different directory.

## Tests and benchmark

Run these from the repository root. Start both servers before running the
browser smoke test. It looks for Chrome or Edge in standard locations, or uses
`CHROME_PATH` if set.

```powershell
.\.venv\Scripts\python.exe -m pytest tester -q
node tester/browser_smoke.mjs
.\.venv\Scripts\python.exe -m tester.benchmark --repeats 3
```

The [benchmark results](docs/benchmark.md) record actual runtimes and
schedule quality for 10, 30, and 60 synthetic meetings.

You can also import and compare schedulers through the command line. Choose a
fresh filename for the import.

```powershell
.\.venv\Scripts\python.exe -m backend.import_data data/sample sample-check.db
.\.venv\Scripts\python.exe -m backend.schedule sample-check.db --algorithm compare --time-limit 5
```

## CSV format and limits

Use the UTF-8 headers and column order in `data/sample/`. IDs are
case-sensitive and unique within their table. Capacities, cohort sizes, and
session counts are positive integers. Use `lecture` or `lab` for room types
and `Mon` through `Sun` for weekdays. Each section references one course,
instructor, and cohort.

Meetings use fixed 60-minute slots with whole-hour starts. A dataset may be
valid CSV yet have no feasible timetable. Under a time limit, CP-SAT can return
`UNKNOWN` if it has neither found a schedule nor proved infeasibility.
This release is designed for local use and has no multi-user authentication.
See the [scheduling rules](code/constraints.md) for the full model.

## Author and license

Haziq Hussain · MIT
