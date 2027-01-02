import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from backend.import_data import TABLES, DatasetError, import_dataset
from backend.schedule_data import load_schedule_data
from backend.schedule_run import run_schedule


class Storage:
    def __init__(self, directory: Path):
        self.directory = directory

    def import_csvs(self, files: dict[str, str]) -> dict:
        expected = {f"{table}.csv" for table in TABLES}
        missing = sorted(expected - files.keys())
        unexpected = sorted(files.keys() - expected)
        if missing or unexpected:
            problems = []
            if missing:
                problems.append("Missing " + ", ".join(missing))
            if unexpected:
                problems.append("Unexpected " + ", ".join(unexpected))
            raise DatasetError(". ".join(problems))
        self.directory.mkdir(parents=True, exist_ok=True)
        dataset_id = uuid4()
        with TemporaryDirectory(dir=self.directory) as name:
            directory = Path(name)
            for filename, content in files.items():
                (directory / filename).write_text(content, encoding="utf-8", newline="")
            database = directory / "dataset.db"
            counts = import_dataset(directory, database)
            if not counts["sections"]:
                raise DatasetError("sections.csv must contain at least one section.")
            database.replace(self.directory / f"{dataset_id}.db")
        return {"id": str(dataset_id), "counts": counts}

    def generate(self, dataset_id: UUID, algorithm: str, time_limit: float) -> dict:
        database = self.directory / f"{dataset_id}.db"
        if not database.is_file():
            raise FileNotFoundError(dataset_id)
        with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as connection:
            data = load_schedule_data(connection)
            result = run_schedule(data, algorithm, time_limit)
            section_details = {
                section_id: dict(course_id=course_id, course=course, instructor=instructor, cohort=cohort)
                for section_id, course_id, course, instructor, cohort in connection.execute(
                    """
                    SELECT sections.id, courses.id, courses.name, instructors.name, cohorts.name
                    FROM sections
                    JOIN courses ON courses.id = sections.course_id
                    JOIN instructors ON instructors.id = sections.instructor_id
                    JOIN cohorts ON cohorts.id = sections.cohort_id
                    """
                )
            }
            rooms = dict(connection.execute("SELECT id, name FROM rooms"))
        for assignment in result["assignments"]:
            section = data.sections[assignment["section_id"]]
            slot = data.slots[assignment["slot_id"]]
            assignment.update(
                section_details[assignment["section_id"]],
                instructor_id=section.instructor_id,
                cohort_id=section.cohort_id,
                room=rooms[assignment["room_id"]],
                weekday=slot.weekday,
                start_time=slot.start_time,
            )

        schedule_id = str(uuid4())
        result.update(id=schedule_id, dataset_id=str(dataset_id))
        with closing(sqlite3.connect(self.directory / "schedules.db")) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schedules (id TEXT PRIMARY KEY, result TEXT NOT NULL)",
            )
            connection.execute("INSERT INTO schedules VALUES (?, ?)", (schedule_id, json.dumps(result)))
        return result

    def get_schedule(self, schedule_id: UUID) -> dict | None:
        database = self.directory / "schedules.db"
        if not database.is_file():
            return None
        with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as connection:
            # A concurrent first write may have created the file before the table.
            table = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'schedules'",
            ).fetchone()
            if table:
                row = connection.execute(
                    "SELECT result FROM schedules WHERE id = ?", (str(schedule_id),),
                ).fetchone()
                if row:
                    return json.loads(row[0])
        return None
