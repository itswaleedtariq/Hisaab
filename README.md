# Hisaab

Hisaab is a group expense splitter. People in a shared flat, a trip or an office lunch group record who paid for what, choose how each expense is split, and Hisaab keeps everyone's balance and suggests the fewest payments needed to settle up.

This is our semester project for SE423 (Software Construction and Development) and SE431 (Software Quality Assurance). Both courses grade this same repository.

## Team

| Member | Reg no | Modules (SE423) | SE431 lead at M1 |
| --- | --- | --- | --- |
| Waleed Tariq | 2023751 | Users and Groups, Reports | Quality requirements, RTM |
| Muhammad Abdullah | 2023341 | Expenses, Split Engine | Cost of quality, standards |
| Abdullah Rashid | 2023043 | Ledger and Settlement | SQAP outline, risk register |

Team lead and integrator rotates each milestone:

| Milestone | SE423 lead | SE431 lead |
| --- | --- | --- |
| M1 | Waleed Tariq | Abdullah Rashid |
| M2 | Muhammad Abdullah | Muhammad Abdullah |
| M3 | Abdullah Rashid | Waleed Tariq |

## What it does

- Register users and create groups with an admin
- Record expenses in PKR (stored as integer paisa, never floats)
- Split an expense equally, by exact amounts, by percentage or by shares
- Keep balances correct even when several members post at the same time
- Void a wrong expense without deleting history
- Suggest a settlement plan with at most n-1 payments for n members
- Generate monthly statements as HTML or CSV in the background

Each feature has a requirement ID (FR-01 to FR-16, QR-01 to QR-17). The full list is in `docs/qa/rtm.xlsx`.

## Tech stack

- Python 3.12 or newer (3.11 does not work: the code uses PEP 695 generics)
- FastAPI for the HTTP API
- SQLite (WAL mode) for storage
- pytest, pytest-cov and Hypothesis for testing
- ruff for linting
- GitHub Actions for CI

## Getting started

You need Python 3.12 or newer and Git. On Windows, `py -3.12 -m venv .venv` picks the right version if several are installed.

```bash
git clone https://github.com/itswaleedtariq/Hisaab.git
cd Hisaab
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements-dev.lock -e .   # exact versions CI uses, plus Hisaab itself
pytest
```

That is five commands after cloning (QR-17). The lock file has wheels for Windows, macOS and Linux on Python 3.12 and 3.13.

`pip install -e ".[dev]"` also works, but may pick newer tool versions than CI.

Before your first commit, make sure git uses the same email as your GitHub account, or your commits will not be counted as yours:

```bash
git config --global user.name "Your Full Name"
git config --global user.email "your-github-email@example.com"
```

## Running tests and lint

```bash
pytest                      # whole suite with coverage
pytest tests/unit           # fast unit tests
pytest tests/concurrency    # thread-safety tests
pytest tests/contracts      # LSP contract tests (in-memory vs SQLite, all split strategies)
pytest tests/faults         # injected failures: disk full, lock timeout, failed rollback
ruff check .                # lint
```

Performance tests (QR-07, QR-08) are skipped by default because their timings depend on the machine. Run them on their own:

```bash
pytest -m performance --no-cov -s -rxX
```

The QR-02 ledger property test runs 100 random sequences by default; the full run uses 1,000:

```bash
QR02_SEQUENCES=1000 pytest tests/integration/test_ledger_invariant_property.py
```

Static analysis (the same commands the `quality` CI job runs):

```bash
pylint hisaab
bandit -r hisaab
radon cc hisaab -s -a
```

Property-based tests run 300 examples by default. For the full QR-01 run of 10,000 examples per split type:

```bash
HYPOTHESIS_PROFILE=thorough pytest tests/contracts       # macOS / Linux
set HYPOTHESIS_PROFILE=thorough && pytest tests/contracts # Windows cmd
```

Coverage is printed in the terminal and saved to `coverage.xml`.

### Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request:

| Job | What it checks | Blocks merging |
| --- | --- | --- |
| `test` | ruff, complexity gate (no function rated C or worse), full test suite with branch coverage of at least 75% | Yes (required check) |
| `quality` | pylint, bandit, radon reports | No, reports only |
| `performance` | QR-07 and QR-08 timings | No, timings vary on shared runners |

## Running the API

```bash
uvicorn --factory hisaab.api.app:create_app --reload
```

Then open http://127.0.0.1:8000/docs. The database is created at `data/hisaab.db` (set `HISAAB_DB` to change it).

Every request that acts on a group needs an `X-User-Id` header with the caller's user id. This stands in for real login, which is out of scope for the course (risk R10). A quick walk-through:

```bash
curl -X POST localhost:8000/users -H "content-type: application/json" -d '{"name":"Ali","email":"ali@example.com"}'
curl -X POST localhost:8000/users -H "content-type: application/json" -d '{"name":"Sara","email":"sara@example.com"}'
curl -X POST localhost:8000/groups -H "content-type: application/json" -H "X-User-Id: 1" -d '{"name":"Flat 4B"}'
curl -X POST localhost:8000/groups/1/members -H "content-type: application/json" -H "X-User-Id: 1" -d '{"user_id":2}'
curl -X POST localhost:8000/groups/1/expenses -H "content-type: application/json" -H "X-User-Id: 1" \
     -d '{"payer_id":1,"amount":"1000.01","split_type":"equal","participants":[1,2]}'
curl localhost:8000/groups/1/balances -H "X-User-Id: 2"
curl localhost:8000/groups/1/settlement-plan -H "X-User-Id: 2"
curl -X POST localhost:8000/groups/1/reports -H "content-type: application/json" -H "X-User-Id: 1" \
     -d '{"period":"2026-12","format":"html"}'
curl localhost:8000/reports/1 -H "X-User-Id: 1"          # pending, running, done or failed
curl -OJ localhost:8000/reports/1/file -H "X-User-Id: 1"  # saves hisaab-group1-2026-12.html
```

## Project layout

```
hisaab/
  domain/        Money, models, Clock, UnitOfWork interface, exception classes (errors.py)
  users/         Users and Groups
  expenses/      Expenses (ExpenseService, ExpenseBuilder)
  splitting/     Split Engine (split strategies and their factory)
  ledger/        Ledger and Settlement (ledger service, locks, planner, SettlementFacade)
  reports/       Reports (background worker, CSV and HTML statements)
  events/        In-process event bus
  persistence/   SQLite adapters, InMemoryTable, in-memory unit of work and schema.sql
  api/           FastAPI routes, request schemas and error mapping
  bootstrap.py   composition root: the only place concrete classes are chosen
tests/
  unit/          fast tests with in-memory repositories
  integration/   tests against a temporary SQLite file
  concurrency/   multi-thread tests
  contracts/     tests every implementation of an interface must pass
  faults/        fault-injection tests
  performance/   QR-07 and QR-08 timings (run with -m performance)
docs/
  architecture.md  final architecture, patterns, SOLID, changes since M1
  se423/           SE423 milestone reports
  se431/           SE431 milestone reports
  design/          diagram sources
  qa/              RTM, risk register, static analysis, test execution, GQM
```

## How we work

### Branches

| Branch | Used for |
| --- | --- |
| `main` | Milestone baselines only, tagged `m1-baseline`, `m2-baseline`, `m3-final` |
| `develop` | Integration. Everything merges here first |
| `feature/<module>-<topic>` | New code, e.g. `feature/split-equal` |
| `docs/<topic>` | Reports and QA documents |
| `fix/<short-name>` | Defects from review, inspection or CI |

Full rules are in [BRANCHING.md](BRANCHING.md).

### Everyday workflow

```bash
git checkout develop
git pull
git checkout -b feature/split-equal

# write a failing test first, then:
git add tests/...
git commit -m "test(split): equal split rules for FR-05"
git push -u origin feature/split-equal

# write the code until the test passes, then:
git add hisaab/
git commit -m "feat(split): EqualSplit with remainder to payer"
git push
```

Then open a pull request into `develop` on GitHub and ask a teammate to review it.

### Rules

- No direct pushes to `main` or `develop`. Always use a pull request.
- Nobody approves or merges their own pull request.
- Merge with "Create a merge commit". Squash and rebase are turned off so our test-first commits stay visible.
- Each pull request names the requirement ID (FR-xx or QR-xx) or the defect/CAPA ID it addresses.
- Commit messages follow `type(module): what changed`. Types: `test`, `feat`, `refactor`, `fix`, `docs`, `ci`, `chore`.
- A red CI build gets fixed before more feature work goes on that branch.
- Everyone must be able to explain every line they push. Any AI help is recorded in [AI_USAGE_LOG.md](AI_USAGE_LOG.md).

## Milestones

| Milestone | Week | SE423 | SE431 |
| --- | --- | --- | --- |
| M1 | 6 | Proposal, OOD and pattern plan | Quality requirements, RTM v1, SQAP outline, risk register |
| M2 | 10 | Working architecture, patterns, concurrency, test baseline | Fagan inspection, static analysis, V&V plan, test design, SCM evidence |
| M3 | 13 | Final system, 60%+ coverage, refactoring, CI, demo | Final SQAP, test execution, GQM, final risk register, audit |
