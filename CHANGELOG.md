# Changelog

## 0.1.0 - 2026-08-11

- Scan visible XDG desktop entries in precedence order.
- Generate fallback AppStream components for launchers without metadata.
- Link installed DEB and RPM packages to Flatpak-only application pages.
- Add local and themed icons required by GNOME Software detail queries.
- Install and remove the catalog through polkit.
- Validate generated XML before installation.
- Replace catalogs atomically, with exclusive backups and rollback on refresh failure.
- Serialize system catalog changes across concurrent processes.
- Refresh AppStream and GNOME Software after changes.
