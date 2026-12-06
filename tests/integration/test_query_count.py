"""DEF-13: loading a month of expenses uses a fixed number of queries (no N+1).

Owner: Abdullah Rashid. Before the fix every expense cost one extra query for its shares,
so a 10,000-expense report ran 10,001 queries and held the API back for longer.
"""

from datetime import date

from hisaab.domain.models import Expense, Share, SplitType
from hisaab.domain.money import Money
from tests.conftest import NOW


def test_list_for_group_runs_two_queries_for_any_month_size(sqlite_trip):
    t = sqlite_trip
    repo = t.c.expenses._expenses
    for i in range(50):
        repo.add(Expense(None, t.group_id, t.ali, Money(300 + i), SplitType.EXACT,
                         (Share(t.ali, Money(100)), Share(t.sara, Money(200 + i))),
                         date(2026, 11, 5), t.ali, NOW))
    statements = []
    conn = t.c.database.connection()
    conn.set_trace_callback(statements.append)
    try:
        expenses = repo.list_for_group(t.group_id, "2026-11")
        everything = repo.list_for_group(t.group_id)
    finally:
        conn.set_trace_callback(None)
    selects = [s for s in statements if s.lstrip().upper().startswith("SELECT")]
    assert len(expenses) == 50 and len(everything) == 50
    assert [s.amount.paisa for s in expenses[7].shares] == [100, 207]
    assert len(selects) <= 4, f"{len(selects)} queries for two loads of 50 expenses"
