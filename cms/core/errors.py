"""Typed errors mapped to consistent JSON responses."""


class CMSError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message, *, hint=None):
        super().__init__(message)
        self.message, self.hint = message, hint

    def to_dict(self):
        return {"ok": False, "error": {"code": self.code, "message": self.message, "hint": self.hint}}


class ValidationError(CMSError):
    status, code = 422, "validation_failed"


class NotFound(CMSError):
    status, code = 404, "not_found"


class Conflict(CMSError):
    status, code = 409, "conflict"


class BackendUnavailable(CMSError):
    """Docker daemon or QEMU binary missing/unreachable."""
    status, code = 503, "backend_unavailable"


class CommandFailed(CMSError):
    status, code = 500, "command_failed"
