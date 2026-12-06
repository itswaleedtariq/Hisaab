"""Shared set-up for the performance tests (QR-07, QR-08). Owner: Waleed Tariq."""

from datetime import date

import pytest

from hisaab.domain.models import Expense, Share, SplitType
from hisaab.domain.money import Money
from tests.conftest import NOW


def seed_expenses(container, group_id, payer, others, count, spent_on=date(2026, 11, 10)):
    """Insert ``count`` expenses (and their ledger rows) quickly, in one transaction."""
    from hisaab.events.events import ExpenseRecorded

    people = [payer, *others]
    with container.database.transaction():
        for i in range(count):
            amount = 1000 + i
            parts = Money(amount).allocate([1] * len(people))
            saved = container.expenses._expenses.add(Expense(
                id=None, group_id=group_id, payer_id=payer, amount=Money(amount),
                split_type=SplitType.EQUAL,
                shares=tuple(Share(u, p) for u, p in zip(people, parts, strict=True)),
                spent_on=spent_on, created_by=payer, created_at=NOW,
            ))
            container.bus.publish(ExpenseRecorded(saved))


def p95(samples):
    ordered = sorted(samples)
    return ordered[max(0, int(round(0.95 * len(ordered))) - 1)]


@pytest.fixture
def perf_trip(sqlite_trip):
    return sqlite_trip
