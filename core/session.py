# core/session.py
# Saves and loads the applied-jobs history so it persists between app restarts

import json
from pathlib import Path
from datetime import datetime

HISTORY_FILE = Path("data/applied_history.json")


def load_history() -> list:
    HISTORY_FILE.parent.mkdir(exist_ok=True)
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def save_history(jobs: list):
    HISTORY_FILE.parent.mkdir(exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(jobs, indent=2, default=str), encoding="utf-8")


def add_to_history(job: dict):
    history = load_history()
    record = {
        "title":    job.get("title", ""),
        "company":  job.get("company", ""),
        "location": job.get("location", ""),
        "job_url":  job.get("job_url", ""),
        "status":   job.get("status", "applied"),
        "applied_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    history.append(record)
    save_history(history)


def export_history_csv() -> str:
    history = load_history()
    if not history:
        return "No applications yet."
    lines = ["Title,Company,Location,Status,Applied At,URL"]
    for h in history:
        lines.append(
            f"{h.get('title','')},{h.get('company','')},{h.get('location','')},"
            f"{h.get('status','')},{h.get('applied_at','')},{h.get('job_url','')}"
        )
    return "\n".join(lines)
