from __future__ import annotations

import os
import shutil
from pathlib import Path

from .models import DesktopEntry


def application_dirs(home: Path | None = None) -> tuple[Path, ...]:
    home = home or Path.home()
    data_home_value = os.environ.get("XDG_DATA_HOME")
    data_home = Path(data_home_value) if data_home_value else home / ".local/share"
    if not data_home.is_absolute():
        data_home = home / ".local/share"

    data_dirs_value = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    data_dirs = [
        Path(item) for item in data_dirs_value.split(":") if item and Path(item).is_absolute()
    ]

    ordered = [data_home / "applications", *(item / "applications" for item in data_dirs)]
    return tuple(dict.fromkeys(ordered))


def parse_desktop_file(path: Path) -> tuple[dict[str, str], bool]:
    fields: dict[str, str] = {}
    in_entry = False
    for raw_line in path.read_text(errors="replace").splitlines():
        line = raw_line.strip()
        if line.startswith("["):
            in_entry = line == "[Desktop Entry]"
            continue
        if in_entry and "=" in line:
            key, value = line.split("=", 1)
            fields.setdefault(key, value)

    return fields, entry_is_hidden(fields)


def entry_is_hidden(fields: dict[str, str], current_desktops: set[str] | None = None) -> bool:
    if fields.get("Hidden", "").lower() == "true":
        return True
    if fields.get("NoDisplay", "").lower() == "true":
        return True
    if fields.get("Type") != "Application":
        return True

    if current_desktops is None:
        current_desktops = {
            item for item in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":") if item
        }
    only_show_in = _desktop_list(fields.get("OnlyShowIn", ""))
    not_show_in = _desktop_list(fields.get("NotShowIn", ""))
    if only_show_in and current_desktops.isdisjoint(only_show_in):
        return True
    if not current_desktops.isdisjoint(not_show_in):
        return True

    try_exec = fields.get("TryExec")
    return bool(try_exec and not _try_exec_exists(try_exec))


def _desktop_list(value: str) -> set[str]:
    return {item for item in value.split(";") if item}


def _try_exec_exists(value: str) -> bool:
    executable = Path(value)
    if executable.is_absolute():
        return executable.is_file() and os.access(executable, os.X_OK)
    return shutil.which(value) is not None


def discover_desktop_entries(
    directories: tuple[Path, ...] | None = None,
) -> tuple[DesktopEntry, ...]:
    if directories is None:
        directories = application_dirs()
    seen: set[str] = set()
    entries: list[DesktopEntry] = []

    for directory in directories:
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*.desktop")):
            desktop_id = path.relative_to(directory).as_posix().replace("/", "-")
            if desktop_id in seen:
                continue
            seen.add(desktop_id)

            fields, hidden = parse_desktop_file(path)
            if hidden:
                continue
            name = fields.get("Name", desktop_id.removesuffix(".desktop"))
            categories = tuple(item for item in fields.get("Categories", "").split(";") if item)
            entries.append(
                DesktopEntry(
                    desktop_id=desktop_id,
                    path=path,
                    name=name,
                    command=fields.get("Exec", ""),
                    icon=fields.get("Icon") or "application-x-executable",
                    categories=categories,
                )
            )

    return tuple(entries)
