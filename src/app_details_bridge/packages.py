from __future__ import annotations

import re
import shlex
import shutil
import subprocess
from pathlib import Path

GENERIC_RUNNERS = {
    "ash",
    "awk",
    "bash",
    "busybox",
    "bun",
    "csh",
    "dash",
    "deno",
    "env",
    "fish",
    "flatpak",
    "gawk",
    "gio",
    "java",
    "ksh",
    "mawk",
    "nu",
    "python",
    "python3",
    "sed",
    "sh",
    "steam",
    "systemd-run",
    "tcsh",
    "wine",
    "wine64",
    "xdg-open",
    "zsh",
}
GENERIC_RUNNER_PATTERNS = tuple(
    re.compile(pattern)
    for pattern in (
        r"python(?:\d+(?:\.\d+)*)?t?",
        r"pypy(?:\d+(?:\.\d+)*)?t?",
        r"perl(?:\d+(?:\.\d+)*)?",
        r"ruby(?:\d+(?:\.\d+)*)?",
        r"node(?:js)?(?:\d+(?:\.\d+)*)?",
        r"php(?:\d+(?:\.\d+)*)?",
        r"lua(?:\d+(?:\.\d+)*)?",
        r"java(?:\d+(?:\.\d+)*)?",
        r"(?:r|rscript)",
        r"(?:tclsh|wish)(?:\d+(?:\.\d+)*)?",
        r"(?:dotnet|electron|gjs|mono|pwsh)",
    )
)
DEBIAN_PACKAGE = re.compile(r"^[a-z0-9][a-z0-9+.-]*(?::[a-z0-9][a-z0-9-]*)?$")


class PackageResolver:
    def __init__(self) -> None:
        self._dpkg = shutil.which("dpkg-query")
        self._rpm = shutil.which("rpm")

    @property
    def backend(self) -> str | None:
        if self._dpkg:
            return "dpkg"
        if self._rpm:
            return "rpm"
        return None

    def owner(self, path: Path) -> str | None:
        if self._dpkg:
            return self._dpkg_owner(path)
        if self._rpm:
            return self._rpm_owner(path)
        return None

    def owner_for_entry(self, desktop_path: Path, command: str) -> str | None:
        desktop_path_text = str(desktop_path)
        if "/flatpak/exports/" in desktop_path_text or "/snapd/" in desktop_path_text:
            return None
        if desktop_path_text.startswith(("/usr/", "/opt/")):
            owner = self.owner(desktop_path)
            if owner:
                return owner

        executable = absolute_executable(command)
        if (
            executable is None
            or is_generic_runner(executable.name)
            or executable.is_relative_to(Path.home())
        ):
            return None
        return self.owner(executable)

    def _dpkg_owner(self, path: Path) -> str | None:
        result = subprocess.run(
            (self._dpkg, "-S", str(path)),
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            return None
        return parse_dpkg_owner(result.stdout, path)

    def _rpm_owner(self, path: Path) -> str | None:
        result = subprocess.run(
            (self._rpm, "-qf", "--qf", "%{NAME}\n", str(path)),
            text=True,
            capture_output=True,
            check=False,
        )
        return parse_rpm_owner(result.stdout) if result.returncode == 0 else None


def absolute_executable(command: str) -> Path | None:
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    if not tokens:
        return None

    if tokens[0] == "env":
        tokens = tokens[1:]
        while tokens and (tokens[0].startswith("-") or "=" in tokens[0]):
            tokens = tokens[1:]
    if not tokens:
        return None

    executable = Path(tokens[0])
    return executable if executable.is_absolute() else None


def is_generic_runner(name: str) -> bool:
    normalized = name.casefold()
    return normalized in GENERIC_RUNNERS or any(
        pattern.fullmatch(normalized) for pattern in GENERIC_RUNNER_PATTERNS
    )


def parse_dpkg_owner(output: str, requested_path: Path) -> str | None:
    owners: set[str] = set()
    for line in output.splitlines():
        if ": " not in line:
            continue
        package, reported_path = line.rsplit(": ", 1)
        if reported_path != str(requested_path) or not DEBIAN_PACKAGE.fullmatch(package):
            continue
        owners.add(package.rsplit(":", 1)[0] if ":" in package else package)
    return owners.pop() if len(owners) == 1 else None


def parse_rpm_owner(output: str) -> str | None:
    owners = {line.strip() for line in output.splitlines() if line.strip()}
    return owners.pop() if len(owners) == 1 else None
