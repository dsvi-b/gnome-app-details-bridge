from pathlib import Path

from app_details_bridge.desktop import (
    application_dirs,
    discover_desktop_entries,
    parse_desktop_file,
)


def write_desktop(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)


def test_parse_desktop_entry_stops_at_next_section(tmp_path: Path) -> None:
    path = tmp_path / "demo.desktop"
    write_desktop(
        path,
        """\
[Desktop Entry]
Type=Application
Name=Demo
Exec=/opt/demo/bin/demo
Icon=demo
Categories=Utility;Development;

[Desktop Action Remove]
Name=Remove Demo
Exec=remove-demo
""",
    )

    fields, hidden = parse_desktop_file(path)

    assert not hidden
    assert fields["Name"] == "Demo"
    assert fields["Exec"] == "/opt/demo/bin/demo"


def test_hidden_user_entry_masks_system_entry(tmp_path: Path) -> None:
    user = tmp_path / "user"
    system = tmp_path / "system"
    write_desktop(
        user / "demo.desktop",
        """\
[Desktop Entry]
Type=Application
Name=Hidden Demo
Hidden=true
""",
    )
    write_desktop(
        system / "demo.desktop",
        """\
[Desktop Entry]
Type=Application
Name=System Demo
Exec=/usr/bin/demo
""",
    )

    entries = discover_desktop_entries((user, system))

    assert entries == ()


def test_first_visible_entry_wins(tmp_path: Path) -> None:
    user = tmp_path / "user"
    system = tmp_path / "system"
    write_desktop(
        user / "demo.desktop",
        """\
[Desktop Entry]
Type=Application
Name=User Demo
Exec=/home/test/demo
Categories=Utility;
""",
    )
    write_desktop(
        system / "demo.desktop",
        """\
[Desktop Entry]
Type=Application
Name=System Demo
Exec=/usr/bin/demo
""",
    )

    entries = discover_desktop_entries((user, system))

    assert len(entries) == 1
    assert entries[0].name == "User Demo"


def test_application_dirs_follow_xdg_order(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_DATA_DIRS", "/first:/second")

    assert application_dirs() == (
        tmp_path / "home/applications",
        Path("/first/applications"),
        Path("/second/applications"),
    )


def test_empty_xdg_values_use_defaults(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", "")
    monkeypatch.setenv("XDG_DATA_DIRS", "")

    assert application_dirs(tmp_path) == (
        tmp_path / ".local/share/applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
    )


def test_relative_xdg_paths_are_ignored(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", "relative")
    monkeypatch.setenv("XDG_DATA_DIRS", "relative:/valid")

    assert application_dirs(tmp_path) == (
        tmp_path / ".local/share/applications",
        Path("/valid/applications"),
    )


def test_nested_path_becomes_desktop_id(tmp_path: Path) -> None:
    applications = tmp_path / "applications"
    write_desktop(
        applications / "vendor/demo.desktop",
        "[Desktop Entry]\nType=Application\nName=Demo\n",
    )

    entries = discover_desktop_entries((applications,))

    assert entries[0].desktop_id == "vendor-demo.desktop"


def test_only_show_in_filters_other_desktops(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME:ubuntu")
    applications = tmp_path / "applications"
    write_desktop(
        applications / "kde.desktop",
        "[Desktop Entry]\nType=Application\nName=KDE tool\nOnlyShowIn=KDE;\n",
    )

    assert discover_desktop_entries((applications,)) == ()


def test_not_show_in_filters_current_desktop(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME:ubuntu")
    applications = tmp_path / "applications"
    write_desktop(
        applications / "demo.desktop",
        "[Desktop Entry]\nType=Application\nName=Demo\nNotShowIn=GNOME;\n",
    )

    assert discover_desktop_entries((applications,)) == ()


def test_missing_try_exec_filters_entry(tmp_path: Path) -> None:
    applications = tmp_path / "applications"
    write_desktop(
        applications / "demo.desktop",
        "[Desktop Entry]\nType=Application\nName=Demo\nTryExec=/missing/demo\n",
    )

    assert discover_desktop_entries((applications,)) == ()
