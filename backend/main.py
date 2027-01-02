import csv
import io
import os
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from backend.import_data import DatasetError
from backend.storage import Storage


app = FastAPI(title="University Timetable Optimizer", version="1.0.0")
storage = Storage(Path(os.environ.get("TIMETABLE_DATA_DIR", "app_data")))


class DatasetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    files: dict[str, Annotated[str, StringConstraints(max_length=1_000_000)]]


class ScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: UUID
    algorithm: Literal["greedy", "cp-sat"] = "cp-sat"
    time_limit: float = Field(default=5, gt=0, le=60, allow_inf_nan=False, strict=True)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/datasets", status_code=201)
def create_dataset(request: DatasetRequest) -> dict:
    try:
        return storage.import_csvs(request.files)
    except (DatasetError, UnicodeError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/schedules", status_code=201)
def create_schedule(request: ScheduleRequest) -> dict:
    try:
        return storage.generate(request.dataset_id, request.algorithm, request.time_limit)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="Dataset not found.") from error


@app.get("/schedules/{schedule_id}")
def get_schedule(schedule_id: UUID) -> dict:
    result = storage.get_schedule(schedule_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    return result


@app.get("/schedules/{schedule_id}/csv", response_class=Response)
def export_schedule(schedule_id: UUID) -> Response:
    result = get_schedule(schedule_id)
    if not result["valid"]:
        raise HTTPException(status_code=409, detail="CSV export requires a complete, valid schedule.")
    fields = (
        "weekday", "start_time", "course_id", "course", "section_id", "session_number",
        "instructor", "cohort", "room",
    )
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(fields)
    for assignment in result["assignments"]:
        row = [str(assignment[field]) for field in fields]
        # CSV values may be opened by spreadsheet programs.
        writer.writerow(["'" + value if value.startswith(("=", "+", "-", "@")) else value for value in row])
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="timetable-{schedule_id}.csv"'},
    )
