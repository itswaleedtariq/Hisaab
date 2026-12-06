"""SettlementPlanner properties (FR-11, R11). Owner: Abdullah Rashid.

Added at M3 after mutation testing: the example tests in test_planner.py still
passed when a creditor's remaining credit was computed as credit + amount, or
when a 1-paisa creditor was left out. These tests check the plan itself.
"""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from hisaab.domain.errors import InvalidSettlementError
from hisaab.domain.money import Money
from hisaab.ledger.planner import SettlementPlanner

P = SettlementPlanner()


def apply(balances, plan):
    final = {uid: b.paisa for uid, b in balances.items()}
    for t in plan:
        final[t.from_user_id] += t.amount.paisa
        final[t.to_user_id] -= t.amount.paisa
    return final


@st.composite
def zero_sum_balances(draw):
    """2 to 8 members whose balances add up to zero (some may be zero)."""
    amounts = draw(st.lists(st.integers(-1_000_000, 1_000_000), min_size=1, max_size=7))
    amounts.append(-sum(amounts))
    return {uid: Money(a) for uid, a in enumerate(amounts, start=1)}


@settings(max_examples=500, deadline=None)
@given(zero_sum_balances())
def test_plan_settles_everyone_with_at_most_n_minus_1_transfers(balances):
    plan = P.plan(balances)
    non_zero = [u for u, b in balances.items() if b.paisa != 0]
    assert len(plan) <= max(len(non_zero) - 1, 0)
    assert all(t.amount.paisa > 0 for t in plan)
    assert set(apply(balances, plan).values()) <= {0}
    # money only flows from debtors to creditors, never the other way
    assert all(balances[t.from_user_id].paisa < 0 < balances[t.to_user_id].paisa for t in plan)


def test_two_creditors_two_debtors_with_partial_amounts():
    balances = {1: Money(15000), 2: Money(10000), 3: Money(-12500), 4: Money(-12500)}
    plan = [(t.from_user_id, t.to_user_id, t.amount.paisa) for t in P.plan(balances)]
    assert plan == [(3, 1, 12500), (4, 2, 10000), (4, 1, 2500)]


def test_one_paisa_creditor_is_paid():
    plan = P.plan({1: Money(1), 2: Money(-1)})
    assert [(t.from_user_id, t.to_user_id, t.amount.paisa) for t in plan] == [(2, 1, 1)]


def test_member_at_zero_is_never_in_the_plan():
    plan = P.plan({1: Money(100), 2: Money(0), 3: Money(-100)})
    assert all(2 not in (t.from_user_id, t.to_user_id) for t in plan)


def test_unbalanced_input_names_field_and_rule():
    """QR-16 for the planner's one validation error."""
    with pytest.raises(InvalidSettlementError) as err:
        P.plan({1: Money(100), 2: Money(-50)})
    assert (err.value.field, err.value.rule) == ("balances", "must sum to zero, got 50 paisa")
