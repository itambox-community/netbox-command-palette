"""Global template extensions for NetBox Command Palette."""

from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html
from netbox.plugins import PluginTemplateExtension


class CommandPaletteExtension(PluginTemplateExtension):
    models = None

    def navbar(self):
        request = self.context.get("request")
        if not request or not getattr(request, "user", None) or not request.user.is_authenticated:
            return ""

        plugin_cfg = settings.PLUGINS_CONFIG.get("netbox_command_palette", {})
        show_credit = "true" if plugin_cfg.get("show_footer_credit", True) else "false"
        css_url = static("netbox_command_palette/command-palette.css")
        js_url = static("netbox_command_palette/command-palette.js")
        query_url = reverse("plugins:netbox_command_palette:query")

        return format_html(
            '<link rel="stylesheet" href="{}">'
            '<script defer src="{}" id="nb-command-palette-script" '
            'data-palette-url="{}" data-show-credit="{}"></script>',
            css_url,
            js_url,
            query_url,
            show_credit,
        )


template_extensions = [CommandPaletteExtension]
