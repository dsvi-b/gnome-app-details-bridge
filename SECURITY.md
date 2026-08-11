# Security

App Details Bridge reads desktop files and writes a system AppStream catalog after polkit
authentication. A bad package association can make GNOME Software offer an action for the wrong
package.

Review `scan` output before installation. The resolver avoids generic runners and does not execute
desktop entry commands.

Privileged operations call fixed, root-owned executables under `/usr/bin`. A failed cache refresh
restores the previous catalog. Replacement is atomic, and a machine-wide lock prevents concurrent
catalog transactions. Backups remain in the user state directory for manual recovery.

Send security reports privately through GitHub Security Advisories. Include a reproducer and the
generated XML component. Do not post working privilege-escalation paths in a public issue.

Only the latest release receives security fixes while the project remains in alpha.
