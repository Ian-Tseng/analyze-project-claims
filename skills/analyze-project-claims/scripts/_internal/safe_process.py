"""Start external programs safely: trusted PATH lookup, no console window, UTF-8 output."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

# Windows: a console program started from a console-less parent (pythonw, a
# hidden-window host) would otherwise open its own window. 0 elsewhere.
NO_WINDOW_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run_hidden(arguments: Any, **kwargs: Any) -> subprocess.CompletedProcess:
    """subprocess.run that never opens a console window on Windows."""

    kwargs.setdefault("creationflags", NO_WINDOW_FLAGS)
    return subprocess.run(arguments, **kwargs)


def use_utf8_stdio() -> None:
    """Print JSON with non-ASCII text without failing on a legacy code page (e.g. cp950)."""

    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="backslashreplace")
        except (OSError, ValueError):
            pass


class ExecutableResolutionError(RuntimeError):
    """Raised when an external executable cannot be resolved safely."""


def resolve_executable(command: str) -> str:
    """Return an absolute executable path while excluding the current directory."""

    if not isinstance(command, str) or not command.strip():
        raise ExecutableResolutionError("Executable name is empty.")
    requested = Path(command)
    if requested.is_absolute():
        resolved = requested.resolve()
        if not resolved.is_file():
            raise ExecutableResolutionError(f"Executable does not exist: {resolved}")
        if os.name == "nt" and resolved.suffix.lower() not in {".exe", ".com"}:
            raise ExecutableResolutionError("Windows executable must be an .exe or .com file.")
        return str(resolved)
    if "/" in command or "\\" in command or requested.parent != Path(".") or requested.drive:
        raise ExecutableResolutionError("Executable paths must be absolute or a bare command name.")

    current = Path.cwd().resolve()
    path_value = os.environ.get("PATH", os.defpath)
    suffixes = [""]
    if os.name == "nt":
        suffixes = [
            item.lower()
            for item in os.environ.get("PATHEXT", ".COM;.EXE").split(os.pathsep)
            if item.lower() in {".com", ".exe"}
        ]
        if requested.suffix.lower() in suffixes:
            suffixes = [""]

    for raw_directory in path_value.split(os.pathsep):
        if not raw_directory:
            continue
        try:
            directory = Path(raw_directory).expanduser().resolve()
        except OSError:
            continue
        if directory == current:
            continue
        for suffix in suffixes:
            candidate = (directory / f"{command}{suffix}").resolve()
            if candidate.is_relative_to(current) or not candidate.is_file():
                continue
            if os.name != "nt" and not os.access(candidate, os.X_OK):
                continue
            return str(candidate)
    raise ExecutableResolutionError(f"Executable was not found on the trusted PATH: {command}")
