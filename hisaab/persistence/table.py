"""InMemoryTable: the storage every in-memory repository used to write for itself.

Refactoring R-01 (M3). Before it, six in-memory repositories each had their own lock,
their own id counter and their own copy-with-new-id code, and two of them read without
the lock (DEF-05). Now that logic exists once, and every read and write takes the lock.
"""

from __future__ import annotations

import dataclasses
import itertools
import threading
from collections.abc import Callable
from typing import Any


class InMemoryTable[Row]:
    """Rows of one frozen dataclass type, keyed by an auto-incremented ``id`` field."""

    def __init__(self) -> None:
        self._rows: dict[int, Row] = {}
        self._ids = itertools.count(1)
        # Re-entrant, so a repository can hold it across a check and an insert.
        self.lock = threading.RLock()

    def insert(self, row: Row) -> Row:
        """Store a copy of ``row`` with the next id and return that copy."""
        with self.lock:
            stored = dataclasses.replace(row, id=next(self._ids))  # type: ignore[type-var]
            self._rows[stored.id] = stored  # type: ignore[attr-defined]
            return stored

    def get(self, row_id: int) -> Row | None:
        with self.lock:
            return self._rows.get(row_id)

    def put(self, row: Row) -> None:
        """Replace the row that has the same id."""
        with self.lock:
            self._rows[row.id] = row  # type: ignore[attr-defined]

    def update(self, row_id: int, **changes: Any) -> None:
        with self.lock:
            self._rows[row_id] = dataclasses.replace(self._rows[row_id], **changes)  # type: ignore[type-var]

    def where(self, predicate: Callable[[Row], bool]) -> list[Row]:
        """Matching rows, oldest first."""
        with self.lock:
            return [row for _id, row in sorted(self._rows.items()) if predicate(row)]

    def first(self, predicate: Callable[[Row], bool]) -> Row | None:
        with self.lock:
            return next((row for row in self._rows.values() if predicate(row)), None)
