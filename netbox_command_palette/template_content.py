"""Global template extensions for NetBox Command Palette."""

from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html
from netbox.plugins import PluginTemplateExtension


class CommandPaletteExtension(PluginTemplateExtension):
    models = None

    def head(self):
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

    def navbar(self):
        request = self.context.get("request")
        if not request or not getattr(request, "user", None) or not request.user.is_authenticated:
            return ""

        return (
            '<div class="nav-item d-none d-md-flex me-2">'
            '<button type="button" class="btn btn-sm btn-outline-secondary d-inline-flex align-items-center gap-2 nb-cp-trigger" '
            'data-nb-command-palette-trigger aria-label="Open Command Palette">'
            '<i class="mdi mdi-magnify" aria-hidden="true"></i>'
            '<span>Command Palette</span>'
            '<kbd class="nb-cp-kbd">Ctrl K</kbd>'
            "</button>"
            "</div>"
        )


template_extensions = [CommandPaletteExtension]
