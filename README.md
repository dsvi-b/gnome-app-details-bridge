# App Details Bridge

GNOME Shell shows **App Details** for every launcher when GNOME Software is installed. GNOME
Software cannot open that page unless it can match the launcher to AppStream metadata. Apps from a
PPA, a downloaded package, an AppImage, or a hand-written desktop file often miss that link.

App Details Bridge builds the missing local catalog entries. It also joins an installed native
package to an existing Flatpak page when both use the same application ID.

The tool does not replace AppStream metadata supplied by an application or distribution. It fills
local gaps on machines where the package is already installed.

## Current status

Version 0.1 is an alpha release. It has been tested on Ubuntu 26.04 with GNOME Shell 50, GNOME
Software 50, AppStream 1.1, and PackageKit 1.3.

Package ownership works with `dpkg` and `rpm`. Other package managers still get basic launcher
entries, without native package removal.

## What it fixes

- **App Details** opens instead of showing “There are no details for that application.”
- GNOME Software can identify native DEB or RPM installations when it only knew about the Flatpak.
- Existing AppStream entries remain untouched.
- Removed launchers disappear from the generated catalog on the next install.

AppImages, Steam games, scripts, and copied binaries do not gain an uninstall backend. Their detail
pages open, but removal stays with Gear Lever, Steam, or the installer that put them on disk.

## Requirements

- Python 3.10 or newer
- PyGObject
- AppStream introspection bindings
- `appstreamcli`
- `pkexec`
- GNOME Software

Ubuntu and Debian:

```sh
sudo apt install python3-gi gir1.2-appstream-1.0 appstream policykit-1
```

Fedora package names differ. Install Python GObject bindings, AppStream, and polkit from the system
repositories.

## Run from source

```sh
git clone https://github.com/dsvi-b/gnome-app-details-bridge.git
cd gnome-app-details-bridge
./app-details-bridge scan
```

`scan` changes nothing. Read its package associations before installing anything.

Generate a catalog for inspection:

```sh
./app-details-bridge generate --output ./app-details-bridge.xml
appstreamcli validate --no-net ./app-details-bridge.xml
```

The validator reports missing homepage, content rating, and developer fields for fallback entries.
The bridge cannot infer those values from a desktop file. Generation and installation stop if the
validator reports an error.

Install it:

```sh
./app-details-bridge install
```

Polkit asks for administrator authentication before the catalog is copied to:

```text
/usr/share/swcatalog/xml/app-details-bridge.xml
```

GNOME Software and AppStream caches refresh after installation. Open the app grid, right-click a
launcher, then choose **App Details**.

Remove the catalog:

```sh
./app-details-bridge uninstall
```

## CLI

```text
app-details-bridge scan [--json]
app-details-bridge generate --output FILE
app-details-bridge install [--yes]
app-details-bridge uninstall [--yes]
app-details-bridge status
```

`--yes` only skips the text confirmation. Polkit authentication still applies.

## How matching works

The scanner follows XDG desktop entry precedence. A hidden user entry masks a system entry with the
same desktop ID. Desktop visibility also respects `OnlyShowIn`, `NotShowIn`, and `TryExec`.

For each visible launcher it checks:

1. AppStream components that provide its desktop ID.
2. The package that owns the desktop file or its absolute executable.
3. Whether AppStream only offers a Flatpak while a native package owns the launcher.

Missing launchers get a stable ID derived from the desktop filename. Native package bridges reuse
the upstream application ID so GNOME Software can present both sources on one page.

The generated XML contains a name, icon, categories, desktop ID, and package name when ownership is
known. It does not scrape websites or fabricate screenshots, reviews, licenses, or release notes.

## Files

| Path | Purpose |
| --- | --- |
| `/usr/share/swcatalog/xml/app-details-bridge.xml` | Installed catalog |
| `~/.local/state/app-details-bridge/backups/` | Catalog backups created before replacement |

## Known limits

- A desktop file does not describe how to uninstall an arbitrary portable app.
- A copied launcher can point at a generic runner such as Python, Wine, or Flatpak. The resolver
  refuses to assign those runner packages as owners.
- PackageKit support varies by distribution.
- GNOME Software may prefer richer metadata from another source while using the local bridge only
  for package state.

Report a wrong package association with the desktop file, generated component, distribution, and
output from `app-details-bridge scan --json`. Do not install a catalog containing an association you
do not understand.

## Development

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -e . pytest ruff
.venv/bin/ruff check .
.venv/bin/pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) before changing matching rules.

## License

MIT. Generated catalog metadata uses `CC0-1.0` in its AppStream `metadata_license` field.
