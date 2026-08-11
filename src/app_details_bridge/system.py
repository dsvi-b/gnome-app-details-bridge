from __future__ import annotations

import os
import shutil
import socket
import stat
import subprocess
import tempfile
import uuid
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path

from .appstream import CATALOG_PATH

PKEXEC = Path("/usr/bin/pkexec")
INSTALL = Path("/usr/bin/install")
RM = Path("/usr/bin/rm")
MV = Path("/usr/bin/mv")
APPSTREAMCLI = Path("/usr/bin/appstreamcli")
GNOME_SOFTWARE = Path("/usr/bin/gnome-software")
SYSTEMCTL = Path("/usr/bin/systemctl")
LOCK_ADDRESS = "\0app-details-bridge.catalog.v1"


class CommandFailed(RuntimeError):
    pass


def trusted_executable(path: Path) -> str:
    try:
        metadata = path.stat()
    except OSError as error:
        raise CommandFailed(f"required executable is unavailable: {path}") from error
    unsafe_mode = stat.S_IWGRP | stat.S_IWOTH
    if metadata.st_uid != 0 or metadata.st_mode & unsafe_mode or not os.access(path, os.X_OK):
        raise CommandFailed(f"refusing untrusted executable: {path}")
    return str(path)


def run(command: tuple[str, ...], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(command, text=True, capture_output=True, check=False)
    except OSError as error:
        raise CommandFailed(f"could not execute {command[0]}: {error}") from error
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown error"
        raise CommandFailed(f"{' '.join(command)}: {detail}")
    return result


def privileged(command: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return run((trusted_executable(PKEXEC), trusted_executable(command), *arguments))


def backup_catalog(state_dir: Path) -> Path | None:
    if not CATALOG_PATH.is_file():
        return None
    backup_dir = state_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    descriptor, destination_text = tempfile.mkstemp(
        dir=backup_dir,
        prefix=f"app-details-bridge-{timestamp}-",
        suffix=".xml",
    )
    os.close(descriptor)
    destination = Path(destination_text)
    try:
        shutil.copy2(CATALOG_PATH, destination)
    except OSError:
        destination.unlink(missing_ok=True)
        raise
    return destination


def preflight() -> None:
    for executable in (PKEXEC, INSTALL, RM, MV, APPSTREAMCLI):
        trusted_executable(executable)


@contextmanager
def transaction_lock():
    lock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        lock.bind(LOCK_ADDRESS)
    except OSError as error:
        lock.close()
        raise CommandFailed("another catalog transaction is already running") from error
    try:
        yield
    finally:
        lock.close()


def atomic_replace_catalog(source: Path) -> None:
    temporary = CATALOG_PATH.with_name(f".{CATALOG_PATH.name}.{uuid.uuid4().hex}.tmp")
    try:
        privileged(INSTALL, "-D", "-m", "0644", str(source), str(temporary))
        privileged(MV, "-f", str(temporary), str(CATALOG_PATH))
    except CommandFailed:
        with suppress(CommandFailed):
            privileged(RM, "-f", str(temporary))
        raise


def install_catalog(source: Path, state_dir: Path) -> Path | None:
    with transaction_lock():
        preflight()
        backup = backup_catalog(state_dir)
        try:
            atomic_replace_catalog(source)
            refresh_caches()
        except CommandFailed as error:
            try:
                rollback_catalog(backup)
            except CommandFailed as rollback_error:
                raise CommandFailed(
                    f"catalog installation failed and rollback also failed: {rollback_error}"
                ) from error
            raise CommandFailed(
                f"catalog installation failed; previous state was restored: {error}"
            ) from error
        return backup


def remove_catalog(state_dir: Path) -> Path | None:
    with transaction_lock():
        preflight()
        backup = backup_catalog(state_dir)
        if CATALOG_PATH.exists():
            try:
                privileged(RM, "-f", str(CATALOG_PATH))
                refresh_caches()
            except CommandFailed as error:
                try:
                    rollback_catalog(backup)
                except CommandFailed as rollback_error:
                    raise CommandFailed(
                        f"catalog removal failed and rollback also failed: {rollback_error}"
                    ) from error
                raise CommandFailed(
                    f"catalog removal failed; previous state was restored: {error}"
                ) from error
        return backup


def rollback_catalog(backup: Path | None) -> None:
    if backup is None:
        privileged(RM, "-f", str(CATALOG_PATH))
    else:
        atomic_replace_catalog(backup)
    refresh_caches(restart_software=False)


def refresh_caches(*, restart_software: bool = True) -> None:
    appstreamcli = trusted_executable(APPSTREAMCLI)
    privileged(APPSTREAMCLI, "refresh-cache", "--force")
    run((appstreamcli, "refresh-cache", "--force"))

    if restart_software and GNOME_SOFTWARE.is_file() and SYSTEMCTL.is_file():
        run((str(GNOME_SOFTWARE), "--quit"), check=False)
        run((str(SYSTEMCTL), "--user", "restart", "gnome-software.service"), check=False)
