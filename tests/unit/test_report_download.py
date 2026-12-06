"""Downloading a finished report (FR-14, FR-15). Owner: Waleed Tariq.

At M2 a report could be requested and polled, but the finished file was only on
the server's disk; nobody could get it through the API.
"""

import dataclasses
from datetime import date

import pytest

from hisaab.domain.errors import (
    ConflictError,
    NotGroupMemberError,
    ReportJobNotFoundError,
    ReportNotReadyError,
)
from hisaab.domain.models import Expense, JobStatus, ReportJob, Share, SplitType
from hisaab.domain.money import Money
from hisaab.expenses.repository import InMemoryExpenseRepository
from hisaab.reports.exporters import CsvExporter, HtmlStatementExporter
from hisaab.reports.repository import InMemoryReportJobRepository
from hisaab.reports.service import ReportService
from hisaab.reports.worker import ReportWorker
from tests.conftest import NOW


@pytest.fixture
def r(people, tmp_path):
    people.expense_repo = InMemoryExpenseRepository()
    people.jobs = InMemoryReportJobRepository()
    people.worker = ReportWorker(
        people.jobs, people.expense_repo,
        {"csv": CsvExporter(), "html": HtmlStatementExporter()},
        people.uow, people.clock, tmp_path / "reports",
    )
    people.reports = ReportService(people.jobs, people.worker, people.groups, people.clock,
                                   formats=("csv", "html"))
    yield people
    people.worker.shutdown()


def finished(r, fmt="html"):
    r.expense_repo.add(Expense(
        id=None, group_id=r.group_id, payer_id=r.ali, amount=Money(30000),
        split_type=SplitType.EQUAL,
        shares=tuple(Share(u, Money(10000)) for u in (r.ali, r.sara, r.bilal)),
        spent_on=date(2026, 11, 3), created_by=r.ali, created_at=NOW,
    ))
    job = r.reports.request(r.group_id, r.ali, "2026-11", fmt)
    r.worker.wait(job.id, timeout=5)
    return job


def pending(r):
    return r.jobs.add(ReportJob(id=None, group_id=r.group_id, period="2026-11", format="csv",
                                status=JobStatus.PENDING, requested_by=r.ali, created_at=NOW))


def test_download_returns_the_finished_file(r):
    job = finished(r)
    got = r.reports.download(job.id, r.sara)
    assert got.status is JobStatus.DONE
    with open(got.file_path, encoding="utf-8") as f:
        assert "Total spent: 300.00 PKR" in f.read()


def test_download_before_the_job_is_done_is_a_conflict(r):
    job = pending(r)
    with pytest.raises(ReportNotReadyError) as err:
        r.reports.download(job.id, r.ali)
    assert isinstance(err.value, ConflictError)  # -> HTTP 409


def test_download_of_a_failed_job_is_a_conflict(r):
    job = dataclasses.replace(pending(r), status=JobStatus.FAILED, error="disk full")
    r.jobs.update(job)
    with pytest.raises(ReportNotReadyError):
        r.reports.download(job.id, r.ali)


def test_download_is_for_group_members_only(r, people):
    job = finished(r)
    outsider = people.users.register("Zara", "zara@example.com").id
    with pytest.raises(NotGroupMemberError):
        r.reports.download(job.id, outsider)


def test_download_of_unknown_job(r):
    with pytest.raises(ReportJobNotFoundError):
        r.reports.download(999, r.ali)
