# Mutation testing, M3 (risk R11)

Tool: mutmut 3.10.0 on Python 3.13 (Linux; mutmut does not run natively on Windows).
Source: hisaab tree `b621d1610aea`. The mutated files (`splitting/`, `ledger/planner.py`, `domain/money.py`) are identical in the final build `361826ea9af1`; only `reports/worker.py` changed after this run (DEF-15).
Mutated: `hisaab/splitting/` (strategies, factory), `hisaab/ledger/planner.py`, `hisaab/domain/money.py`.
Tests run against each mutant: the split, factory, planner and Money unit tests and the QR-01 contract test.

Configuration (`setup.cfg`, used only for this run, not committed to the package):

```ini
[mutmut]
source_paths=
    hisaab/splitting/
    hisaab/ledger/planner.py
    hisaab/domain/money.py
pytest_add_cli_args_test_selection=
    tests/unit/test_split_strategies.py
    tests/unit/test_split_factory.py
    tests/contracts/test_split_contract.py
    tests/unit/test_planner.py
    tests/unit/test_money.py
    tests/unit/test_planner_properties.py   # second run only
    tests/unit/test_split_boundaries.py     # second run only
also_copy=
    hisaab/
```

## Results

| Run | Tests | Mutants | Killed | Timeout / crash | Survived | Score |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | M2 tests (99% line and branch coverage) | 500 | 331 | 1 | 168 | 66.4% |
| 2 | plus `test_planner_properties.py` and `test_split_boundaries.py` | 500 | 489 | 1 | 10 | 98.0% |

Score = (killed + timeout/crash) / mutants.

## What survived run 1

| Kind | Count | Example | Test added |
| --- | --- | --- | --- |
| Error field or rule text changed (`"amount"` to `"XXamountXX"` or `None`) | 146 | `InvalidSplitError("participants", ...)` | QR-16 table test: field and rule for all 27 validation paths |
| Boundary moved | 6 | `len(participants) > 50` to `>= 50`; creditor `> 0` to `> 1`; `paisa < 0` to `< 1` in `allocate` and in formatting | exactly 50 participants; a 1-paisa creditor; `Money(0)` allocate and format as `0.00` |
| Leftover credit or debt computed wrongly | 2 | planner pushes back `credit + amount` instead of `credit - amount` | property test: applying the plan leaves every balance at 0 |
| Leftover paisa not given to the payer | 2 | percentage and share splits pass `None` instead of the payer | payer-absorbs-leftover tests for percent and shares |
| Remainder order | 1 | `%` to `/` in `Money.allocate` | 0.10 split 1:3:3 must be 0.02, 0.04, 0.04 |
| Input type check weakened | 1 | factory `or` to `and` accepts a list as `amounts` | `amounts` given as a list must be a 422 |
| Equivalent | 10 | see the next table | none possible |

All the new tests passed on the unchanged code, so these were gaps in the tests, not defects in the code.
The one timeout in run 1 (and the one crash in run 2) is `transfers.append(None)` in the planner: the loop never ends and the test process runs out of memory, so the change is detected.

## The 10 that survive run 2 (equivalent mutants)

| Mutant | Why no test can kill it |
| --- | --- |
| `zip(..., strict=True)` to `strict=False`, `strict=None` or removed (3) | both lists always have the same length |
| `EqualSplit` weight 1 to 2 | equal weights give the same split whatever the weight |
| planner keeps zero creditors or zero debtors (`>= 0`, `<= 0`, `< 1`) (3) | a zero entry is popped only after every non-zero one, when the loop has ended |
| `while creditors and debtors` to `or` | balances sum to zero, so both heaps empty together |
| `credit > amount` and `debt > amount` to `>=` (2) | pushes a zero back on the heap; same reason as above |

Excluding the 10 equivalent mutants, the score is 490 / 490 = 100%.
