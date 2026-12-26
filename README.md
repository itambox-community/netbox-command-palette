# netbox-command-palette

A fast, keyboard-driven **`Ctrl+K` / `Cmd+K`** command palette for [NetBox](https://github.com/netbox-community/netbox) (v4.1+, tested through 4.7).

![NetBox Command Palette Demo](docs/screenshots/hero-command-palette.webp)

- **Instant global search** powered by NetBox's native search backend (respects object permissions, custom fields, and other plugins)
- **Quick actions** (New Device, New VM, New IP Address, New Prefix, New Site, New Rack, New Tenant, New Cable, Toggle Theme) — automatically filtered by user permissions
- **Quick navigation** across core NetBox views
- **Native Tabler / Bootstrap 5 styling** with full Light & Dark mode support and zero external JS dependencies

## Installation

```bash
pip install netbox-command-palette
```

Add the plugin to `configuration.py`:

```python
PLUGINS = [
    "netbox_command_palette",
]

PLUGINS_CONFIG = {
    "netbox_command_palette": {
        "max_search_results": 15,
        "max_search_items_per_model": 5,
        "show_footer_credit": True,
    },
}
```

Then run `collectstatic` and restart NetBox:

```bash
python manage.py collectstatic --no-input
```

## Compatibility

Qualified on 2026-12-23 against the latest patch release of each current NetBox 4.x minor line using the official Docker image (PostgreSQL 16, Valkey 8):

| NetBox minor | Tested tag | Boot & collectstatic | Navbar & assets | Query API (MENUS + search) | UI / Ctrl+K |
| --- | --- | --- | --- | --- | --- |
| 4.1 | `v4.1.11` | Pass | Pass | Pass | Pass |
| 4.2 | `v4.2.9` | Pass | Pass | Pass | Pass |
| 4.3 | `v4.3.7` | Pass | Pass | Pass | Pass |
| 4.4 | `v4.4.10` | Pass | Pass | Pass | Pass |
| 4.5 | `v4.5.10` | Pass | Pass | Pass | Pass |
| 4.6 | `v4.6.10` | Pass | Pass | Pass | Pass |
| 4.7 | `v4.7.8` | Pass | Pass | Pass | Pass |

NetBox 4.0 and earlier are not supported (`min_version = 4.1.0`). Newer 4.x minors remain supported on a best-effort basis until they are added to this matrix.

## Running tests

The repository includes a pytest suite covering query processing, result mapping, navbar template injection, and plugin loading. Development dependencies are declared in `pyproject.toml`:

```bash
python -m pip install -e ".[dev]"
ruff format --check .    # formatting check
ruff check .             # lint
pytest -m "not boot"     # unit tests only (no Docker required)
pytest -m boot           # NetBox plugin boot tests (Docker required)
pytest                   # full suite
```

The boot tests (`tests/test_netbox_boot.py`) build the plugin wheel, install it into the official `netboxcommunity/netbox` image for every entry in the compatibility matrix above, and boot NetBox against local PostgreSQL 16 and Valkey 8 containers on a private Docker network. They verify plugin loading, migrations, `collectstatic`, the query API, and the navbar extension without contacting any external or production systems. To run a single matrix entry:

```bash
NETBOX_BOOT_VERSION=4.5 pytest -m boot
```

Boot tests are skipped automatically when Docker is unavailable. The first full run pulls the NetBox images listed in the matrix.

## Continuous integration

Every pull request and every push to `main` runs the workflow in
[`.github/workflows/ci.yml`](.github/workflows/ci.yml):

| Stage | What it verifies |
| --- | --- |
| Lint | `ruff format --check .` and `ruff check .` |
| Build | Builds the sdist and wheel, then verifies the version, metadata, and packaged assets |
| Test | Unit tests (`pytest -m "not boot"`) and the NetBox 4.1–4.7 plugin boot matrix (`pytest -m boot`) |

The `lint`, `build`, `test (unit)`, and `test (4.1)` through `test (4.7)` checks
are configured as required status checks for merges into `main` through the
repository's `Protect main` ruleset.

## Usage

Press **`Ctrl+K`** (Linux/Windows) or **`Cmd+K`** (macOS) anywhere in NetBox, or click the search shortcut button in the top navigation bar.

## Changelog and releases

See [CHANGELOG.md](CHANGELOG.md) for the release history and [RELEASING.md](RELEASING.md) for the release, changelog, and release-notes process.

## Origin

Extracted from [ITAMBox](https://github.com/itambox-community) — open-source IT Asset Management built with the same NetBox-inspired philosophy.

## License

Licensed under the Apache License 2.0. See [LICENSE](LICENSE).

## Security

Please report vulnerabilities privately via [GitHub Security Advisories](https://github.com/itambox-community/netbox-command-palette/security/advisories/new). See [SECURITY.md](SECURITY.md).
