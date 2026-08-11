import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app_details_bridge import catalog
from app_details_bridge.catalog import build_catalog, validate_catalog, write_catalog
from app_details_bridge.models import Bridge, BridgeKind, DesktopEntry


def bridge(kind=BridgeKind.MISSING_METADATA, package=None) -> Bridge:
    desktop = DesktopEntry(
        desktop_id="org.example.Demo.desktop",
        path=Path("/usr/share/applications/org.example.Demo.desktop"),
        name="Demo & Tools",
        command="/usr/bin/demo",
        icon="org.example.Demo",
        categories=("Utility", "Development"),
    )
    return Bridge(desktop, "org.example.Demo", kind, package)


def test_catalog_contains_launchable_icon_and_package() -> None:
    tree = build_catalog((bridge(BridgeKind.NATIVE_PACKAGE, "demo-native"),))
    component = tree.getroot().find("component")

    assert component is not None
    assert component.findtext("id") == "org.example.Demo"
    assert component.findtext("launchable") == "org.example.Demo.desktop"
    assert component.find("icon").attrib["type"] == "stock"
    assert component.findtext("pkgname") == "demo-native"
    assert [node.text for node in component.findall("./categories/category")] == [
        "Utility",
        "Development",
    ]


def test_write_catalog_escapes_text_and_replaces_atomically(tmp_path: Path) -> None:
    output = tmp_path / "catalog.xml"
    write_catalog(build_catalog((bridge(),)), output)

    parsed = ET.parse(output)

    assert parsed.findtext("./component/name") == "Demo & Tools"
    assert not output.with_suffix(".xml.tmp").exists()


def test_missing_absolute_icon_uses_generic_stock_icon() -> None:
    base = bridge()
    desktop = DesktopEntry(
        desktop_id=base.desktop.desktop_id,
        path=base.desktop.path,
        name=base.desktop.name,
        command=base.desktop.command,
        icon="/missing/demo.png",
        categories=base.desktop.categories,
    )
    item = Bridge(desktop, base.component_id, base.kind, base.package_name)

    icon = build_catalog((item,)).find("./component/icon")

    assert icon is not None
    assert icon.attrib["type"] == "stock"
    assert icon.text == "application-x-executable"


def test_invalid_xml_control_character_is_replaced(tmp_path: Path) -> None:
    base = bridge()
    desktop = DesktopEntry(
        desktop_id=base.desktop.desktop_id,
        path=base.desktop.path,
        name="bad\x01name",
        command=base.desktop.command,
        icon=base.desktop.icon,
        categories=base.desktop.categories,
    )
    item = Bridge(desktop, base.component_id, base.kind, base.package_name)
    output = tmp_path / "catalog.xml"

    write_catalog(build_catalog((item,)), output)

    assert ET.parse(output).findtext("./component/name") == "bad\N{REPLACEMENT CHARACTER}name"


def test_missing_categories_use_utility_fallback() -> None:
    base = bridge()
    desktop = DesktopEntry(
        desktop_id=base.desktop.desktop_id,
        path=base.desktop.path,
        name=base.desktop.name,
        command=base.desktop.command,
        icon=base.desktop.icon,
        categories=(),
    )

    tree = build_catalog((Bridge(desktop, base.component_id, base.kind),))

    assert tree.findtext("./component/categories/category") == "Utility"


def test_validation_allows_expected_appstream_warnings(monkeypatch, tmp_path: Path) -> None:
    output = tmp_path / "catalog.xml"
    write_catalog(build_catalog((bridge(),)), output)
    monkeypatch.setattr(catalog, "APPSTREAMCLI", Path("/usr/bin/true"))
    monkeypatch.setattr(
        catalog.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 3, '    "severity": "warning"\n', ""
        ),
    )

    validate_catalog(output)


def test_validation_rejects_appstream_errors(monkeypatch, tmp_path: Path) -> None:
    output = tmp_path / "catalog.xml"
    write_catalog(build_catalog((bridge(),)), output)
    monkeypatch.setattr(catalog, "APPSTREAMCLI", Path("/usr/bin/true"))
    monkeypatch.setattr(
        catalog.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 3, '    "severity": "error"\n', ""
        ),
    )

    with pytest.raises(catalog.CatalogInvalid):
        validate_catalog(output)
