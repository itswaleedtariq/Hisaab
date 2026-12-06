"""Ledger and settlement repositories.

LedgerReader is the read-only side. Users and Groups, Reports and the
SettlementFacade depend only on it, so they cannot write to the ledger (ISP).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict

from hisaab.domain.models import LedgerEntry, Settlement
from hisaab.domain.money import Money
from hisaab.persistence.table import InMemoryTable


class LedgerReader(ABC):
    """Read-only view of the ledger, for modules that must not write to it."""
    @abstractmethod
    def balances(self, group_id: int) -> dict[int, Money]:
        """Current balance per user who has any ledger entry in the group."""

    def balance_of(self, group_id: int, user_id: int) -> Money:
        return self.balances(group_id).get(user_id, Money.zero())


class LedgerRepository(LedgerReader):
    """The append-only ledger."""
    @abstractmethod
    def append(self, entries: list[LedgerEntry]) -> None:
        """Insert entries. Rows are never updated or deleted."""

    @abstractmethod
    def entries(self, group_id: int) -> list[LedgerEntry]: ...


class SettlementRepository(ABC):
    """Storage for settlement payments."""
    @abstractmethod
    def add(self, settlement: Settlement) -> Settlement: ...

    @abstractmethod
    def list_for_group(self, group_id: int) -> list[Settlement]: ...


class InMemoryLedgerRepository(LedgerRepository):
    """Ledger storage for unit tests."""
    def __init__(self) -> None:
        self._table: InMemoryTable[LedgerEntry] = InMemoryTable()

    def append(self, entries: list[LedgerEntry]) -> None:
        with self._table.lock:  # all entries of one event appear together
            for entry in entries:
                self._table.insert(entry)

    def entries(self, group_id: int) -> list[LedgerEntry]:
        return self._table.where(lambda e: e.group_id == group_id)

    def balances(self, group_id: int) -> dict[int, Money]:
        totals: dict[int, int] = defaultdict(int)
        for entry in self.entries(group_id):
            totals[entry.user_id] += entry.amount.paisa
        return {uid: Money(p) for uid, p in totals.items()}



class InMemorySettlementRepository(SettlementRepository):
    """Settlement storage for unit tests."""
    def __init__(self) -> None:
        self._table: InMemoryTable[Settlement] = InMemoryTable()

    def add(self, settlement: Settlement) -> Settlement:
        return self._table.insert(settlement)

    def list_for_group(self, group_id: int) -> list[Settlement]:
        return self._table.where(lambda s: s.group_id == group_id)
