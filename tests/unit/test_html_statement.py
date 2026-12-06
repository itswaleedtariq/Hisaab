"""Monthly HTML statement (FR-14 completion at M3). Owner: Waleed Tariq."""

from datetime import date
from pathlib import Path

import pytest

from hisaab.domain.models import Expense, ExpenseStatus, JobStatus, Share, SplitType
from hisaab.domain.money import Money
from hisaab.expenses.repository import InMemoryExpenseRepository
from hisaab.reports.exporters import CsvExporter, HtmlStatementExporter
from hisaab.reports.repository import InMemoryReportJobRepository
from hisaab.reports.service import ReportService
from hisaab.reports.worker import ReportWorker
from tests.conftest import NOW


def expense(eid, payer, shares, description=None, status=ExpenseStatus.ACTIVE):
    return Expense(
        id=eid, group_id=1, payer_id=payer, amount=Money(sum(p for _, p in shares)),
        split_type=SplitType.EXACT, shares=tuple(Share(u, Money(p)) for u, p in shares),
        spent_on=date(2026, 11, 3), created_by=payer, created_at=NOW,
        description=description, status=status,
    )


def test_statement_lists_expenses_and_member_summary():
    html = HtmlStatementExporter().render(
        [expense(1, 1, [(1, 10000), (2, 10000)], "Groceries"),
         expense(2, 2, [(1, 2500), (2, 2500)], "Tea")],
        group_id=1, period="2026-11",
    )
    assert "Statement for group 1, 2026-11" in html
    assert "Groceries" in html and "Tea" in html
    # user 1 paid 200.00, owes 125.00 -> +75.00; user 2 paid 50.00, owes 125.00 -> -75.00
    assert '<tr><td>User 1</td><td>200.00</td><td>125.00</td><td>75.00</td></tr>' in html
    assert '<tr><td>User 2</td><td>50.00</td><td>125.00</td><td>-75.00</td></tr>' in html
    assert "Total spent: 250.00 PKR" in html


def test_voided_expense_is_listed_but_not_counted():
    html = HtmlStatementExporter().render(
        [expense(1, 1, [(1, 5000), (2, 5000)]),
         expense(2, 2, [(1, 9000), (2, 9000)], status=ExpenseStatus.VOIDED)],
        group_id=1, period="2026-11",
    )
    assert "voided" in html
    assert "Total spent: 100.00 PKR" in html
    assert '<tr><td>User 2</td><td>0.00</td><td>50.00</td><td>-50.00</td></tr>' in html


def test_user_text_is_escaped():
    html = HtmlStatementExporter().render(
        [expense(1, 1, [(1, 100)], "<script>alert(1)</script>")], group_id=1, period="2026-11"
    )
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_empty_month_says_so():
    html = HtmlStatementExporter().render([], group_id=1, period="2026-01")
    assert "No expenses in this period." in html
    assert "Total spent: 0.00 PKR" in html


def test_csv_exporter_accepts_the_same_arguments():
    """LSP: every exporter is called the same way by the worker."""
    text = CsvExporter().render([expense(1, 1, [(1, 100)])], group_id=1, period="2026-11")
    assert text.splitlines()[0].startswith("expense_id")


@pytest.fixture
def reports(people, tmp_path):
    repo = InMemoryExpenseRepository()
    repo.add(expense(None, people.ali, [(people.ali, 3000), (people.sara, 3000)], "Dinner"))
    worker = ReportWorker(InMemoryReportJobRepository(), repo,
                          {"csv": CsvExporter(), "html": HtmlStatementExporter()},
                          people.uow, people.clock, tmp_path)
    jobs = worker._jobs
    service = ReportService(jobs, worker, people.groups, people.clock, formats=("csv", "html"))
    yield service, worker
    worker.shutdown()


def test_html_report_job_writes_a_statement_file(people, reports):
    service, worker = reports
    job = service.request(people.group_id, people.ali, "2026-11", "html")
    worker.shutdown(wait=True)
    done = service.status(job.id, people.ali)
    assert done.status is JobStatus.DONE
    assert done.file_path.endswith(".html")
    assert "Dinner" in Path(done.file_path).read_text(encoding="utf-8")
