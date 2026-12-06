"""Repository for report jobs."""

from __future__ import annotations

from abc import ABC, abstractmethod

from hisaab.domain.models import ReportJob
from hisaab.persistence.table import InMemoryTable


class ReportJobRepository(ABC):
    """Storage for report jobs."""
    @abstractmethod
    def add(self, job: ReportJob) -> ReportJob: ...

    @abstractmethod
    def get(self, job_id: int) -> ReportJob | None: ...

    @abstractmethod
    def update(self, job: ReportJob) -> None: ...


class InMemoryReportJobRepository(ReportJobRepository):
    """Report job storage for unit tests."""
    def __init__(self) -> None:
        self._table: InMemoryTable[ReportJob] = InMemoryTable()

    def add(self, job: ReportJob) -> ReportJob:
        return self._table.insert(job)

    def get(self, job_id: int) -> ReportJob | None:
        return self._table.get(job_id)

    def update(self, job: ReportJob) -> None:
        self._table.put(job)
