"""Report exporters: CSV export (FR-15) and the monthly HTML statement (FR-14)."""

from __future__ import annotations

import csv
import html
import io
from abc import ABC, abstractmethod
from collections import defaultdict

from hisaab.domain.models import Expense, ExpenseStatus
from hisaab.domain.money import Money


class ReportExporter(ABC):
    """Turns one month of a group's expenses into the text of a report file."""

    extension: str

    @abstractmethod
    def render(
        self, expenses: list[Expense], group_id: int | None = None, period: str | None = None
    ) -> str: ...


class CsvExporter(ReportExporter):
    """One CSV row per expense (FR-15), safe against formula injection."""
    extension = "csv"
    HEADER = [
        "expense_id",
        "spent_on",
        "payer_id",
        "amount_pkr",
        "split_type",
        "category",
        "description",
        "status",
        "shares",
    ]

    def render(
        self, expenses: list[Expense], group_id: int | None = None, period: str | None = None
    ) -> str:
        """Return the report text for these expenses."""
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(self.HEADER)
        for e in expenses:
            shares = ";".join(f"{s.user_id}:{s.amount.to_rupees_str()}" for s in e.shares)
            writer.writerow(
                [
                    e.id,
                    e.spent_on.isoformat(),
                    e.payer_id,
                    e.amount.to_rupees_str(),
                    e.split_type.value,
                    _safe(e.category),
                    _safe(e.description),
                    e.status.value,
                    shares,
                ]
            )
        return buffer.getvalue()


class HtmlStatementExporter(ReportExporter):
    """Monthly statement: every expense, then what each member paid, owes and nets."""

    extension = "html"

    def render(
        self, expenses: list[Expense], group_id: int | None = None, period: str | None = None
    ) -> str:
        """Return the report text for these expenses."""
        active = [e for e in expenses if e.status is ExpenseStatus.ACTIVE]
        paid: dict[int, int] = defaultdict(int)
        owed: dict[int, int] = defaultdict(int)
        for e in active:
            paid[e.payer_id] += e.amount.paisa
            for share in e.shares:
                owed[share.user_id] += share.amount.paisa
        total = Money(sum(e.amount.paisa for e in active))
        title = html.escape(f"Statement for group {group_id}, {period}")
        parts = [
            "<!DOCTYPE html>",
            f"<html><head><meta charset=\"utf-8\"><title>{title}</title></head><body>",
            f"<h1>{title}</h1>",
            f"<p>Total spent: {total.to_rupees_str()} PKR</p>",
        ]
        if expenses:
            parts += self._expense_table(expenses)
        else:
            parts.append("<p>No expenses in this period.</p>")
        parts += self._summary_table(paid, owed)
        parts.append("</body></html>")
        return "\n".join(parts) + "\n"

    @staticmethod
    def _expense_table(expenses: list[Expense]) -> list[str]:
        rows = ["<h2>Expenses</h2>", "<table>",
                "<tr><th>Date</th><th>Paid by</th><th>Amount</th><th>Description</th>"
                "<th>Status</th></tr>"]
        for e in expenses:
            rows.append(
                f"<tr><td>{e.spent_on.isoformat()}</td><td>User {e.payer_id}</td>"
                f"<td>{e.amount.to_rupees_str()}</td><td>{html.escape(e.description or '')}</td>"
                f"<td>{e.status.value}</td></tr>"
            )
        rows.append("</table>")
        return rows

    @staticmethod
    def _summary_table(paid: dict[int, int], owed: dict[int, int]) -> list[str]:
        rows = ["<h2>Members</h2>", "<table>",
                "<tr><th>Member</th><th>Paid</th><th>Share</th><th>Net</th></tr>"]
        for uid in sorted(set(paid) | set(owed)):
            net = Money(paid[uid] - owed[uid])
            rows.append(
                f"<tr><td>User {uid}</td><td>{Money(paid[uid]).to_rupees_str()}</td>"
                f"<td>{Money(owed[uid]).to_rupees_str()}</td><td>{net.to_rupees_str()}</td></tr>"
            )
        rows.append("</table>")
        return rows


def _safe(text: str | None) -> str:
    """Stop spreadsheet formula injection: a cell must not start with = + - @."""
    if not text:
        return ""
    return "'" + text if text[0] in "=+-@" else text
