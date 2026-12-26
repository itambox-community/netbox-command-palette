"""Tests for the navbar template extension."""

from __future__ import annotations

from django.test import RequestFactory

from netbox_command_palette import template_content
from tests.factories import FakeUser

rf = RequestFactory()


def _render(user=None, *, authenticated=True, include_request=True):
    request = rf.get("/")
    request.user = user if user is not None else FakeUser(authenticated=authenticated)
    context = {"request": request} if include_request else {}
    extension = template_content.CommandPaletteExtension(context=context)
    return extension.navbar()


class TestCommandPaletteExtension:
    def test_registers_single_global_template_extension(self):
        assert template_content.template_extensions == [
            template_content.CommandPaletteExtension
        ]
        assert template_content.CommandPaletteExtension.models is None

    def test_renders_assets_and_config_attributes(self):
        html = _render()

        assert html == (
            '<link rel="stylesheet" href="/static/netbox_command_palette/command-palette.css">'
            '<script defer src="/static/netbox_command_palette/command-palette.js" '
            'id="nb-command-palette-script" '
            'data-palette-url="/plugins/command-palette/query/" '
            'data-show-credit="true"></script>'
        )

    def test_show_footer_credit_false_is_reflected_in_markup(self, plugin_settings):
        plugin_settings(show_footer_credit=False)

        html = _render()

        assert 'data-show-credit="false"' in html
        assert 'data-show-credit="true"' not in html

    def test_show_footer_credit_defaults_to_true(self, plugin_settings):
        plugin_settings(max_search_results=25)

        html = _render()

        assert 'data-show-credit="true"' in html

    def test_show_footer_credit_explicit_true(self, plugin_settings):
        plugin_settings(show_footer_credit=True)

        assert 'data-show-credit="true"' in _render()

    def test_other_plugin_configuration_is_ignored(self, plugin_settings):
        from django.conf import settings

        settings.PLUGINS_CONFIG["some_other_plugin"] = {"show_footer_credit": False}

        html = _render()

        assert 'data-show-credit="true"' in html

    def test_anonymous_user_gets_no_markup(self):
        assert _render(authenticated=False) == ""

    def test_missing_request_gets_no_markup(self):
        extension = template_content.CommandPaletteExtension(context={})
        assert extension.navbar() == ""

    def test_request_without_user_gets_no_markup(self):
        request = rf.get("/")
        request.user = None
        extension = template_content.CommandPaletteExtension(context={"request": request})
        assert extension.navbar() == ""
