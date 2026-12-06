"""Background report generation on a thread pool (FR-14). Owner: Waleed Tariq.

Job status moves pending -> running -> done | failed. A failed job keeps its
error message. The worker reads all expenses inside one read snapshot, so the
report reflects a single point in time even while new expenses arrive.
"""

from __future__ import annotations

import dataclasses
import logging
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from hisaab.domain.clock import Clock
from hisaab.domain.models import JobStatus, ReportJob
from hisaab.domain.uow import UnitOfWork
from hisaab.expenses.repository import ExpenseRepository
from hisaab.reports.exporters import ReportExporter
from hisaab.reports.repository import ReportJobRepository

logger = logging.getLogger(__name__)


class ReportWorker:
    """Runs report jobs on a thread pool; every job ends done or failed."""
    def __init__(
        self,
        jobs: ReportJobRepository,
        expenses: ExpenseRepository,
        exporters: dict[str, ReportExporter],
        uow: UnitOfWork,
        clock: Clock,
        output_dir: Path,
        max_workers: int = 2,
    ) -> None:
        self._jobs = jobs
        self._expenses = expenses
        self._exporters = exporters
        self._uow = uow
        self._clock = clock
        self._output_dir = output_dir
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="report")
        self._futures: dict[int, Future[None]] = {}
        self._futures_guard = threading.Lock()

    def submit(self, job: ReportJob) -> Future[None]:
        """Queue the job on the thread pool; the future is kept only until the job ends."""
        future = self._pool.submit(self._run, job)
        with self._futures_guard:
            self._futures[job.id] = future  # type: ignore[index]
        # DEF-15: drop the future when the job ends, so a server that runs for months
        # does not keep one entry per report it ever made.
        future.add_done_callback(lambda _done, job_id=job.id: self._forget(job_id))
        return future

    def in_flight(self) -> int:
        """Number of submitted jobs that have not finished yet."""
        with self._futures_guard:
            return len(self._futures)

    def wait(self, job_id: int, timeout: float | None = None) -> None:
        """Block until the given job has finished (done or failed); return at once if it
        already has. KeyError if this worker never ran the job. R-03 replaced the service's
        last_future attribute, which concurrent requests overwrote (DEF-07)."""
        with self._futures_guard:
            future = self._futures.get(job_id)
        if future is not None:
            future.result(timeout=timeout)
            self._forget(job_id)
            return
        job = self._jobs.get(job_id)
        if job is None or job.status not in (JobStatus.DONE, JobStatus.FAILED):
            raise KeyError(job_id)

    def _forget(self, job_id: int | None) -> None:
        with self._futures_guard:
            self._futures.pop(job_id, None)  # type: ignore[arg-type]

    def shutdown(self, wait: bool = True) -> None:
        self._pool.shutdown(wait=wait)

    def _run(self, job: ReportJob) -> None:
        running = dataclasses.replace(job, status=JobStatus.RUNNING)
        self._jobs.update(running)
        try:
            exporter = self._exporters[job.format]
            with self._uow.read_snapshot():
                expenses = self._expenses.list_for_group(job.group_id, job.period)
            content = exporter.render(expenses, group_id=job.group_id, period=job.period)
            self._output_dir.mkdir(parents=True, exist_ok=True)
            name = f"group{job.group_id}_{job.period}_job{job.id}.{exporter.extension}"
            path = self._output_dir / name
            path.write_text(content, encoding="utf-8")
            done = dataclasses.replace(
                running, status=JobStatus.DONE, file_path=str(path), finished_at=self._clock.now()
            )
            self._jobs.update(done)
            logger.info("report job %s done: %s", job.id, path)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            # Thread boundary: nothing above this frame would see the error, so every
            # failure must end the job as FAILED (DEF-02, waiver W-01).
            failed = dataclasses.replace(
                running, status=JobStatus.FAILED, error=str(exc), finished_at=self._clock.now()
            )
            self._jobs.update(failed)
            logger.exception("report job %s failed", job.id)
