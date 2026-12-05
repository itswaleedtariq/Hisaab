"""Membership: the part of GroupService other modules need (ISP, DEF-04).

Owned by Users and Groups, because that module defines what membership means.
Expenses, Ledger and Reports depend on this protocol, never on GroupService.
"""

from __future__ import annotations

from typing import Protocol

from hisaab.domain.models import Group


class Membership(Protocol):
    """Read-only membership checks offered by Users and Groups."""

    def require_member(self, group_id: int, user_id: int) -> Group: ...

    def members(self, group_id: int, actor_id: int) -> list[int]: ...

    def ensure_can_record_expenses(self, group_id: int) -> None: ...
