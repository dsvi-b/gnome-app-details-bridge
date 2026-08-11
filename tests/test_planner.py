from pathlib import Path

from app_details_bridge.models import AppStreamMatch, BridgeKind, DesktopEntry
from app_details_bridge.planner import fallback_component_id, plan_bridges


class FakeIndex:
    def __init__(self, matches=None):
        self._matches = matches or {}

    def matches(self, desktop_id):
        return self._matches.get(desktop_id, ())


class FakePackages:
    def __init__(self, owners=None):
        self._owners = owners or {}

    def owner_for_entry(self, desktop_path, command):
        return self._owners.get(desktop_path)


def entry(desktop_id="demo.desktop") -> DesktopEntry:
    return DesktopEntry(
        desktop_id=desktop_id,
        path=Path("/usr/share/applications") / desktop_id,
        name="Demo",
        command="/usr/bin/demo",
        icon="demo",
        categories=("Utility",),
    )


def test_missing_metadata_creates_fallback() -> None:
    desktop = entry()
    result = plan_bridges((desktop,), FakeIndex(), FakePackages())

    assert result.recognized_count == 0
    assert len(result.bridges) == 1
    assert result.bridges[0].kind == BridgeKind.MISSING_METADATA
    assert result.bridges[0].component_id == fallback_component_id("demo.desktop")


def test_native_package_bridges_to_flatpak_component() -> None:
    desktop = entry("org.example.Demo.desktop")
    matches = {
        desktop.desktop_id: (AppStreamMatch("org.example.Demo", "flatpak"),),
    }
    owners = {desktop.path: "demo-native"}

    result = plan_bridges((desktop,), FakeIndex(matches), FakePackages(owners))

    assert result.recognized_count == 1
    assert len(result.bridges) == 1
    assert result.bridges[0].kind == BridgeKind.NATIVE_PACKAGE
    assert result.bridges[0].component_id == "org.example.Demo"
    assert result.bridges[0].package_name == "demo-native"


def test_native_bridge_selects_flatpak_component_in_mixed_order() -> None:
    desktop = entry("org.example.Demo.desktop")
    matches = {
        desktop.desktop_id: (
            AppStreamMatch("org.wrong.Native", "ubuntu"),
            AppStreamMatch("org.correct.Flatpak", "flatpak"),
        ),
    }
    owners = {desktop.path: "demo-native"}

    result = plan_bridges((desktop,), FakeIndex(matches), FakePackages(owners))

    assert result.bridges[0].component_id == "org.correct.Flatpak"


def test_ambiguous_flatpak_ids_do_not_create_native_bridge() -> None:
    desktop = entry("org.example.Demo.desktop")
    matches = {
        desktop.desktop_id: (
            AppStreamMatch("org.example.One", "flatpak"),
            AppStreamMatch("org.example.Two", "flatpak"),
        ),
    }
    owners = {desktop.path: "demo-native"}

    result = plan_bridges((desktop,), FakeIndex(matches), FakePackages(owners))

    assert result.bridges == ()


def test_existing_native_source_needs_no_bridge() -> None:
    desktop = entry("org.example.Demo.desktop")
    matches = {
        desktop.desktop_id: (
            AppStreamMatch("org.example.Demo", "ubuntu", ("demo-native",)),
            AppStreamMatch("org.example.Demo", "flatpak"),
        ),
    }
    owners = {desktop.path: "demo-native"}

    result = plan_bridges((desktop,), FakeIndex(matches), FakePackages(owners))

    assert result.recognized_count == 1
    assert result.bridges == ()


def test_previous_bridge_does_not_count_as_real_metadata() -> None:
    desktop = entry()
    matches = {
        desktop.desktop_id: (
            AppStreamMatch(fallback_component_id(desktop.desktop_id), "app-details-bridge"),
        ),
    }

    result = plan_bridges((desktop,), FakeIndex(matches), FakePackages())

    assert result.recognized_count == 0
    assert len(result.bridges) == 1
