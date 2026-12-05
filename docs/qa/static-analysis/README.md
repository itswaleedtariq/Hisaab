# Static-analysis outputs, Milestone 2

| File prefix | Build | When |
| --- | --- | --- |
| `run1-*` | Inspected build on `develop`, before the fix branches | Before the Fagan inspection |
| `run2-*` | `m2-baseline`, after the 7 fix branches | Before tagging the baseline |

Commands (tool versions: ruff 0.17.6, pylint 4.1.4, bandit 1.9.4, radon 6.0.1):

```bash
ruff check .                       > run1-ruff.txt
pylint hisaab --exit-zero          > run1-pylint.txt
bandit -r hisaab -f txt --exit-zero > run1-bandit.txt
radon cc hisaab -s -a              > run1-radon-cc.txt
```

Triage of every finding is in the SE431 M2 report, Section 3.3. CI uploads the same reports as the `static-analysis` artifact on every push.
