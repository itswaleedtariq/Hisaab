"""Settlement planner (FR-11): at most n-1 transfers for n non-zero members.

Greedy: repeatedly match the largest debtor with the largest creditor. Each
transfer brings at least one of the two to zero, so for n members with a
non-zero balance there are at most n-1 transfers.

Refactored at M2 (SA-01): plan() had cyclomatic complexity 11, above the QR-13
limit of 10. The checks and the matching step are now separate functions.
"""

from __future__ import annotations

import heapq

from hisaab.domain.errors import InvalidSettlementError
from hisaab.domain.models import Transfer
from hisaab.domain.money import Money

# (negated remaining amount, user id): heapq is a min-heap, so negating gives
# "largest first"; the user id breaks ties so the plan is deterministic.
_Heap = list[tuple[int, int]]


class SettlementPlanner:
    """Plans at most n-1 transfers that bring every balance to zero (FR-11)."""
    def plan(self, balances: dict[int, Money]) -> list[Transfer]:
        """Match the largest debtor with the largest creditor until all are settled."""
        _require_zero_sum(balances)
        creditors = _max_heap({u: b.paisa for u, b in balances.items() if b.paisa > 0})
        debtors = _max_heap({u: -b.paisa for u, b in balances.items() if b.paisa < 0})
        transfers: list[Transfer] = []
        while creditors and debtors:
            transfers.append(_settle_largest_pair(creditors, debtors))
        return transfers


def _require_zero_sum(balances: dict[int, Money]) -> None:
    total = sum(b.paisa for b in balances.values())
    if total != 0:
        raise InvalidSettlementError("balances", f"must sum to zero, got {total} paisa")


def _max_heap(amounts: dict[int, int]) -> _Heap:
    heap = [(-amount, uid) for uid, amount in amounts.items()]
    heapq.heapify(heap)
    return heap


def _settle_largest_pair(creditors: _Heap, debtors: _Heap) -> Transfer:
    neg_credit, creditor = heapq.heappop(creditors)
    neg_debt, debtor = heapq.heappop(debtors)
    credit, debt = -neg_credit, -neg_debt
    amount = min(credit, debt)
    if credit > amount:
        heapq.heappush(creditors, (-(credit - amount), creditor))
    if debt > amount:
        heapq.heappush(debtors, (-(debt - amount), debtor))
    return Transfer(debtor, creditor, Money(amount))
