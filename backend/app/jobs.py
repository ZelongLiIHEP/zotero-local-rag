import asyncio
import json
import uuid
from collections import defaultdict

from .database import Database
from .schemas import JobStatus


class JobManager:
    def __init__(self, db: Database):
        self.db = db
        self.subscribers: dict[str, set[asyncio.Queue[JobStatus]]] = defaultdict(set)

    def create(self, collection_key: str) -> JobStatus:
        job = JobStatus(
            jobId=str(uuid.uuid4()),
            collectionKey=collection_key,
            stage="queued",
            status="queued",
            percent=0,
            done=0,
            total=0,
        )
        self._write(job)
        return job

    async def update(
        self,
        job_id: str,
        collection_key: str,
        *,
        stage: str,
        status: str = "running",
        percent: float = 0,
        done: int = 0,
        total: int = 0,
        current_title: str | None = None,
        warnings: list[str] | None = None,
        error: str | None = None,
    ) -> JobStatus:
        job = JobStatus(
            jobId=job_id,
            collectionKey=collection_key,
            stage=stage,
            status=status,
            percent=round(percent, 2),
            done=done,
            total=total,
            currentTitle=current_title,
            warnings=warnings or [],
            error=error,
        )
        self._write(job)
        await self._broadcast(job)
        return job

    def get(self, job_id: str) -> JobStatus | None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        return JobStatus(
            jobId=row["job_id"],
            collectionKey=row["collection_key"],
            stage=row["stage"],
            status=row["status"],
            percent=row["percent"],
            done=row["done"],
            total=row["total"],
            currentTitle=row["current_title"],
            warnings=json.loads(row["warnings"]),
            error=row["error"],
        )

    def subscribe(self, job_id: str) -> asyncio.Queue[JobStatus]:
        queue: asyncio.Queue[JobStatus] = asyncio.Queue()
        self.subscribers[job_id].add(queue)
        existing = self.get(job_id)
        if existing is not None:
            queue.put_nowait(existing)
        return queue

    def unsubscribe(self, job_id: str, queue: asyncio.Queue[JobStatus]) -> None:
        self.subscribers[job_id].discard(queue)

    def _write(self, job: JobStatus) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs(job_id, collection_key, stage, status, percent, done, total, current_title, warnings, error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                  stage=excluded.stage,
                  status=excluded.status,
                  percent=excluded.percent,
                  done=excluded.done,
                  total=excluded.total,
                  current_title=excluded.current_title,
                  warnings=excluded.warnings,
                  error=excluded.error,
                  updated_at=CURRENT_TIMESTAMP
                """,
                (
                    job.jobId,
                    job.collectionKey,
                    job.stage,
                    job.status,
                    job.percent,
                    job.done,
                    job.total,
                    job.currentTitle,
                    json.dumps(job.warnings, ensure_ascii=False),
                    job.error,
                ),
            )

    async def _broadcast(self, job: JobStatus) -> None:
        for queue in list(self.subscribers.get(job.jobId, set())):
            await queue.put(job)

