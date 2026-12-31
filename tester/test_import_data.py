import shutil
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.import_data import DatasetError, import_dataset


SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"


class ImportDatasetTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = Path(self.enterContext(TemporaryDirectory()))
        self.database = temp / "timetable.db"
        self.fixture = temp / "sample"
        shutil.copytree(SAMPLE, self.fixture)

    def test_loads_sample_into_sqlite(self) -> None:
        counts = import_dataset(self.fixture, self.database)
        self.assertEqual(
            counts,
            {
                "courses": 3, "instructors": 2, "cohorts": 2, "rooms": 2,
                "slots": 5, "sections": 3, "instructor_availability": 6,
            },
        )
        with closing(sqlite3.connect(self.database)) as connection:
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(
                connection.execute("SELECT count(*) FROM assignments").fetchone(),
                (0,),
            )
        with self.assertRaisesRegex(DatasetError, "dataset tables must be empty"):
            import_dataset(self.fixture, self.database)

    def test_rejects_invalid_records_and_rolls_back(self) -> None:
        cases = (
            ("cohorts.csv", "Year 1,28", "Year 1,0", "cohorts.csv:2:"),
            ("cohorts.csv", "Year 1,28", "Year 1,28.0", "cohorts.csv:2:"),
            ("rooms.csv", "40,lecture", "40,auditorium", "rooms.csv:2:"),
            ("slots.csv", "Mon,10:00", "Mon,09:00", "slots.csv:3:"),
            ("slots.csv", "Mon,10:00", "Mon,09:30", "slots.csv:3:"),
            ("sections.csv", "CS102,I01", "CS999,I01", "sections.csv:3:"),
            ("sections.csv", "CS102,I01", "CS102,", "sections.csv:3:"),
            ("courses.csv", "CS102,Programming Lab", "CS101,Programming Lab", "courses.csv:3:"),
            ("courses.csv", "id,name", "code,name", "courses.csv:1:"),
            ("courses.csv", "CS102,Programming Lab", 'CS102,"Programming Lab', "courses.csv:"),
            (
                "instructor_availability.csv", "I02,T05", "I02,T99",
                "instructor_availability.csv:7:",
            ),
        )
        for filename, old, new, message in cases:
            with self.subTest(filename=filename, invalid_value=new):
                path = self.fixture / filename
                valid = path.read_text(encoding="utf-8")
                path.write_text(valid.replace(old, new), encoding="utf-8")
                try:
                    with self.assertRaises(DatasetError) as failure:
                        import_dataset(self.fixture, self.database)
                    self.assertTrue(str(failure.exception).startswith(message))
                    with closing(sqlite3.connect(self.database)) as connection:
                        tables = connection.execute(
                            "SELECT name FROM sqlite_master WHERE type = 'table'"
                        ).fetchall()
                        self.assertEqual(tables, [])
                finally:
                    path.write_text(valid, encoding="utf-8")
        self.assertEqual(import_dataset(self.fixture, self.database)["sections"], 3)
