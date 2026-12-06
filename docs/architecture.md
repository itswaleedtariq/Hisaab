# Hisaab architecture (final, M3)

This document describes the system as it is built at tag `m3-final`. It replaces the
design sections of the M1 proposal wherever the two differ; every difference is listed in
[Changes since M1](#changes-since-m1) with its reason.

![Component view](design/architecture.png)

## 1. Layers and the dependency rule

| Layer | Package | Depends on | Never depends on |
| --- | --- | --- | --- |
| API | `hisaab/api` | services, `domain` | repositories, SQLite |
| Services (one per module) | `users`, `expenses`, `splitting`, `ledger`, `reports` | `domain`, repository *interfaces*, `events` | `persistence`, FastAPI |
| Domain (shared kernel) | `hisaab/domain` | nothing in Hisaab | everything else |
| Persistence | `hisaab/persistence` | `domain`, repository interfaces | services, API |
| Composition root | `hisaab/bootstrap.py` | everything | (nothing depends on it except the API factory and tests) |

`bootstrap.py` is the only module that names concrete classes. Services receive their
repositories, `UnitOfWork`, `EventPublisher` and `Clock` through their constructors, so the
same services run on SQLite (`build_sqlite`) and on in-memory tables (`build_in_memory`).
`tests/unit/test_architecture.py` fails the build if Ledger, Reports or Users import the
Expenses service module.

## 2. Modules

| Module | Owner | Main classes | Requirements |
| --- | --- | --- | --- |
| Users and Groups | Waleed Tariq | `UserService`, `GroupService`, `Membership` protocol | FR-01 to FR-03 |
| Expenses | Muhammad Abdullah | `ExpenseService`, `ExpenseBuilder`, `NewExpense` | FR-04, FR-09, FR-16 |
| Split Engine | Muhammad Abdullah | `SplitStrategy` + 4 strategies, `SplitStrategyFactory` | FR-05 to FR-08 |
| Ledger and Settlement | Abdullah Rashid | `LedgerService`, `SettlementFacade`, `SettlementPlanner`, `LockRegistry` | FR-10 to FR-13 |
| Reports | Waleed Tariq | `ReportService`, `ReportWorker`, `CsvExporter`, `HtmlStatementExporter` | FR-14, FR-15 |
| Persistence | Abdullah Rashid | `Database`, `SqliteUnitOfWork`, 6 SQLite repositories, `InMemoryTable` | QR-04, QR-05, QR-11 |
| API | Muhammad Abdullah | `create_app`, routes, `schemas`, `errors` | QR-09, QR-10, QR-16 |

## 3. Design patterns

| Pattern | Kind | Where | Problem it solves |
| --- | --- | --- | --- |
| Builder | Creational | `expenses/builder.py` | One place that checks every invariant and returns a frozen `Expense` |
| Factory (registry) | Creational | `splitting/factory.py` | Split type string to configured strategy; a new type is one `register` call (QR-15) |
| Strategy | Behavioral | `splitting/strategies.py` | Four interchangeable split rules sharing one rounding rule (`Money.allocate`) |
| Observer | Behavioral | `events/bus.py`, `ledger/service.py` | Ledger reacts to expenses and settlements without Expenses importing Ledger |
| Facade | Structural | `ledger/facade.py` | One entry point for balances, plans, payments and settle-up |
| Template method | Behavioral | `SplitStrategy.split` | Shared input checks before each strategy's `_split` (not counted toward the required three) |

## 4. SOLID in the code

| Principle | Where it shows | How it is checked |
| --- | --- | --- |
| Single responsibility | `LedgerService` only writes ledger rows; `SettlementPlanner` only plans; `ReportWorker` only runs jobs; `ExpenseService.record` is four named steps (R-02) | Each class has its own test file with no unrelated set-up |
| Open/closed | New split types via `SplitStrategyFactory.register`; new reactions via `EventBus.subscribe`; new report formats via the exporter map | `test_factory_is_open_for_extension` |
| Liskov substitution | Every `SplitStrategy`, every repository pair (in-memory, SQLite) and both exporters are called the same way | `tests/contracts/`, `test_csv_exporter_accepts_the_same_arguments` |
| Interface segregation | One repository per aggregate; read-only `LedgerReader`; three-method `Membership` protocol | `test_architecture.py` |
| Dependency inversion | Constructor injection everywhere; only `bootstrap.py` chooses SQLite | Unit tests run every service on in-memory tables |

## 5. Concurrency and thread safety

Concurrent work: FastAPI runs synchronous endpoints on a thread pool, so requests to one
group run at the same time (FR-13); reports run on a `ThreadPoolExecutor` (FR-14).

| Technique | Where |
| --- | --- |
| One lock per group, guarded lock map, 5 s timeout -> 503 `Retry-After` | `ledger/locks.py` |
| At most one group lock per thread (`NestedGroupLockError`): no circular wait, so no deadlock | `ledger/locks.py` |
| Unit of work = group lock, then `BEGIN IMMEDIATE`; nested calls join the outer transaction | `persistence/sqlite.py` |
| WAL, `busy_timeout=5000`, one connection per thread; `close()` closes every thread's connection | `persistence/sqlite.py` |
| Append-only ledger; voiding appends reversing rows | `ledger/service.py` |
| Frozen dataclasses for every value shared between threads | `domain/models.py` |
| Re-read under the lock before changing (no check-then-act) | `ExpenseService.void` |
| Every in-memory read and write under one table lock | `persistence/table.py` (R-01) |

Evidence: `tests/concurrency/` (20 threads x 50 posts, 20 of 20 runs), `tests/faults/`
(disk full mid-save, lock timeout, failed rollback, reused idempotency key).

## 6. Errors and defensive programming

Validation happens at three boundaries: Pydantic models in `api/schemas.py`, service rules
that need stored data, and domain invariants (`Money`, `ExpenseBuilder`, the strategies).
SQLite `CHECK`, `UNIQUE` and foreign keys are the last line. Every module raises a subclass of
`HisaabError` (`domain/errors.py`); `api/errors.py` is the only place that maps them to HTTP:
422 validation (names field and rule), 404, 403, 409, 503 concurrency, 500 persistence
(generic body, details only in the log). The one broad `except` outside the API is the report
worker's thread boundary (waiver W-01).

## 7. Persistence

Schema version 1 is in `hisaab/persistence/schema.sql`: `users`, `groups`, `memberships`,
`expenses`, `expense_shares`, `ledger_entries` (append-only), `settlements`, `report_jobs`,
`schema_version`. Money is always `INTEGER` paisa. Every SQL statement is a constant string
with bound parameters (QR-11).

## 8. Changes since M1

| Change | Reason |
| --- | --- |
| `UnitOfWork` takes the group lock and the transaction together | A handler taking the lock itself would deadlock; lock and transaction must cover the same work |
| `Membership` protocol lives in `users/` | DEF-04: it was in Expenses, which coupled Ledger and Reports to Expenses |
| `SettlementFacade` also offers balances, plans and payments | All ledger routes go through one entry point |
| Caller identity is the `X-User-Id` header | Authentication is outside the course scope (risk R10) |
| `InMemoryTable` behind all in-memory repositories | R-01: removed six copies of lock and id code and two unlocked reads |
| `ExpenseService.record` split into four steps | R-02: complexity 9 -> 2 |
| `ReportWorker.wait(job_id)` | R-03 / DEF-07: replaced a test-only attribute that concurrent requests overwrote |
| App built by `create_app()` (`uvicorn --factory`) | DEF-08: importing the module created files |
| Exporters take `group_id` and `period`; HTML statement added | FR-14 completed at M3 |
| `GET /reports/{id}/file` | At M2 the finished file stayed on the server; members can now download it (409 until done) |
| Month of expenses loaded in two queries | DEF-13: one query per expense made reports slow and held up API calls |
| `build_sqlite(lock_timeout_s=...)` | Lets fault-injection tests run the lock timeout in 0.2 s |
