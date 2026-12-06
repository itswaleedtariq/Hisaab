"""Exception hierarchy shared by every Hisaab module.

Every module raises one of these. The API layer (hisaab/api/errors.py) is the
only place that turns them into HTTP responses.
"""


class HisaabError(Exception):
    """Root of all Hisaab errors."""


# --- 422: the request is well formed but breaks a business rule -------------
class ValidationError(HisaabError):
    """Input breaks a business rule. The message names the field and the rule."""

    def __init__(self, field: str, rule: str) -> None:
        self.field = field
        self.rule = rule
        super().__init__(f"{field}: {rule}")


class InvalidAmountError(ValidationError):
    """An amount is not a valid number of paisa or is out of range."""


class InvalidSplitError(ValidationError):
    """Split parameters break the rules of their split type."""


class InvalidExpenseError(ValidationError):
    """An expense field breaks a rule (date, text length, missing part)."""


class InvalidEmailError(ValidationError):
    """An email address is not valid."""


class InvalidSettlementError(ValidationError):
    """A payment or plan breaks a settlement rule."""


class GroupTooSmallError(ValidationError):
    """The group needs at least two members first (FR-02)."""


# --- 404 -------------------------------------------------------------------
class NotFoundError(HisaabError):
    """The requested object does not exist (HTTP 404)."""


class UserNotFoundError(NotFoundError):
    """No user with this id."""


class GroupNotFoundError(NotFoundError):
    """No group with this id."""


class ExpenseNotFoundError(NotFoundError):
    """No expense with this id."""


class ReportJobNotFoundError(NotFoundError):
    """No report job with this id."""


# --- 403 -------------------------------------------------------------------
class PermissionDeniedError(HisaabError):
    """The caller may not do this (HTTP 403)."""


class NotGroupMemberError(PermissionDeniedError):
    """The caller or a named person is not in the group (QR-09)."""


class NotGroupAdminError(PermissionDeniedError):
    """Only the group admin (or the creator) may do this."""


# --- 409 -------------------------------------------------------------------
class ConflictError(HisaabError):
    """The request clashes with the current state (HTTP 409)."""


class DuplicateEmailError(ConflictError):
    """The email is already registered (FR-01)."""


class AlreadyMemberError(ConflictError):
    """The user is already in the group."""


class MemberHasBalanceError(ConflictError):
    """A member with a non-zero balance cannot leave (FR-03)."""


class CannotRemoveAdminError(ConflictError):
    """The admin cannot be removed from their group."""


class ExpenseAlreadyVoidedError(ConflictError):
    """The expense was voided before."""


class ReportNotReadyError(ConflictError):
    """The report job has not finished, or it failed; there is no file to download."""


# --- 503 -------------------------------------------------------------------
class ConcurrencyError(HisaabError):
    """The request could not get its turn (HTTP 503)."""


class LockTimeoutError(ConcurrencyError):
    """The group stayed busy longer than the lock timeout."""


class NestedGroupLockError(ConcurrencyError):
    """Raised if code tries to hold two group locks at once (deadlock guard)."""


# --- 500 -------------------------------------------------------------------
class PersistenceError(HisaabError):
    """Wraps sqlite3.Error. Details are logged, never shown to the user."""
