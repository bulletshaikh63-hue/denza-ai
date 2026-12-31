"""GitHub-backed persistent status records for cloud video jobs."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
from urllib.parse import quote, urlparse

import requests


class VideoJobRecordError(RuntimeError):
    """Raised when a persistent video job record cannot be updated."""


_ALLOWED_TRANSITIONS = {
    "queued": {"queued", "running", "capturing", "failed"},
    "running": {"running", "capturing", "processing", "completed", "failed"},
    "capturing": {"capturing", "processing", "completed", "failed"},
    "processing": {"processing", "completed", "failed"},
    "completed": {"completed"},
    "failed": {"failed", "running"},
}


def update_job_record(job_id: str, status: str, repository: str, token: str,
                      branch: str = "main", details: dict | None = None) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", job_id or ""):
        raise VideoJobRecordError("Invalid job ID.")
    if status not in {"running", "capturing", "processing", "completed", "failed"}:
        raise VideoJobRecordError("Invalid job status.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository or ""):
        raise VideoJobRecordError("Invalid GitHub repository.")
    if not token:
        raise VideoJobRecordError("GITHUB_TOKEN is required.")
    path = "data/video-jobs/" + job_id + ".json"
    url = "https://api.github.com/repos/" + repository + "/contents/" + quote(path, safe="/")
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    for attempt in range(3):
        try:
            response = requests.get(url, headers=headers, params={"ref": branch}, timeout=20)
            if response.status_code != 200:
                raise VideoJobRecordError(f"Could not read queued job record (HTTP {response.status_code}).")
            payload = response.json()
            raw = base64.b64decode(payload.get("content", "").replace("\n", ""))
            record = json.loads(raw.decode("utf-8"))
            if record.get("job_id") != job_id:
                raise VideoJobRecordError("Job record ID does not match.")
            current_status = record.get("status", "queued")
            if status not in _ALLOWED_TRANSITIONS.get(current_status, set()):
                raise VideoJobRecordError(f"Invalid video job status transition: {current_status} -> {status}.")
            record["status"] = status
            record["updated_at"] = datetime.now(timezone.utc).isoformat()
            if details:
                for key, value in details.items():
                    if key not in {"job_id", "status", "source_url", "stream_url", "source_type", "resume_run_id", "created_at", "token"}:
                        record[key] = value
            body = {
                "message": f"Update Denza video job {job_id}: {status}",
                "content": base64.b64encode(json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii"),
                "sha": payload["sha"],
                "branch": branch,
            }
            saved = requests.put(url, headers=headers, json=body, timeout=20)
            if saved.status_code in {200, 201}:
                return record
            if saved.status_code in {409, 422}:
                if attempt < 2:
                    continue
                break
            raise VideoJobRecordError(f"Could not save job status (HTTP {saved.status_code}).")
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            raise VideoJobRecordError(f"GitHub job record update failed: {exc}") from exc
    raise VideoJobRecordError("Job record changed repeatedly; retry the status update.")


def validate_job_source(job_id: str, source_url: str, repository: str, token: str,
                        branch: str = "main", source_field: str = "source_url",
                        resume_run_id: str = "", topic: str = "") -> dict:
    """Ensure a worker dispatch uses the exact source stored in its queue record."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", job_id or ""):
        raise VideoJobRecordError("Invalid job ID.")
    if source_field not in {"source_url", "stream_url"}:
        raise VideoJobRecordError("Invalid source field.")
    if not source_url or not token:
        raise VideoJobRecordError("Source URL and GITHUB_TOKEN are required.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository or ""):
        raise VideoJobRecordError("Invalid GitHub repository.")
    path = "data/video-jobs/" + job_id + ".json"
    url = "https://api.github.com/repos/" + repository + "/contents/" + quote(path, safe="/")
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    try:
        response = requests.get(url, headers=headers, params={"ref": branch}, timeout=20)
        if response.status_code != 200:
            raise VideoJobRecordError(f"Could not read queued job record (HTTP {response.status_code}).")
        payload = response.json()
        raw = base64.b64decode(payload.get("content", "").replace("\n", ""))
        record = json.loads(raw.decode("utf-8"))
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise VideoJobRecordError(f"GitHub job source validation failed: {exc}") from exc
    if not isinstance(record, dict):
        raise VideoJobRecordError("Job record must be a JSON object.")
    if record.get("job_id") != job_id:
        raise VideoJobRecordError("Job record ID does not match.")
    if record.get("status") != "running":
        raise VideoJobRecordError("Job must be running before source validation.")
    source_type = record.get("source_type")
    if source_type not in {None, "long_video", "authorized_hls_live", "topic_carousel"}:
        raise VideoJobRecordError("Unknown video job source type.")
    is_live_job = source_type == "authorized_hls_live"
    if (source_field == "stream_url") != is_live_job:
        raise VideoJobRecordError("Worker type does not match the persistent job record.")
    if resume_run_id and (not is_live_job or not re.fullmatch(r"\d+", str(resume_run_id))):
        raise VideoJobRecordError("Invalid live resume run ID.")
    if str(record.get("resume_run_id") or "") != str(resume_run_id or ""):
        raise VideoJobRecordError("Dispatched resume run does not match the persistent job record.")
    if source_type == "topic_carousel":
        if not topic or record.get("topic") != topic:
            raise VideoJobRecordError("Dispatched carousel topic does not match the persistent job record.")
    elif topic:
        raise VideoJobRecordError("Topic input is only valid for carousel jobs.")
    if record.get(source_field) != source_url:
        raise VideoJobRecordError("Dispatched source does not match the persistent job record.")
    return record



def create_job_record(job_id: str, source_url: str, repository: str, token: str,
                      branch: str = "main", details: dict | None = None) -> dict:
    """Create a queued long-video record without overwriting an existing job."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", job_id or ""):
        raise VideoJobRecordError("Invalid job ID.")
    parsed = urlparse((source_url or "").strip())
    try:
        port = parsed.port
    except ValueError as exc:
        raise VideoJobRecordError("Invalid GitHub Release URL port.") from exc
    if (parsed.scheme != "https" or parsed.hostname != "github.com" or parsed.username or parsed.password
            or port not in (None, 443) or parsed.query or parsed.fragment
            or "/releases/download/" not in parsed.path
            or Path(parsed.path).suffix.lower() not in {".mp4", ".mov", ".mkv", ".webm"}):
        raise VideoJobRecordError("Only HTTPS GitHub Release video assets are accepted.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository or ""):
        raise VideoJobRecordError("Invalid GitHub repository.")
    if not token:
        raise VideoJobRecordError("GITHUB_TOKEN is required.")
    now = datetime.now(timezone.utc).isoformat()
    record = {
        "job_id": job_id,
        "source_type": "long_video",
        "source_url": source_url,
        "status": "queued",
        "created_at": now,
        "updated_at": now,
    }
    if isinstance(details, dict):
        for key, value in details.items():
            if key not in {"job_id", "source_url", "status", "token", "source_type"}:
                record[key] = value
    path = "data/video-jobs/" + job_id + ".json"
    url = "https://api.github.com/repos/" + repository + "/contents/" + quote(path, safe="/")
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    body = {
        "message": f"Queue Denza long-video job {job_id}",
        "content": base64.b64encode(json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii"),
        "branch": branch,
    }
    try:
        response = requests.put(url, headers=headers, json=body, timeout=20)
    except requests.RequestException as exc:
        raise VideoJobRecordError(f"Could not create video job record: {exc}") from exc
    if response.status_code != 201:
        if response.status_code in {200, 409, 422}:
            raise VideoJobRecordError("Job record already exists or could not be created; use a new job ID.")
        raise VideoJobRecordError(f"Could not create job record (HTTP {response.status_code}).")
    return record



def create_live_job_record(job_id: str, stream_url: str, repository: str, token: str,
                           branch: str = "main", resume_run_id: str = "",
                           details: dict | None = None) -> dict:
    """Create a queued live-capture record for a pre-approved HLS host."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", job_id or ""):
        raise VideoJobRecordError("Invalid job ID.")
    parsed = urlparse((stream_url or "").strip())
    try:
        port = parsed.port
    except ValueError as exc:
        raise VideoJobRecordError("Invalid HLS URL port.") from exc
    allowlist = {item.strip().lower() for item in os.environ.get("DENZA_LIVE_ALLOWED_HOSTS", "").split(",") if item.strip()}
    host = (parsed.hostname or "").lower()
    if (parsed.scheme != "https" or not host or host not in allowlist
            or parsed.username or parsed.password or port not in (None, 443)
            or parsed.query or parsed.fragment):
        raise VideoJobRecordError("Live source must be a clean HTTPS URL on DENZA_LIVE_ALLOWED_HOSTS.")
    if resume_run_id and not re.fullmatch(r"\d+", str(resume_run_id)):
        raise VideoJobRecordError("Invalid live resume run ID.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository or ""):
        raise VideoJobRecordError("Invalid GitHub repository.")
    if not token:
        raise VideoJobRecordError("GITHUB_TOKEN is required.")
    now = datetime.now(timezone.utc).isoformat()
    record = {
        "job_id": job_id,
        "source_type": "authorized_hls_live",
        "stream_url": stream_url,
        "resume_run_id": str(resume_run_id or ""),
        "status": "queued",
        "created_at": now,
        "updated_at": now,
    }
    if isinstance(details, dict):
        for key, value in details.items():
            if key not in {"job_id", "source_url", "stream_url", "status", "source_type", "resume_run_id", "token", "created_at"}:
                record[key] = value
    path = "data/video-jobs/" + job_id + ".json"
    url = "https://api.github.com/repos/" + repository + "/contents/" + quote(path, safe="/")
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    body = {
        "message": f"Queue Denza authorized live job {job_id}",
        "content": base64.b64encode(json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii"),
        "branch": branch,
    }
    try:
        response = requests.put(url, headers=headers, json=body, timeout=20)
    except requests.RequestException as exc:
        raise VideoJobRecordError(f"Could not create live job record: {exc}") from exc
    if response.status_code != 201:
        if response.status_code in {200, 409, 422}:
            raise VideoJobRecordError("Live job record already exists or could not be created; use a new job ID.")
        raise VideoJobRecordError(f"Could not create live job record (HTTP {response.status_code}).")
    return record
