import argparse
import csv
import sqlite3
from contextlib import closing
from pathlib import Path


# Reference tables must be loaded before any rows that refer to them.
TABLES = {
    "courses": ("id", "name"),
    "instructors": ("id", "name"),
    "cohorts": ("id", "name", "size"),
    "rooms": ("id", "name", "capacity", "room_type"),
    "slots": ("id", "weekday", "start_time"),
    "sections": (
        "id", "course_id", "instructor_id", "cohort_id",
        "sessions_per_week", "room_type",
    ),
    "instructor_availability": ("instructor_id", "slot_id"),
}
SCHEMA = Path(__file__).with_name("schema.sql")
INTEGER_COLUMNS = {"size", "capacity", "sessions_per_week"}


class DatasetError(ValueError):
    """The source data cannot be imported into the timetable database."""


def load_table(
    connection: sqlite3.Connection,
    path: Path,
    table: str,
    columns: tuple[str, ...],
) -> int:
    placeholders = ", ".join("?" for _ in columns)
    statement = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    count = 0
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            if next(reader, []) != list(columns):
                raise DatasetError(
                    f"{path.name}:1: expected header {','.join(columns)}"
                )
            integer_indexes = [
                index for index, column in enumerate(columns) if column in INTEGER_COLUMNS
            ]
            for row in reader:
                values = [value.strip() for value in row]
                if len(values) != len(columns) or any(not value for value in values):
                    raise DatasetError(
                        f"{path.name}:{reader.line_num}: "
                        f"expected {len(columns)} non-empty fields"
                    )
                for index in integer_indexes:
                    value = values[index]
                    if not value.isascii() or not value.isdecimal():
                        raise DatasetError(
                            f"{path.name}:{reader.line_num}: "
                            f"{columns[index]} must be a positive whole number"
                        )
                try:
                    connection.execute(statement, values)
                except sqlite3.IntegrityError as error:
                    raise DatasetError(
                        f"{path.name}:{reader.line_num}: {error}"
                    ) from error
                count += 1
    except csv.Error as error:
        raise DatasetError(f"{path.name}:{reader.line_num}: {error}") from error
    except (OSError, UnicodeError) as error:
        raise DatasetError(f"{path.name}: {error}") from error
    return count


def import_dataset(csv_directory: Path, database: Path) -> dict[str, int]:
    """Load one dataset into an empty SQLite database as a single transaction."""
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript("BEGIN IMMEDIATE;\n" + SCHEMA.read_text(encoding="utf-8"))
        for table in (*TABLES, "assignments"):
            if connection.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                raise DatasetError(f"{database}: dataset tables must be empty")
        return {
            table: load_table(connection, csv_directory / f"{table}.csv", table, columns)
            for table, columns in TABLES.items()
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Import a timetable dataset into SQLite.")
    parser.add_argument("csv_directory", type=Path)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    try:
        counts = import_dataset(args.csv_directory, args.database)
    except (DatasetError, sqlite3.Error, OSError) as error:
        parser.exit(1, f"Import failed: {error}\n")
    print("Imported " + ", ".join(f"{count} {table}" for table, count in counts.items()))


if __name__ == "__main__":
    main()
