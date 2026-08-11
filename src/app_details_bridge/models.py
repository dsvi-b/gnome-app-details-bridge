from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


@dataclass(frozen=True)
class DesktopEntry:
    desktop_id: str
    path: Path
    name: str
    command: str
    icon: str
    categories: tuple[str, ...]


@dataclass(frozen=True)
class AppStreamMatch:
    component_id: str
    origin: str
    package_names: tuple[str, ...] = ()


class BridgeKind(str, Enum):
    MISSING_METADATA = "missing-metadata"
    NATIVE_PACKAGE = "native-package"


@dataclass(frozen=True)
class Bridge:
    desktop: DesktopEntry
    component_id: str
    kind: BridgeKind
    package_name: str | None = None


@dataclass(frozen=True)
class ScanResult:
    visible_count: int
    recognized_count: int
    bridges: tuple[Bridge, ...]
