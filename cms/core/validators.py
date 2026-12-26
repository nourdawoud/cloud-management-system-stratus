"""Input validation. Every user-supplied value passes through here before use."""
import re
from pathlib import Path

from ..config import Config
from .errors import ValidationError

_NAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$")
_IMAGE = re.compile(r"^[a-z0-9]+([._/-][a-z0-9]+)*(:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?$")
_CONTAINER_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$")
_SIZE = re.compile(r"^\d+(\.\d+)?[KMGT]?$")


def vm_name(v):
    if not isinstance(v, str) or not _NAME.match(v):
        raise ValidationError("VM name must be 1-63 chars: letters, digits, '.', '_', '-'")
    return v


def int_range(v, field, lo, hi):
    if isinstance(v, bool) or (isinstance(v, float) and not v.is_integer()):
        raise ValidationError(f"{field} must be an integer")
    if isinstance(v, str) and not re.fullmatch(r"[+-]?\d+", v.strip()):
        raise ValidationError(f"{field} must be an integer")
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be an integer")
    if not lo <= n <= hi:
        raise ValidationError(f"{field} must be between {lo} and {hi}")
    return n


def image_ref(v):
    if not isinstance(v, str) or not _IMAGE.fullmatch(v):
        raise ValidationError("Invalid image name/tag (example: myapp:1.0 or nginx:latest)")
    return v


def container_ref(v):
    if not isinstance(v, str) or not _CONTAINER_ID.match(v):
        raise ValidationError("Invalid container name or ID")
    return v


def search_term(v):
    if not isinstance(v, str) or not v.strip() or len(v) > 128 or re.search(r"[\x00-\x1f]", v):
        raise ValidationError("Search term must be 1-128 printable characters")
    return v.strip()


def safe_path(user_path, root=None):
    """Resolve a user path and require it to stay inside root (blocks ../ traversal)."""
    if not isinstance(user_path, str) or not user_path.strip() or "\x00" in user_path:
        raise ValidationError("A valid Dockerfile path is required")
    root = Path(root or Config.DOCKERFILE_ROOT).resolve()
    try:
        candidate = Path(user_path)
        p = (root / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
    except (OSError, ValueError) as e:
        raise ValidationError(f"Invalid path: {e}")
    if root != p and root not in p.parents:
        raise ValidationError(f"Path must be inside {root}", hint="Use a relative path such as myapp/Dockerfile")
    return p


def cpus(v_):
    try:
        n = float(v_)
    except (TypeError, ValueError):
        raise ValidationError("cpus must be a number")
    if not 0.1 <= n <= 16:
        raise ValidationError("cpus must be between 0.1 and 16")
    return str(n)


def mem_limit(v_):
    if not isinstance(v_, str) or not re.match(r"^\d{1,6}[mMgG]$", v_):
        raise ValidationError("Memory limit must look like 256m or 2g")
    return v_.lower()


def port_map(v_):
    m = re.match(r"^(\d{1,5}):(\d{1,5})$", v_ if isinstance(v_, str) else "")
    if not m or not all(1 <= int(x) <= 65535 for x in m.groups()):
        raise ValidationError("Port mapping must look like 8080:80")
    return v_
