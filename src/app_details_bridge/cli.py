from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from . import __version__
from .appstream import CATALOG_PATH, AppStreamIndex, AppStreamUnavailable
from .catalog import CatalogInvalid, build_catalog, validate_catalog, write_catalog
from .desktop import discover_desktop_entries
from .models import Bridge, BridgeKind, ScanResult
from .packages import PackageResolver
from .planner import plan_bridges
from .system import CommandFailed, install_catalog, remove_catalog


def scan() -> tuple[ScanResult, str | None]:
    entries = discover_desktop_entries()
    packages = PackageResolver()
    result = plan_bridges(entries, AppStreamIndex(), packages)
    return result, packages.backend


def bridge_dict(bridge: Bridge) -> dict[str, object]:
    return {
        "desktop_id": bridge.desktop.desktop_id,
        "name": bridge.desktop.name,
        "path": str(bridge.desktop.path),
        "kind": bridge.kind.value,
        "component_id": bridge.component_id,
        "package_name": bridge.package_name,
    }


def print_scan(result: ScanResult, backend: str | None, *, json_output: bool) -> None:
    if json_output:
        print(
            json.dumps(
                {
                    "schema_version": 1,
                    "visible": result.visible_count,
                    "recognized": result.recognized_count,
                    "package_backend": backend,
                    "bridges": [bridge_dict(item) for item in result.bridges],
                },
                indent=2,
            )
        )
        return

    missing = sum(item.kind == BridgeKind.MISSING_METADATA for item in result.bridges)
    native = sum(item.kind == BridgeKind.NATIVE_PACKAGE for item in result.bridges)
    print(f"Visible launchers: {result.visible_count}")
    print(f"Already recognized: {result.recognized_count}")
    print(f"Missing metadata: {missing}")
    print(f"Native package bridges: {native}")
    print(f"Package backend: {backend or 'none'}")
    for bridge in result.bridges:
        package = f" [{bridge.package_name}]" if bridge.package_name else ""
        print(f"  {bridge.kind.value:18} {bridge.desktop.desktop_id}{package}")


def confirm(action: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        print(f"Refusing to {action} without --yes in a non-interactive session.", file=sys.stderr)
        return False
    return input(f"{action.capitalize()}? [y/N] ").strip().lower() in {"y", "yes"}


def state_dir() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    return base / "app-details-bridge"


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="app-details-bridge")
    root.add_argument("--version", action="version", version=__version__)
    commands = root.add_subparsers(dest="command", required=True)

    scan_parser = commands.add_parser("scan", help="show launchers which need a bridge")
    scan_parser.add_argument("--json", action="store_true")

    generate = commands.add_parser(
        "generate", help="write an AppStream catalog without installing it"
    )
    generate.add_argument("--output", type=Path, required=True)

    install = commands.add_parser("install", help="generate and install the system catalog")
    install.add_argument("--yes", action="store_true")

    uninstall = commands.add_parser("uninstall", help="remove the installed catalog")
    uninstall.add_argument("--yes", action="store_true")

    commands.add_parser("status", help="show whether the bridge catalog is installed")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "status":
            print(f"Catalog: {CATALOG_PATH}")
            print("Installed" if CATALOG_PATH.is_file() else "Not installed")
            return 0

        if args.command == "uninstall":
            if not confirm("remove the system catalog", args.yes):
                return 2
            backup = remove_catalog(state_dir())
            print("Catalog removed.")
            if backup:
                print(f"Removed catalog backed up to {backup}")
            return 0

        result, backend = scan()
        if args.command == "scan":
            print_scan(result, backend, json_output=args.json)
            return 0

        tree = build_catalog(result.bridges)
        if args.command == "generate":
            write_catalog(tree, args.output)
            validate_catalog(args.output)
            print(f"Wrote {len(result.bridges)} components to {args.output}")
            return 0

        if not confirm("install the system catalog", args.yes):
            return 2
        with tempfile.TemporaryDirectory(prefix="app-details-bridge-") as directory:
            catalog = Path(directory) / "app-details-bridge.xml"
            write_catalog(tree, catalog)
            validate_catalog(catalog)
            backup = install_catalog(catalog, state_dir())
        print(f"Installed {len(result.bridges)} components in {CATALOG_PATH}")
        if backup:
            print(f"Previous catalog backed up to {backup}")
        return 0
    except (AppStreamUnavailable, CatalogInvalid, CommandFailed, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
