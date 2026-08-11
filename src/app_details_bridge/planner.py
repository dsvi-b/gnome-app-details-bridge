from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Protocol

from .models import AppStreamMatch, Bridge, BridgeKind, DesktopEntry, ScanResult


class MetadataIndex(Protocol):
    def matches(self, desktop_id: str) -> tuple[AppStreamMatch, ...]: ...


class PackageLookup(Protocol):
    def owner_for_entry(self, desktop_path: Path, command: str) -> str | None: ...


def fallback_component_id(desktop_id: str) -> str:
    digest = hashlib.sha256(desktop_id.encode()).hexdigest()[:16]
    return f"io.github.appdetailsbridge.x{digest}"


def plan_bridges(
    entries: tuple[DesktopEntry, ...],
    index: MetadataIndex,
    packages: PackageLookup,
) -> ScanResult:
    bridges: list[Bridge] = []
    recognized = 0

    for entry in entries:
        matches = index.matches(entry.desktop_id)
        package = packages.owner_for_entry(entry.path, entry.command)
        real_matches = tuple(
            match
            for match in matches
            if match.origin not in {"app-details-bridge", "local-launchers"}
        )

        if not real_matches:
            bridges.append(
                Bridge(
                    desktop=entry,
                    component_id=fallback_component_id(entry.desktop_id),
                    kind=BridgeKind.MISSING_METADATA,
                    package_name=package,
                )
            )
            continue

        recognized += 1
        has_native_package = any(
            match.origin != "flatpak" and package in match.package_names for match in real_matches
        )
        flatpak_ids = {match.component_id for match in real_matches if match.origin == "flatpak"}
        needs_native_bridge = package and len(flatpak_ids) == 1 and not has_native_package
        if needs_native_bridge:
            bridges.append(
                Bridge(
                    desktop=entry,
                    component_id=flatpak_ids.pop(),
                    kind=BridgeKind.NATIVE_PACKAGE,
                    package_name=package,
                )
            )

    return ScanResult(
        visible_count=len(entries),
        recognized_count=recognized,
        bridges=tuple(bridges),
    )
