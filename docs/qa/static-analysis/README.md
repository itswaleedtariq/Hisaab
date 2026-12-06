# Static-analysis outputs

| File prefix | Build | When |
| --- | --- | --- |
| `run1-*` | Inspected build on `develop`, before the fix branches | M2, before the Fagan inspection |
| `run2-*` | `m2-baseline`, after the 7 fix branches | M2, before tagging the baseline |
| `run3-*` | Final build (hisaab tree `361826ea9af1`) | M3, before tagging `m3-final` |

Commands (tool versions from `requirements-dev.lock`: ruff 0.17.6, pylint 4.1.5, bandit 1.9.4, radon 6.0.1):

```bash
ruff check .                        > run3-ruff.txt
pylint hisaab --exit-zero           > run3-pylint.txt
bandit -r hisaab -f txt --exit-zero > run3-bandit.txt
radon cc hisaab -s -a               > run3-radon-cc.txt
radon mi hisaab -s                  > run3-radon-mi.txt
pip-audit -r requirements-dev.lock  > run3-pip-audit.txt   # pip-audit 2.10.1, supplier control
```

| Measure | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| ruff errors | 0 | 0 | 0 |
| pylint score | 8.70 | 8.73 | 9.85 |
| bandit issues (any severity) | 0 | 0 | 0 |
| radon: blocks rated C or worse | 2 (`SettlementPlanner` 12, `plan` 11) | 0 | 0 |
| radon: average complexity | 1.89 | 1.88 | 1.87 |
| radon: maintainability index | not run | not run | all 48 files rated A |
| pip-audit: known vulnerabilities in pinned packages | not run | not run | 0 (45 packages) |

Run 3 pylint messages left (25, all refactoring hints triaged at M2): too-few-public-methods 11, too-many-instance-attributes 6, too-many-arguments 4, too-many-positional-arguments 4. SA-04 (missing docstrings, 182 at run 2) was closed at M3: every public class and every function of 6 lines or more has a docstring, and shorter functions are exempt (`docstring-min-length = 6` in `pyproject.toml`).

CI uploads the same reports as an artifact on every push.
