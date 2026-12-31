"""SQLite persistence and local per-job filesystem artifact store."""

from __future__ import annotations

import dataclasses
import datetime
import enum
import json
import shutil
import sqlite3
import uuid
from pathlib import Path
from typing import Any


class JobStatus(str, enum.Enum):
    READY = "ready"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclasses.dataclass(frozen=True)
class JobRecord:
    """Persisted Mastering Job metadata."""

    id: str
    status: JobStatus
    filename: str
    sample_rate: int
    duration_sec: float
    preview_start_sec: float
    profile_id: str
    controls: dict[str, Any]
    qa_report: dict[str, Any] | None
    export_format: str | None
    error_message: str | None
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status.value,
            "filename": self.filename,
            "sample_rate": self.sample_rate,
            "duration_sec": self.duration_sec,
            "preview_start_sec": self.preview_start_sec,
            "profile_id": self.profile_id,
            "controls": self.controls,
            "qa_report": self.qa_report,
            "export_format": self.export_format,
            "error_message": self.error_message,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class JobStore:
    """Thin SQLite + local-disk storage seam rooted at ``data_dir``."""

    def __init__(self, data_dir: Path | str) -> None:
        self.data_dir = Path(data_dir)
        self.jobs_root = self.data_dir / "jobs"
        self.jobs_root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "mastering.db"
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS mastering_jobs (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    sample_rate INTEGER NOT NULL,
                    duration_sec REAL NOT NULL,
                    preview_start_sec REAL NOT NULL,
                    profile_id TEXT NOT NULL,
                    controls_json TEXT NOT NULL,
                    qa_report_json TEXT,
                    export_format TEXT,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def job_dir(self, job_id: str) -> Path:
        return self.jobs_root / job_id

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> JobRecord:
        return JobRecord(
            id=str(row["id"]),
            status=JobStatus(row["status"]),
            filename=str(row["filename"]),
            sample_rate=int(row["sample_rate"]),
            duration_sec=float(row["duration_sec"]),
            preview_start_sec=float(row["preview_start_sec"]),
            profile_id=str(row["profile_id"]),
            controls=json.loads(row["controls_json"]),
            qa_report=json.loads(row["qa_report_json"]) if row["qa_report_json"] else None,
            export_format=row["export_format"],
            error_message=row["error_message"],
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def create_job(
        self,
        *,
        filename: str,
        sample_rate: int,
        duration_sec: float,
        preview_start_sec: float,
        profile_id: str,
        controls: dict[str, Any],
        job_id: str | None = None,
    ) -> JobRecord:
        jid = job_id or uuid.uuid4().hex[:12]
        now = _utc_now()
        self.job_dir(jid).mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO mastering_jobs (
                    id, status, filename, sample_rate, duration_sec,
                    preview_start_sec, profile_id, controls_json,
                    qa_report_json, export_format, error_message,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, ?, ?)
                """,
                (
                    jid,
                    JobStatus.READY.value,
                    filename,
                    sample_rate,
                    duration_sec,
                    preview_start_sec,
                    profile_id,
                    json.dumps(controls, allow_nan=False),
                    now,
                    now,
                ),
            )
        record = self.get_job(jid)
        assert record is not None
        return record

    def get_job(self, job_id: str) -> JobRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM mastering_jobs WHERE id = ?", (job_id,)
            ).fetchone()
        return self._row_to_record(row) if row is not None else None

    def list_jobs(self) -> list[JobRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM mastering_jobs ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def update_job(
        self,
        job_id: str,
        *,
        status: JobStatus | None = None,
        preview_start_sec: float | None = None,
        profile_id: str | None = None,
        controls: dict[str, Any] | None = None,
        qa_report: dict[str, Any] | None = None,
        export_format: str | None = None,
        error_message: str | None = None,
        clear_error: bool = False,
        clear_qa_report: bool = False,
    ) -> JobRecord:
        existing = self.get_job(job_id)
        if existing is None:
            raise KeyError(f"Unknown Mastering Job: '{job_id}'")

        new_status = status if status is not None else existing.status
        new_start = preview_start_sec if preview_start_sec is not None else existing.preview_start_sec
        new_prof = profile_id if profile_id is not None else existing.profile_id
        new_ctrl = controls if controls is not None else existing.controls
        new_qa = None if clear_qa_report else (qa_report if qa_report is not None else existing.qa_report)
        new_fmt = export_format if export_format is not None else existing.export_format
        new_err = None if clear_error else (error_message if error_message is not None else existing.error_message)
        now = _utc_now()

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE mastering_jobs
                SET status = ?, preview_start_sec = ?, profile_id = ?,
                    controls_json = ?, qa_report_json = ?, export_format = ?,
                    error_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    new_status.value,
                    new_start,
                    new_prof,
                    json.dumps(new_ctrl, allow_nan=False),
                    json.dumps(new_qa, allow_nan=False) if new_qa is not None else None,
                    new_fmt,
                    new_err,
                    now,
                    job_id,
                ),
            )
        updated = self.get_job(job_id)
        assert updated is not None
        return updated

    def delete_job(self, job_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM mastering_jobs WHERE id = ?", (job_id,))
            deleted = cur.rowcount > 0
        jdir = self.job_dir(job_id)
        if jdir.exists():
            shutil.rmtree(jdir, ignore_errors=True)
        return deleted

    def save_plan(self, job_id: str, plan_dict: dict[str, Any]) -> Path:
        path = self.job_dir(job_id) / "plan.json"
        path.write_text(json.dumps(plan_dict, indent=2, allow_nan=False), encoding="utf-8")
        return path

    def load_plan(self, job_id: str) -> dict[str, Any]:
        path = self.job_dir(job_id) / "plan.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def save_qa_report(self, job_id: str, report_dict: dict[str, Any]) -> Path:
        path = self.job_dir(job_id) / "qa_report.json"
        path.write_text(json.dumps(report_dict, indent=2, allow_nan=False), encoding="utf-8")
        return path

    def save_input_bytes(self, job_id: str, suffix: str, data: bytes) -> Path:
        jdir = self.job_dir(job_id)
        jdir.mkdir(parents=True, exist_ok=True)
        path = jdir / f"input{suffix}"
        path.write_bytes(data)
        return path

    def find_input(self, job_id: str) -> Path | None:
        matches = list(self.job_dir(job_id).glob("input.*"))
        return matches[0] if matches else None

    def save_reference_bytes(self, job_id: str, suffix: str, data: bytes) -> Path:
        jdir = self.job_dir(job_id)
        jdir.mkdir(parents=True, exist_ok=True)
        for old_ref in jdir.glob("reference.*"):
            old_ref.unlink()
        path = jdir / f"reference{suffix}"
        path.write_bytes(data)
        return path

    def find_reference(self, job_id: str) -> Path | None:
        matches = list(self.job_dir(job_id).glob("reference.*"))
        return matches[0] if matches else None

    def artifact_path(self, job_id: str, filename: str) -> Path:
        return self.job_dir(job_id) / filename

    def remove_job_dir(self, job_id: str) -> None:
        jdir = self.job_dir(job_id)
        if jdir.exists():
            shutil.rmtree(jdir, ignore_errors=True)
