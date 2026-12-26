"""The only subprocess gateway: argument arrays, bounded waits, never shell=True."""
import shutil
import subprocess
from dataclasses import dataclass

from .errors import BackendUnavailable, CommandFailed


@dataclass
class Result:
    returncode: int
    stdout: str
    stderr: str


def which(binary):
    return shutil.which(binary) if binary else None


def _validate(args):
    if not isinstance(args, (list, tuple)) or not args or not all(isinstance(a, str) for a in args):
        raise TypeError("args must be a non-empty list of strings")
    if not args[0]:
        raise TypeError("command name cannot be empty")


def run(args, *, timeout=30, check=True):
    _validate(args)
    if not which(args[0]):
        raise BackendUnavailable(f"'{args[0]}' is not installed or not on PATH",
                                 hint="Install the required runtime and ensure it is available on PATH.")
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise CommandFailed(f"Command timed out after {timeout}s: {args[0]}")
    except OSError as e:
        raise BackendUnavailable(f"Could not execute '{args[0]}': {e}")
    if check and p.returncode != 0:
        raise CommandFailed(p.stderr.strip() or f"{args[0]} exited with {p.returncode}")
    return Result(p.returncode, p.stdout, p.stderr)


def spawn(args, *, log_path):
    """Start a long-running process (e.g. a VM) detached; stderr goes to log_path."""
    _validate(args)
    if not which(args[0]):
        raise BackendUnavailable(f"'{args[0]}' is not installed or not on PATH")
    try:
        with open(log_path, "ab") as log:
            return subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=log, start_new_session=True, close_fds=True)
    except OSError as e:
        raise BackendUnavailable(f"Could not start '{args[0]}': {e}")
