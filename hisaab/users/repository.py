"""Repository interfaces for Users and Groups (ISP: one per aggregate)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from hisaab.domain.errors import DuplicateEmailError
from hisaab.domain.models import Group, User
from hisaab.persistence.table import InMemoryTable


class UserRepository(ABC):
    """Storage for users."""
    @abstractmethod
    def add(self, name: str, email: str, created_at: datetime) -> User:
        """Store a new user. Raises DuplicateEmailError if the email is taken."""

    @abstractmethod
    def get(self, user_id: int) -> User | None: ...

    @abstractmethod
    def find_by_email(self, email: str) -> User | None: ...


class GroupRepository(ABC):
    """Storage for groups and their members."""
    @abstractmethod
    def add(self, name: str, admin_id: int, created_at: datetime) -> Group: ...

    @abstractmethod
    def get(self, group_id: int) -> Group | None: ...

    @abstractmethod
    def add_member(self, group_id: int, user_id: int, joined_at: datetime) -> None: ...

    @abstractmethod
    def remove_member(self, group_id: int, user_id: int) -> None: ...

    @abstractmethod
    def member_ids(self, group_id: int) -> list[int]:
        """Member ids in the order they joined."""

    def is_member(self, group_id: int, user_id: int) -> bool:
        return user_id in self.member_ids(group_id)


class InMemoryUserRepository(UserRepository):
    """User storage for unit tests."""
    def __init__(self) -> None:
        self._table: InMemoryTable[User] = InMemoryTable()

    def add(self, name: str, email: str, created_at: datetime) -> User:
        with self._table.lock:  # check and insert as one step
            if self.find_by_email(email) is not None:
                raise DuplicateEmailError(f"email {email} is already registered")
            return self._table.insert(User(0, name, email, created_at))

    def get(self, user_id: int) -> User | None:
        return self._table.get(user_id)

    def find_by_email(self, email: str) -> User | None:
        return self._table.first(lambda u: u.email == email)



class InMemoryGroupRepository(GroupRepository):
    """Group storage for unit tests."""
    def __init__(self) -> None:
        self._table: InMemoryTable[Group] = InMemoryTable()
        self._members: dict[int, list[int]] = {}  # guarded by the table's lock

    def add(self, name: str, admin_id: int, created_at: datetime) -> Group:
        with self._table.lock:
            group = self._table.insert(Group(0, name, admin_id, created_at))
            self._members[group.id] = []
            return group

    def get(self, group_id: int) -> Group | None:
        return self._table.get(group_id)

    def add_member(self, group_id: int, user_id: int, joined_at: datetime) -> None:
        with self._table.lock:
            members = self._members.setdefault(group_id, [])
            if user_id not in members:
                members.append(user_id)

    def remove_member(self, group_id: int, user_id: int) -> None:
        with self._table.lock:
            members = self._members.get(group_id, [])
            if user_id in members:
                members.remove(user_id)

    def member_ids(self, group_id: int) -> list[int]:
        with self._table.lock:
            return list(self._members.get(group_id, []))
