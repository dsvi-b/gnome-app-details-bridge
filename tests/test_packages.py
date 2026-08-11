from pathlib import Path

from app_details_bridge.packages import (
    PackageResolver,
    absolute_executable,
    is_generic_runner,
    parse_dpkg_owner,
    parse_rpm_owner,
)


def test_absolute_executable() -> None:
    assert absolute_executable('/opt/Demo/demo --open "%U"') == Path("/opt/Demo/demo")


def test_absolute_executable_skips_env_assignments() -> None:
    command = "env DESKTOPINTEGRATION=1 QT_QPA_PLATFORM=wayland /opt/demo.AppImage"
    assert absolute_executable(command) == Path("/opt/demo.AppImage")


def test_relative_executable_is_not_guessed() -> None:
    assert absolute_executable("python3 /home/test/demo.py") is None


def test_invalid_command_returns_none() -> None:
    assert absolute_executable("'unterminated") is None


def test_versioned_and_common_interpreters_are_generic_runners() -> None:
    assert is_generic_runner("python3.14")
    assert is_generic_runner("python3.14t")
    assert is_generic_runner("perl")
    assert is_generic_runner("ruby3.3")
    assert is_generic_runner("nodejs20")
    assert is_generic_runner("Rscript")
    assert is_generic_runner("dash")
    assert is_generic_runner("fish")
    assert is_generic_runner("ksh")


def test_application_binary_is_not_a_generic_runner() -> None:
    assert not is_generic_runner("inkscape")


def test_flatpak_export_is_not_owned_by_flatpak_package(tmp_path: Path) -> None:
    resolver = PackageResolver()
    desktop = tmp_path / "flatpak/exports/share/applications/org.example.Demo.desktop"

    assert resolver.owner_for_entry(desktop, "/usr/bin/flatpak run org.example.Demo") is None


def test_dpkg_owner_requires_exact_path() -> None:
    output = "demo: /usr/bin/demo-helper\n"

    assert parse_dpkg_owner(output, Path("/usr/bin/demo")) is None


def test_dpkg_owner_ignores_diversion_lines() -> None:
    output = "diversion by demo from: /usr/bin/demo\ndemo: /usr/bin/demo\n"

    assert parse_dpkg_owner(output, Path("/usr/bin/demo")) == "demo"


def test_dpkg_owner_removes_architecture() -> None:
    output = "demo:amd64: /usr/bin/demo\n"

    assert parse_dpkg_owner(output, Path("/usr/bin/demo")) == "demo"


def test_dpkg_owner_rejects_ambiguous_packages() -> None:
    output = "demo-one: /usr/bin/demo\ndemo-two: /usr/bin/demo\n"

    assert parse_dpkg_owner(output, Path("/usr/bin/demo")) is None


def test_dpkg_owner_rejects_multiple_package_prefix() -> None:
    output = "demo-one, demo-two: /usr/bin/demo\n"

    assert parse_dpkg_owner(output, Path("/usr/bin/demo")) is None


def test_rpm_owner_accepts_one_unique_package() -> None:
    assert parse_rpm_owner("demo\ndemo\n") == "demo"


def test_rpm_owner_rejects_ambiguous_packages() -> None:
    assert parse_rpm_owner("demo-one\ndemo-two\n") is None
