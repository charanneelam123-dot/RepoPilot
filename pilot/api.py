import os
import secrets
import threading
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from . import agent, github

app = FastAPI(title="RepoPilot")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
reports = {}
lock = threading.Lock()
work = threading.BoundedSemaphore(2)


class Request(BaseModel):
    url: str = Field(max_length=250)
    issue: str = Field(min_length=5, max_length=2000)


class Approval(BaseModel):
    digest: str
    approve: bool


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.post("/runs")
def investigate(data: Request, x_pilot: str = Header()):
    if x_pilot != "local":
        raise HTTPException(403)
    if not work.acquire(False):
        raise HTTPException(429, "Both workers busy")
    try:
        report = agent.investigate(data.url, data.issue)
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
        raise HTTPException(
            502, "Check GitHub for a partial branch before retrying. " + str(e)[:220]
        )
    report.update(status="published", pr=url)
    return dict(pr=url)
