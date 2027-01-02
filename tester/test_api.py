import asyncio
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pytest
from ortools.sat.python import cp_model

from backend import main
from backend.storage import Storage


def request(method, path, payload=None):
    body = b"" if payload is None else json.dumps(payload).encode()
    sent = []

    async def receive():
        return {"type": "http.request", "body": body}

    async def send(message):
        sent.append(message)

    asyncio.run(main.app(
        {
            "type": "http", "method": method, "path": path, "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
        },
        receive,
        send,
    ))
    head, *parts = sent
    headers = dict(head["headers"])
    content = b"".join(part["body"] for part in parts)
    if headers[b"content-type"] == b"application/json":
        content = json.loads(content)
    return head["status"], headers, content


@pytest.fixture
def files(monkeypatch):
    with TemporaryDirectory() as directory:
        monkeypatch.setattr(main, "storage", Storage(Path(directory)))
        sample = Path(__file__).resolve().parents[1] / "data" / "sample"
        yield {path.name: path.read_text(encoding="utf-8") for path in sample.glob("*.csv")}


def upload(files):
    status, _, data = request("POST", "/datasets", {"files": files})
    assert status == 201, data
    return data["id"]


def test_upload_generate_retrieve_and_export(files, monkeypatch):
    dataset_id = upload(files)
    status, _, schedule = request("POST", "/schedules", {"dataset_id": dataset_id})

    assert status == 201 and schedule["status"] == "OPTIMAL"
    assert schedule["valid"]
    assert schedule["metrics"]["assigned"] == 5
    assert schedule["metrics"]["hard_conflicts"] == 0

    monkeypatch.setattr(main, "storage", Storage(main.storage.directory))
    path = f"/schedules/{schedule['id']}"
    assert request("GET", path)[2] == schedule
    status, headers, body = request("GET", path + "/csv")
    assert status == 200
    assert headers[b"content-type"].startswith(b"text/csv")
    assert b"attachment" in headers[b"content-disposition"]
    rows = list(csv.DictReader(io.StringIO(body.decode())))
    assert len(rows) == 5
    assert {row["section_id"] for row in rows} == {"S01", "S02", "S03"}


def test_rejects_invalid_upload_and_schedule_request(files):
    files["sections.csv"] = files["sections.csv"].replace("CS101", "DOES-NOT-EXIST")
    status, _, body = request("POST", "/datasets", {"files": files})
    assert status == 422
    assert "sections.csv:2" in body["detail"]
    assert list(main.storage.directory.iterdir()) == []
    assert request("POST", "/datasets", {"files": {}})[0] == 422
    assert request("POST", "/schedules", {"dataset_id": str(uuid4()), "time_limit": -1})[0] == 422
    assert request("POST", "/schedules", {"dataset_id": str(uuid4())})[0] == 404
    assert request("GET", f"/schedules/{uuid4()}")[0] == 404


def test_impossible_dataset_is_saved_without_export(files):
    files["rooms.csv"] = files["rooms.csv"].replace(",40,lecture", ",19,lecture")
    dataset_id = upload(files)
    status, _, result = request("POST", "/schedules", {"dataset_id": dataset_id})
    assert status == 201 and result["status"] == "INFEASIBLE"
    assert not result["valid"] and result["assignments"] == []
    assert "eligible rooms" in result["detail"]
    assert request("GET", f"/schedules/{result['id']}")[2] == result
    assert request("GET", f"/schedules/{result['id']}/csv")[0] == 409


def test_deadline_without_solution_is_explicit(files, monkeypatch):
    dataset_id = upload(files)

    def stop_search(solver, model):
        assert solver.parameters.max_time_in_seconds == 0.01
        return cp_model.UNKNOWN

    monkeypatch.setattr(cp_model.CpSolver, "solve", stop_search)
    status, _, result = request("POST", "/schedules", {"dataset_id": dataset_id, "time_limit": 0.01})
    assert status == 201 and result["status"] == "UNKNOWN"
    assert not result["valid"] and result["metrics"]["early_penalty"] is None
