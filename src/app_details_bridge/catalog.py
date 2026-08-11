from __future__ import annotations

import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from .models import Bridge, BridgeKind

APPSTREAMCLI = Path("/usr/bin/appstreamcli")


class CatalogInvalid(RuntimeError):
    pass


def xml_text(value: str) -> str:
    return "".join(
        character if _valid_xml_character(character) else "\N{REPLACEMENT CHARACTER}"
        for character in value
    )


def _valid_xml_character(character: str) -> bool:
    codepoint = ord(character)
    return (
        codepoint in {0x09, 0x0A, 0x0D}
        or 0x20 <= codepoint <= 0xD7FF
        or 0xE000 <= codepoint <= 0xFFFD
        or 0x10000 <= codepoint <= 0x10FFFF
    )


def build_catalog(bridges: tuple[Bridge, ...]) -> ET.ElementTree:
    root = ET.Element("components", {"version": "1.0", "origin": "app-details-bridge"})

    for bridge in sorted(bridges, key=lambda item: item.desktop.desktop_id.casefold()):
        desktop = bridge.desktop
        component = ET.SubElement(root, "component", {"type": "desktop-application"})
        ET.SubElement(component, "id").text = xml_text(bridge.component_id)
        ET.SubElement(component, "metadata_license").text = "CC0-1.0"
        ET.SubElement(component, "name").text = xml_text(desktop.name)

        if bridge.kind == BridgeKind.NATIVE_PACKAGE:
            summary = "Native package installed on this system"
            paragraph = (
                f"Links {desktop.name} to the installed package {bridge.package_name}. "
                "The upstream application metadata may also list other package formats."
            )
        else:
            summary = "Locally installed application"
            paragraph = (
                f"Basic metadata generated from {desktop.desktop_id}. "
                "The application or its package did not provide a usable AppStream entry."
            )

        ET.SubElement(component, "summary").text = xml_text(summary)
        description = ET.SubElement(component, "description")
        ET.SubElement(description, "p").text = xml_text(paragraph)
        ET.SubElement(component, "launchable", {"type": "desktop-id"}).text = xml_text(
            desktop.desktop_id
        )

        icon_path = Path(desktop.icon)
        if icon_path.is_absolute() and not icon_path.is_file():
            icon_value = "application-x-executable"
            icon_kind = "stock"
        else:
            icon_value = desktop.icon
            icon_kind = "local" if icon_path.is_absolute() else "stock"
        ET.SubElement(component, "icon", {"type": icon_kind}).text = xml_text(icon_value)

        if bridge.package_name:
            ET.SubElement(component, "pkgname").text = xml_text(bridge.package_name)

        categories = ET.SubElement(component, "categories")
        for category in desktop.categories or ("Utility",):
            ET.SubElement(categories, "category").text = xml_text(category)

    ET.indent(root, space="  ")
    return ET.ElementTree(root)


def write_catalog(tree: ET.ElementTree, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    ET.parse(temporary)
    temporary.replace(output)


def validate_catalog(path: Path) -> None:
    try:
        ET.parse(path)
    except (ET.ParseError, OSError) as error:
        raise CatalogInvalid(f"generated catalog is not valid XML: {error}") from error

    if not APPSTREAMCLI.is_file():
        raise CatalogInvalid(f"AppStream validator is unavailable: {APPSTREAMCLI}")
    result = subprocess.run(
        (str(APPSTREAMCLI), "validate", "--no-net", "--format=yaml", str(path)),
        text=True,
        capture_output=True,
        check=False,
    )
    output = f"{result.stdout}\n{result.stderr}"
    severities = re.findall(r'^\s*"severity":\s*"([^"]+)"', result.stdout, re.MULTILINE)
    has_errors = "error" in severities
    if result.returncode not in {0, 3} or has_errors or (result.returncode == 3 and not severities):
        detail = output.strip().splitlines()[-1] if output.strip() else "unknown validation error"
        raise CatalogInvalid(f"AppStream rejected the generated catalog: {detail}")
