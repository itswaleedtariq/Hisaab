"""Repository interface for Expenses."""

from __future__ import annotations

from abc import ABC, abstractmethod

from hisaab.domain.models import Expense, ExpenseStatus
from hisaab.persistence.table import InMemoryTable


class ExpenseRepository(ABC):
    """Storage for expenses and their shares."""
    @abstractmethod
    def add(self, expense: Expense) -> Expense:
        """Store the expense and its shares; return it with its new id."""

    @abstractmethod
    def get(self, expense_id: int) -> Expense | None: ...

    @abstractmethod
    def find_by_idempotency_key(self, key: str) -> Expense | None: ...

    @abstractmethod
    def set_status(self, expense_id: int, status: ExpenseStatus) -> None: ...

    @abstractmethod
    def list_for_group(self, group_id: int, period: str | None = None) -> list[Expense]:
        """Expenses of a group, oldest first. ``period`` is 'YYYY-MM' to filter by month."""


class InMemoryExpenseRepository(ExpenseRepository):
    """Expense storage for unit tests."""
    def __init__(self) -> None:
        self._table: InMemoryTable[Expense] = InMemoryTable()

    def add(self, expense: Expense) -> Expense:
        return self._table.insert(expense)

    def get(self, expense_id: int) -> Expense | None:
        return self._table.get(expense_id)

    def find_by_idempotency_key(self, key: str) -> Expense | None:
        return self._table.first(lambda e: e.idempotency_key == key)

    def set_status(self, expense_id: int, status: ExpenseStatus) -> None:
        self._table.update(expense_id, status=status)

    def list_for_group(self, group_id: int, period: str | None = None) -> list[Expense]:
        return self._table.where(
            lambda e: e.group_id == group_id
            and (period is None or e.spent_on.strftime("%Y-%m") == period)
        )
