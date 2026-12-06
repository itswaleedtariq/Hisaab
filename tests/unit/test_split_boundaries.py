"""Split Engine, Money and factory boundaries (FR-04 to FR-08, QR-16, R11).
Owner: Muhammad Abdullah.

Added at M3 after mutation testing showed these cases were not checked: the
participant limit at exactly 50, the payer absorbing rounding for percentage
and share splits, zero amounts, the largest-remainder order, and the field and
rule named by each validation error (QR-16).
"""

import pytest

from hisaab.domain.errors import InvalidAmountError, InvalidSplitError, ValidationError
from hisaab.domain.money import Money
from hisaab.splitting.factory import default_factory
from hisaab.splitting.strategies import (
    MAX_PARTICIPANTS,
    EqualSplit,
    ExactSplit,
    PercentageSplit,
    ShareSplit,
)


def by_user(shares):
    return {s.user_id: s.amount.paisa for s in shares}


# --- boundary values ---------------------------------------------------------
def test_exactly_the_participant_limit_is_accepted():
    people = list(range(1, MAX_PARTICIPANTS + 1))
    assert len(EqualSplit().split(Money(5000), people, 1)) == MAX_PARTICIPANTS


def test_one_over_the_participant_limit_is_rejected():
    people = list(range(1, MAX_PARTICIPANTS + 2))
    with pytest.raises(InvalidSplitError, match="at most 50 allowed"):
        EqualSplit().split(Money(5100), people, 1)


@pytest.mark.parametrize("strategy", [
    PercentageSplit({1: "50", 2: "50"}),
    ShareSplit({1: 1, 2: 1}),
], ids=["percent", "shares"])
def test_payer_absorbs_the_leftover_paisa(strategy):
    assert by_user(strategy.split(Money(1), [1, 2], payer_id=2)) == {1: 0, 2: 1}


def test_largest_remainder_not_largest_weight_gets_the_leftover():
    # 0.10 in the ratio 1:3:3 is 1.43, 4.29, 4.29 paisa: the leftover paisa goes
    # to the first part (remainder .43), not to a part with a larger weight.
    assert [m.paisa for m in Money(10).allocate([1, 3, 3])] == [2, 4, 4]


def test_zero_amounts():
    assert Money(0).to_rupees_str() == "0.00"
    assert Money(-5).to_rupees_str() == "-0.05"
    assert Money(0).allocate([1, 1]) == [Money(0), Money(0)]


def test_exact_amounts_may_include_zero():
    shares = ExactSplit({1: Money(500), 2: Money(0)}).split(Money(500), [1, 2], 1)
    assert by_user(shares) == {1: 500, 2: 0}


# --- QR-16: every validation error names its field and its rule ---------------
F = default_factory()
CASES = [
    ("not whole paisa", lambda: Money(1.5), "amount", "must be a whole number of paisa"),
    ("not a number", lambda: Money.from_rupees("abc"), "amount", "is not a number"),
    ("infinite", lambda: Money.from_rupees("Infinity"), "amount", "is not a number"),
    ("3 decimals", lambda: Money.from_rupees("1.005"), "amount", "has more than 2 decimal places"),
    ("allocate negative", lambda: Money(-1).allocate([1]), "amount",
     "cannot allocate a negative amount"),
    ("no weights", lambda: Money(1).allocate([]), "weights", "at least one weight is required"),
    ("negative weight", lambda: Money(1).allocate([1, -1]), "weights",
     "weights cannot be negative"),
    ("zero weights", lambda: Money(1).allocate([0, 0]), "weights", "weights cannot all be zero"),
    ("zero total", lambda: EqualSplit().split(Money(0), [1], 1), "amount",
     "must be greater than 0"),
    ("nobody", lambda: EqualSplit().split(Money(1), [], 1), "participants",
     "at least one participant is required"),
    ("listed twice", lambda: EqualSplit().split(Money(1), [1, 1], 1), "participants",
     "a participant is listed twice"),
    ("too many", lambda: EqualSplit().split(Money(51), list(range(51)), 0), "participants",
     "at most 50 allowed"),
    ("exact missing", lambda: ExactSplit({1: Money(1)}).split(Money(1), [1, 2], 1), "amounts",
     "must give exactly one amount per participant"),
    ("exact negative", lambda: ExactSplit({1: Money(2), 2: Money(-1)}).split(Money(1), [1, 2], 1),
     "amounts", "an amount cannot be negative"),
    ("exact sum", lambda: ExactSplit({1: Money(1), 2: Money(1)}).split(Money(3), [1, 2], 1),
     "amounts", "must add up to the total (2 != 3 paisa)"),
    ("percent text", lambda: PercentageSplit({1: "x"}), "percentages", "must be numbers"),
    ("percent nan", lambda: PercentageSplit({1: "NaN"}), "percentages", "must be numbers"),
    ("percent decimals", lambda: PercentageSplit({1: "33.333"}), "percentages",
     "at most 2 decimal places"),
    ("percent range", lambda: PercentageSplit({1: "0"}), "percentages",
     "each must be above 0 and at most 100"),
    ("percent missing", lambda: PercentageSplit({1: "100"}).split(Money(1), [1, 2], 1),
     "percentages", "must give one percentage per participant"),
    ("percent total", lambda: PercentageSplit({1: "50", 2: "40"}).split(Money(1), [1, 2], 1),
     "percentages", "must total exactly 100.00"),
    ("shares missing", lambda: ShareSplit({1: 1}).split(Money(1), [1, 2], 1), "shares",
     "must give one share count per participant"),
    ("shares zero", lambda: ShareSplit({1: 1, 2: 0}).split(Money(1), [1, 2], 1), "shares",
     "each share must be a whole number of 1 or more"),
    ("unknown type", lambda: F.create("thirds"), "split_type",
     "must be one of equal, exact, percent, shares"),
    ("params missing", lambda: F.create("exact", {}), "amounts",
     "is required for this split type"),
    ("params not a map", lambda: F.create("exact", {"amounts": ["1"]}), "amounts",
     "is required for this split type"),
    ("keys not ids", lambda: F.create("shares", {"shares": {"ali": 1}}), "shares",
     "keys must be user ids"),
]


@pytest.mark.parametrize(("call", "field", "rule"), [c[1:] for c in CASES],
                         ids=[c[0] for c in CASES])
def test_validation_error_names_field_and_rule(call, field, rule):
    with pytest.raises(ValidationError) as err:
        call()
    assert isinstance(err.value, InvalidAmountError | InvalidSplitError)
    assert (err.value.field, err.value.rule) == (field, rule)
    assert str(err.value) == f"{field}: {rule}"
