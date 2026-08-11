import subprocess
from pathlib import Path

import pytest

from app_details_bridge import system


def test_trusted_executable_rejects_user_owned_file(tmp_path: Path) -> None:
    executable = tmp_path / "appstreamcli"
    executable.write_text("#!/bin/sh\n")
    executable.chmod(0o755)

    with pytest.raises(system.CommandFailed, match="untrusted executable"):
        system.trusted_executable(executable)


def test_privileged_commands_ignore_caller_path(monkeypatch, tmp_path: Path) -> None:
    hostile = tmp_path / "pkexec"
    hostile.write_text("#!/bin/sh\n")
    hostile.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    captured = []
    monkeypatch.setattr(system, "trusted_executable", lambda path: str(path))

    def fake_run(command, *, check=True):
        captured.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(system, "run", fake_run)

    system.privileged(system.INSTALL, "--version")

    assert captured == [("/usr/bin/pkexec", "/usr/bin/install", "--version")]


def test_failed_refresh_restores_previous_catalog(monkeypatch, tmp_path: Path) -> None:
    source = tmp_path / "new.xml"
    backup = tmp_path / "backup.xml"
    source.write_text("new")
    backup.write_text("old")
    privileged_calls = []
    refresh_calls = 0

    monkeypatch.setattr(system, "preflight", lambda: None)
    monkeypatch.setattr(system, "backup_catalog", lambda state_dir: backup)

    def fake_privileged(command, *arguments):
        privileged_calls.append((command, arguments))
        return subprocess.CompletedProcess([], 0, "", "")

    def fake_refresh(*, restart_software=True):
        nonlocal refresh_calls
        refresh_calls += 1
        if refresh_calls == 1:
            raise system.CommandFailed("refresh failed")

    monkeypatch.setattr(system, "privileged", fake_privileged)
    monkeypatch.setattr(system, "refresh_caches", fake_refresh)

    with pytest.raises(system.CommandFailed, match="previous state was restored"):
        system.install_catalog(source, tmp_path / "state")

    assert [command for command, _ in privileged_calls] == [
        system.INSTALL,
        system.MV,
        system.INSTALL,
        system.MV,
    ]
    assert privileged_calls[0][1][-1] != str(system.CATALOG_PATH)
    assert privileged_calls[1][1][-1] == str(system.CATALOG_PATH)
    assert privileged_calls[2][1][3] == str(backup)
    assert privileged_calls[3][1][-1] == str(system.CATALOG_PATH)


def test_atomic_replace_does_not_move_failed_copy(monkeypatch, tmp_path: Path) -> None:
    source = tmp_path / "new.xml"
    source.write_text("new")
    calls = []

    def fake_privileged(command, *arguments):
        calls.append((command, arguments))
        if command == system.INSTALL:
            raise system.CommandFailed("copy failed")
        return subprocess.CompletedProcess([], 0, "", "")

    monkeypatch.setattr(system, "privileged", fake_privileged)

    with pytest.raises(system.CommandFailed, match="copy failed"):
        system.atomic_replace_catalog(source)

    assert not any(command == system.MV for command, _ in calls)
    assert not any(
        arguments and arguments[-1] == str(system.CATALOG_PATH) for _, arguments in calls
    )


def test_backups_use_exclusive_names(monkeypatch, tmp_path: Path) -> None:
    catalog = tmp_path / "catalog.xml"
    catalog.write_text("catalog")
    monkeypatch.setattr(system, "CATALOG_PATH", catalog)

    first = system.backup_catalog(tmp_path / "state")
    second = system.backup_catalog(tmp_path / "state")

    assert first is not None
    assert second is not None
    assert first != second
    assert first.read_text() == "catalog"
    assert second.read_text() == "catalog"


def test_run_normalizes_spawn_errors(monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise OSError("spawn failed")

    monkeypatch.setattr(system.subprocess, "run", fail)

    with pytest.raises(system.CommandFailed, match="spawn failed"):
        system.run(("/missing",))


def test_transaction_lock_rejects_concurrent_operation() -> None:
    with (
        system.transaction_lock(),
        pytest.raises(system.CommandFailed, match="already running"),
        system.transaction_lock(),
    ):
        pass

    with system.transaction_lock():
        pass
