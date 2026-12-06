# Test execution on the final build, Milestone 3

Run against the final source (hisaab tree `361826ea9af1`, tests tree `c81ce1b1c64a`; compare with
`git rev-parse HEAD:hisaab` and `git rev-parse HEAD:tests`) on Linux x86_64, 2 cores, Python 3.12.3,
packages from `requirements-dev.lock` (pytest 9.2.0, coverage 7.18.0, hypothesis 6.170.29).

| File | What it shows | Result |
| --- | --- | --- |
| `junit.xml` | Every automated test (`pytest --junitxml`) | 297 passed, 0 failed, 0 skipped (3 performance tests are run separately) |
| `coverage.txt` | Line and branch coverage of `hisaab/` | 99.17% (1,714 statements, 222 branches; line 99.3%, branch 98.2%) |
| `tc-execution.csv` | Each designed test case (TC-BB, TC-WB) with the tests that run it, built by `python scripts/tc_report.py junit.xml tc-execution.csv` | 75 of 75 pass |
| `qr01-thorough.txt` | QR-01, `HYPOTHESIS_PROFILE=thorough` | 4 x 10,000 cases, 0 failures |
| `qr02-1000-sequences.txt` | QR-02, `QR02_SEQUENCES=1000` | 1,000 sequences, 0 failures |
| `qr04-20-runs.txt` | QR-04 and QR-05: `tests/concurrency` and `tests/faults` 20 times | 20 of 20 runs, 14 of 14 tests each |
| `performance-5-runs.txt` | QR-07 and QR-08, `pytest -m performance` 5 times | QR-07 met (p95 5.0 to 7.6 ms); QR-08 report time met (0.21 to 0.32 s); API latency within 20% in 0 of 5 runs (DEF-13) |
| `mutation.md` | Mutation testing of Split Engine, planner and Money (risk R11); these files are unchanged in the final build | 66.4% before, 98.0% after the new tests |

Failures, defects and corrective actions are in `../defect-log.csv` and `../capa-log.csv`.
