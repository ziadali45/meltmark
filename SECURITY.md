# Security

Meltmark is a local, single-operator tool. Its security posture is honest
about that:

- **Actor is attribution, not authentication.** Every mutation requires a
  non-blank `--actor`, recorded in the audit trail in the same transaction.
  Nothing verifies the actor is who they claim; anyone with shell access to
  the database file can write to it. Protect the file and the host.
- **File permissions.** The database and backups are created `0600`.
  Backup and restore refuse to overwrite existing files.
- **SQL.** Values are always bound parameters. IN-lists are bound as one
  JSON parameter (`json_each`). LIKE wildcards in search terms are escaped.
  No SQL text is assembled from user input.
- **No network, no secrets.** The tool makes no network calls and needs no
  credentials. Export bundles and backups contain business data; handle
  them like the database.
- **Dependencies.** No runtime dependencies. Development dependencies are
  pinned in `uv.lock`, installed in CI with `uv sync --locked`, and audited
  with `pip-audit`. GitHub Actions are pinned to commit SHAs.

To report a vulnerability, open a private security advisory on the
repository or contact the maintainer named in `pyproject.toml`.
