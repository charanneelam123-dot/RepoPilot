from typing import Literal
import os
import secrets
import threading
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from . import agent, github, memory
import uuid
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="RepoPilot")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
reports = {}
lock = threading.Lock()
work = threading.BoundedSemaphore(2)


class Request(BaseModel):
    url: str = Field(max_length=250)
    issue: str = Field(default="", max_length=2000)
    model: Literal[
        "", "qwen2.5-coder:14b", "qwen2.5-coder:7b", "qwen2.5-coder:3b", "llama3.2"
    ] = ""


class Approval(BaseModel):
    digest: str
    approve: bool


@app.get("/")
def home():
    return FileResponse(Path(__file__).parents[1] / "docs" / "index.html")


@app.get("/walkthrough.mp4")
def video():
    return FileResponse(Path(__file__).parents[1] / "docs" / "walkthrough.mp4")


@app.post("/runs")
def investigate(data: Request, x_pilot: str = Header()):
    if x_pilot != "local":
        raise HTTPException(403)
    if not work.acquire(False):
        raise HTTPException(429, "Both workers busy")
    try:
        report = agent.investigate(data.url, data.issue, model=data.model)
        with lock:
            if len(reports) >= 30:
                reports.pop(next(iter(reports)))
            reports[report["id"]] = report
        return report
    except Exception as e:
        raise HTTPException(422, str(e)[:450])
    finally:
        work.release()


@app.post("/runs/{key}/approve")
def approve(key: str, data: Approval, x_review_key: str = Header()):
    secret = os.getenv("REPOPILOT_REVIEW_KEY")
    if not secret or not secrets.compare_digest(secret.encode(), x_review_key.encode()):
        raise HTTPException(403, "Invalid or unconfigured review key")
    with lock:
        report = reports.get(key)
        if (
            not report
            or report["status"] != "review"
            or report["digest"] != data.digest
            or not data.approve
        ):
            raise HTTPException(409, "No matching verified review")
        if not os.getenv("REPOPILOT_GITHUB_TOKEN"):
            raise HTTPException(409, "Publishing is disabled")
        report["status"] = "publishing"
    try:
        url = github.publish(report)
    except Exception as e:
        report["status"] = "publication_uncertain"
        memory.save(report)
        raise HTTPException(
            502, "Check GitHub for a partial branch before retrying. " + str(e)[:220]
        )
    report.update(status="published", pr=url)
    memory.save(report)
    return dict(pr=url)


jobs = {}


@app.post("/jobs", status_code=202)
def start(data: Request, x_pilot: str = Header()):
    if x_pilot != "local":
        raise HTTPException(403)
    if not work.acquire(False):
        raise HTTPException(429, "Workers busy")
    key = uuid.uuid4().hex
    task = dict(events=[], state="running")
    with lock:
        if len(jobs) >= 30:
            expired = next(k for k, j in jobs.items() if j["state"] != "running")
            jobs.pop(expired)
        jobs[key] = task

    def execute():
        try:
            r = agent.investigate(
                data.url,
                data.issue,
                lambda events: task.update(events=events),
                model=data.model,
            )
            with lock:
                if len(reports) >= 30:
                    reports.pop(next(iter(reports)))
                reports[r["id"]] = r
            task.update(state="done", report=r)
        except Exception as e:
            task.update(state="error", error=str(e)[:450])
        finally:
            work.release()

    threading.Thread(target=execute, daemon=True).start()
    return dict(id=key)


@app.get("/jobs/{key}")
def poll(key: str, x_pilot: str = Header()):
    if x_pilot != "local" or key not in jobs:
        raise HTTPException(404)
    return jobs[key]


@app.get("/history")
def history(x_pilot: str = Header()):
    if x_pilot != "local":
        raise HTTPException(403)
    return memory.history()


@app.get("/history/{key}")
def previous(key: str, x_pilot: str = Header()):
    if x_pilot != "local" or not (r := memory.read(key)):
        raise HTTPException(404)
    return r


app.mount(
    "/assets",
    StaticFiles(directory=Path(__file__).parents[1] / "docs" / "assets"),
    name="assets",
)
