# netbox-command-palette

A fast, keyboard-driven **`Ctrl+K` / `Cmd+K`** command palette for [NetBox](https://github.com/netbox-community/netbox) (v4.1+).

![NetBox Command Palette — Quick Actions](docs/screenshots/command-palette-actions.jpg)

![NetBox Command Palette — Live Search](docs/screenshots/command-palette-search.jpg)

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

## Usage

Press **`Ctrl+K`** (Linux/Windows) or **`Cmd+K`** (macOS) anywhere in NetBox, or click the search shortcut button in the top navigation bar.

## Origin

Extracted from [ITAMBox](https://github.com/itambox-community) — open-source IT Asset Management built with the same NetBox-inspired philosophy.
