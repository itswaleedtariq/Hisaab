"""Domain events published on the in-process event bus."""

from __future__ import annotations

from dataclasses import dataclass

from hisaab.domain.models import Expense, Settlement


@dataclass(frozen=True)
class ExpenseRecorded:
    """Published after an expense is stored."""
    expense: Expense


@dataclass(frozen=True)
class ExpenseVoided:
    """Published after an expense is voided."""
    expense: Expense
    voided_by: int


@dataclass(frozen=True)
class SettlementRecorded:
    """Published after a settlement payment is stored."""
    settlement: Settlement
