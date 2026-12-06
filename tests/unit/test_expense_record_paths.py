"""Basis-path tests for ExpenseService.record (SE431 M3 white-box design, TC-WB-18 to 24).

Owner: Muhammad Abdullah. Written before refactoring R-02 so that they guard it: every
path must stay green when record() is split into smaller methods.
"""

import pytest

from hisaab.domain.errors import ConflictError, InvalidSplitError, NotGroupMemberError
from hisaab.domain.money import Money
from hisaab.events.bus import EventBus
from hisaab.expenses.repository import InMemoryExpenseRepository
from hisaab.expenses.service import ExpenseService, NewExpense
from hisaab.ledger.service import LedgerService
from hisaab.splitting.factory import default_factory


@pytest.fixture
def svc(people):
    bus = EventBus()
    LedgerService(people.ledger, people.clock).subscribe_to(bus)
    people.expenses = ExpenseService(InMemoryExpenseRepository(), people.groups,
                                     default_factory(), bus, people.uow, people.clock)
    return people


def new(p, group=None, payer=None, participants=None, split="equal", key=None):
    return NewExpense(group or p.group_id, payer or p.ali, Money(900), split,
                      participants or [p.ali, p.sara, p.bilal], idempotency_key=key)


def test_tc_wb_18_replay_in_same_group_returns_the_stored_expense(svc):
    first = svc.expenses.record(new(svc, key="k1"), svc.ali)
    assert svc.expenses.record(new(svc, key="k1"), svc.ali).id == first.id


def test_tc_wb_19_replay_from_another_group_is_a_conflict(svc):
    other = svc.groups.create_group("Office", svc.ali)
    svc.groups.add_member(other.id, svc.ali, svc.sara)
    svc.expenses.record(new(svc, key="k2"), svc.ali)
    with pytest.raises(ConflictError):
        svc.expenses.record(new(svc, group=other.id, participants=[svc.ali], key="k2"), svc.ali)


def test_tc_wb_20_new_key_is_recorded(svc):
    assert svc.expenses.record(new(svc, key="fresh"), svc.ali).idempotency_key == "fresh"


def test_tc_wb_21_payer_outside_group(svc):
    zara = svc.users.register("Zara", "zara@example.com").id
    with pytest.raises(NotGroupMemberError, match="payer"):
        svc.expenses.record(new(svc, payer=zara), svc.ali)


def test_tc_wb_22_participant_outside_group(svc):
    zara = svc.users.register("Zara", "zara@example.com").id
    with pytest.raises(NotGroupMemberError, match="participants"):
        svc.expenses.record(new(svc, participants=[svc.ali, zara]), svc.ali)


def test_tc_wb_23_unknown_split_type(svc):
    with pytest.raises(InvalidSplitError, match="split_type"):
        svc.expenses.record(new(svc, split="by_income"), svc.ali)


def test_tc_wb_24_no_key_everything_valid_is_recorded(svc):
    expense = svc.expenses.record(new(svc), svc.ali)
    assert expense.id is not None
    assert expense.idempotency_key is None
