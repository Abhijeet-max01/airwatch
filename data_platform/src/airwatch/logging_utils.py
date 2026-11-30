"""Structured logging and database-backed pipeline run observability."""

import json
import logging
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from typing import Any, Iterator

from airwatch.config import REPO_ROOT, get_settings
from airwatch.db import get_conn


def setup_logging(name: str = "airwatch", level: int = logging.INFO) -> logging.Logger:
    """Configure console + rotating file logging cleanly without duplicate handlers."""
    log_dir = REPO_ROOT / "logs"
    log_dir.mkdir(exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(level)

    root = logging.getLogger()
    if not root.handlers:
        root.setLevel(level)
        fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
        stream_h = logging.StreamHandler()
        stream_h.setFormatter(fmt)
        file_h = RotatingFileHandler(
            log_dir / "airwatch.log",
            maxBytes=2_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        file_h.setFormatter(fmt)
        root.addHandler(stream_h)
        root.addHandler(file_h)
        # Prevent httpx from logging raw URLs containing query-string API keys
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)

    return logger


class PipelineRunTracker:
    """Records start, metrics, status, and errors of any pipeline job in `ops.pipeline_runs`."""

    def __init__(self, job_name: str, source_name: str = "system"):
        self.run_id = str(uuid.uuid4())
        self.job_name = job_name
        self.source_name = source_name
        self.started_at = datetime.now(timezone.utc)
        self.metrics: dict[str, Any] = {
            "rows_ingested": 0,
            "rows_rejected": 0,
            "records_updated": 0,
        }
        self._db_enabled = get_settings().has_database_url

    def add_metric(self, key: str, value: Any) -> None:
        self.metrics[key] = value

    def increment(self, key: str, delta: int = 1) -> None:
        self.metrics[key] = int(self.metrics.get(key, 0)) + delta

    def _insert_start(self) -> None:
        if not self._db_enabled:
            return
        try:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO ops.pipeline_runs
                            (run_id, job_name, source_name, started_at, status, metadata)
                        VALUES (%s, %s, %s, %s, 'running', %s::jsonb)
                        """,
                        (
                            self.run_id,
                            self.job_name,
                            self.source_name,
                            self.started_at,
                            json.dumps(self.metrics),
                        ),
                    )
                conn.commit()
        except Exception:
            # Never crash a job if observability table is not yet initialized (e.g. init-db)
            self._db_enabled = False

    def _finish(self, status: str, error_message: str | None = None) -> None:
        if not self._db_enabled:
            return
        finished_at = datetime.now(timezone.utc)
        duration_sec = round((finished_at - self.started_at).total_seconds(), 2)
        try:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE ops.pipeline_runs
                        SET finished_at = %s,
                            duration_seconds = %s,
                            status = %s,
                            rows_ingested = %s,
                            rows_rejected = %s,
                            error_message = %s,
                            metadata = %s::jsonb
                        WHERE run_id = %s
                        """,
                        (
                            finished_at,
                            duration_sec,
                            status,
                            int(self.metrics.get("rows_ingested", 0)),
                            int(self.metrics.get("rows_rejected", 0)),
                            error_message,
                            json.dumps(self.metrics, default=str),
                            self.run_id,
                        ),
                    )
                conn.commit()
        except Exception:
            pass


@contextmanager
def track_pipeline_run(job_name: str, source_name: str = "system") -> Iterator[PipelineRunTracker]:
    """Context manager logging pipeline execution lifecycle to `ops.pipeline_runs`."""
    logger = setup_logging(f"airwatch.{job_name}")
    tracker = PipelineRunTracker(job_name=job_name, source_name=source_name)
    tracker._insert_start()
    logger.info("Starting job=%s source=%s run_id=%s", job_name, source_name, tracker.run_id)
    try:
        yield tracker
    except Exception as exc:
        tracker._finish(status="failed", error_message=str(exc)[:1000])
        logger.exception("Failed job=%s run_id=%s: %s", job_name, tracker.run_id, exc)
        raise
    else:
        tracker._finish(status="succeeded")
        logger.info(
            "Completed job=%s run_id=%s metrics=%s",
            job_name,
            tracker.run_id,
            json.dumps(tracker.metrics, default=str),
        )
