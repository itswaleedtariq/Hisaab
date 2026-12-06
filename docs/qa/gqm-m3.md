# GQM measurement program, Milestone 3

Owner: Muhammad Abdullah. Planned at M1 (SQAP Section 5), measured on the final build.
Raw data: `docs/qa/test-execution/`, `docs/qa/static-analysis/run3-*`, `docs/qa/defect-log.csv`,
and `docs/qa/gqm-repo-metrics.md`, which `python scripts/gqm_metrics.py` writes from the git history.

## G1. Product goal

**Analyse** the money-handling code (Split Engine, Money, Ledger and Settlement)
**to evaluate** its reliability
**with respect to** exact shares and balances
**from the viewpoint of** the team and the users of a shared group
**in the context of** the final build at the end of Milestone 3.

| Question | Metric | Target | M2 | M3 | Source |
| --- | --- | --- | --- | --- | --- |
| Q1.1 Do shares and balances stay exact for every input? | M1.1 QR-01 failures / generated split cases | 0 / 40,000 | 0 / 40,000 | 0 / 40,000 | qr01-thorough.txt |
| | M1.2 QR-02 failures / random sequences | 0 / 1,000 | 0 / 100 | 0 / 1,000 | qr02-1000-sequences.txt |
| | M1.3 QR-04 runs with no lost update | 20 / 20 | 20 / 20 | 20 / 20 | qr04-20-runs.txt |
| Q1.2 Would our tests notice a wrong change to this code? | M1.4 line and branch coverage of `hisaab/` | at least 75% | 99% | 99.17% | coverage.txt |
| | M1.5 mutation score (Split Engine, planner, Money) | not set at M1 | not measured | 66.4% before, 98.0% after new tests | mutation.md |
| Q1.3 How many known defects remain, and how serious? | M1.6 open defects by severity at `m3-final` | 0 Critical or Major | 2 Major found (the DEF-02 fix reached main only in the M3 repair, NC-04); 5 Minor or Trivial open | 0 Major; 1 Minor (DEF-13) of 15 logged | defect-log.csv |

## G2. Process goal

**Analyse** our development process
**to improve** it
**with respect to** following our own TDD and review rules and finding defects early
**from the viewpoint of** the team and the course instructor
**in the context of** Milestones 2 and 3.

| Question | Metric | Target | M2 | M3 | Source |
| --- | --- | --- | --- | --- | --- |
| Q2.1 Is the failing test written before the code? | M2.2 branches with a feat/fix commit whose test came first | 100% | 10 / 10 | 21 / 22 over the whole history (the exception is the SA-02 lint fix, which changes no behaviour) | gqm-repo-metrics.md |
| Q2.2 Is every change reviewed and merged by someone other than its author? | M2.3 pull requests merged by their own author | 0% | 15 / 16 (94%) | re-measured after the final merge, see gqm-repo-metrics.md | gqm-repo-metrics.md |
| | M2.1 commits per member | each member at least 25% | MA 20, AR 15, WT 12 (M1 and M2) | M3: WT 16, AR 17 (including the report commit), MA 13 | gqm-repo-metrics.md |
| Q2.3 Which techniques find our defects? | M2.5 defects by technique (valid defects and issues) | - | Inspection 11 | Performance test 1 (DEF-13), README walkthrough 1 (DEF-14), code review 1 (DEF-15); mutation testing 158 test gaps, 0 code defects | defect-log.csv, mutation.md |
| | M2.6 cost of quality hours by category | prevention + appraisal at least 75% | not logged | not logged (NC-10) | - |

## What the numbers told us, and what we changed

1. **Coverage is not a measure of test strength (Q1.2).** At 99% coverage, a third of the mutants survived. Most were error texts that no test read (QR-16 was only checked through one API call). The rest were real gaps: no test at exactly 50 participants, no test of who gets the leftover paisa in percentage and share splits, no test that a settlement plan actually settles everyone. We added the tests (`test_split_boundaries.py`, `test_planner_properties.py`). None of them found a code defect, but each now fails if that code is broken. Decision: keep mutation testing as a check before each baseline for the money modules.
2. **Each technique found a different kind of defect (Q2.3).** Inspection found logic and design defects (DEF-01 to DEF-11). Only the performance test found DEF-13; only following the README by hand found DEF-14 (no unit test asked whether a user could get the report file); and reading our own refactoring again found DEF-15, a leak that refactoring R-03 introduced and that every test passed. Decisions: the README walkthrough (Val-5) is repeated before every baseline (CAPA-16), and the review checklist item on resources (C2) is applied to refactorings as well as new code (CAPA-20).
3. **Our process numbers at M2 showed rules on paper only (Q2.2).** 15 of 16 pull requests were merged by their authors. Branch protection with a required approval (CAPA-14) makes this impossible from M3 on; M2.3 after the final merge is the check.
4. **One planned metric was never collected (M2.6).** The M1 plan said hours would be logged on GitHub Issues with cost labels. We never did this, so the cost-of-quality comparison cannot be made. We record this as NC-10 rather than estimate hours after the fact.
