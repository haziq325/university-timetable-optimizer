from fastapi import FastAPI

app = FastAPI(title="University Timetable Optimizer")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
