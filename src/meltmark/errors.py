"""Typed errors with stable codes.

Exit-code contract: 0 answered, 1 negative/partial answer, 2 unusable
input or environment. Every error carries the exit code the CLI must use,
so the CLI never has to guess from message text.
"""


class MeltmarkError(Exception):
    code = "error"
    exit_code = 2

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(MeltmarkError):
    code = "validation"


class NotFoundError(MeltmarkError):
    code = "not_found"
    exit_code = 1


class ConflictError(MeltmarkError):
    code = "conflict"
    exit_code = 1


class TransitionError(MeltmarkError):
    code = "invalid_transition"
    exit_code = 1


class PartialError(MeltmarkError):
    """Some rows succeeded and some failed; the answer is partial, not success."""

    code = "partial"
    exit_code = 1


class StoreError(MeltmarkError):
    code = "store"
