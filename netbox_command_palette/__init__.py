"""NetBox Command Palette plugin configuration."""

from netbox.plugins import PluginConfig


class CommandPaletteConfig(PluginConfig):
    name = "netbox_command_palette"
    verbose_name = "NetBox Command Palette"
    description = "Keyboard-driven Ctrl/Cmd+K command palette and global search for NetBox."
    version = "0.1.3"
    author = "ITAMBox Community"
    base_url = "command-palette"
    min_version = "4.1.0"
    default_settings = {
        "max_search_results": 15,
        "max_search_items_per_model": 5,
        "show_footer_credit": True,
    }


config = CommandPaletteConfig
