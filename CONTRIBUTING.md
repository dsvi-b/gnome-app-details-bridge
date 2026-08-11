# Contributing

Start with an issue for changes to package matching. A false package owner can put a Remove button
on the wrong application, so each new heuristic needs a fixture and a test.

## Setup

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -e . pytest ruff
```

Before opening a pull request:

```sh
.venv/bin/ruff format --check .
.venv/bin/ruff check .
.venv/bin/pytest
```

Keep scans read-only. Put privileged operations behind a named CLI command, a confirmation, and
polkit. Never use `shell=True` for desktop entry content.

Include these details in bug reports:

- distribution and version;
- GNOME Software and AppStream versions;
- affected desktop file;
- package manager backend;
- `app-details-bridge scan --json` output for the affected entry.

Remove usernames and home paths if the launcher contains private information.
