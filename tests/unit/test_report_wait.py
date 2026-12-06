"""DEF-07 / refactoring R-03: no test-only hook on ReportService; wait by job id.

Owner: Waleed Tariq.
"""

import threading

import pytest

from hisaab.domain.models import JobStatus
from hisaab.expenses.repository import InMemoryExpenseRepository
from hisaab.reports.exporters import CsvExporter
from hisaab.reports.repository import InMemoryReportJobRepository
from hisaab.reports.service import ReportService
from hisaab.reports.worker import ReportWorker


@pytest.fixture
def svc(people, tmp_path):
    worker = ReportWorker(InMemoryReportJobRepository(), InMemoryExpenseRepository(),
                          {"csv": CsvExporter()}, people.uow, people.clock, tmp_path)
    yield ReportService(worker._jobs, worker, people.groups, people.clock), worker
    worker.shutdown()


def test_service_has_no_test_hook(svc):
    service, _worker = svc
    assert not hasattr(service, "last_future")


def test_wait_for_a_specific_job_while_others_are_requested(people, svc):
    service, worker = svc
    jobs, barrier = [], threading.Barrier(4)

    def request():
        barrier.wait()
        jobs.append(service.request(people.group_id, people.ali, "2026-11", "csv"))

    threads = [threading.Thread(target=request) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for job in jobs:
        worker.wait(job.id, timeout=5)
        assert service.status(job.id, people.ali).status is JobStatus.DONE


def test_waiting_for_an_unknown_job_is_an_error(svc):
    _service, worker = svc
    with pytest.raises(KeyError):
        worker.wait(999, timeout=1)
