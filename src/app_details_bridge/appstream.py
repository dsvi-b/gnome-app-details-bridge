from __future__ import annotations

from pathlib import Path

from .models import AppStreamMatch

CATALOG_PATH = Path("/usr/share/swcatalog/xml/app-details-bridge.xml")


class AppStreamUnavailable(RuntimeError):
    pass


class AppStreamIndex:
    def __init__(self) -> None:
        try:
            import gi

            gi.require_version("AppStream", "1.0")
            from gi.repository import AppStream
        except (ImportError, ValueError) as error:
            raise AppStreamUnavailable(
                "AppStream Python bindings are missing. Install gir1.2-appstream-1.0."
            ) from error

        self._appstream = AppStream
        self._pool = AppStream.Pool.new()
        self._pool.set_load_std_data_locations(True)
        if not self._pool.load():
            raise AppStreamUnavailable("Could not load the system AppStream pool.")

    def matches(self, desktop_id: str) -> tuple[AppStreamMatch, ...]:
        box = self._pool.get_components_by_launchable(
            self._appstream.LaunchableKind.DESKTOP_ID, desktop_id
        )
        result: list[AppStreamMatch] = []
        for index in range(box.get_size()):
            component = box.index_safe(index)
            result.append(
                AppStreamMatch(
                    component_id=component.get_id(),
                    origin=component.get_origin() or "",
                    package_names=tuple(component.get_pkgnames() or ()),
                )
            )
        return tuple(result)
