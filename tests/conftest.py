"""Pytest configuration and NetBox/Django test doubles.

Unit tests run without a NetBox installation. This module configures a minimal
Django environment and installs lightweight stand-ins for the NetBox modules
the plugin imports:

* ``netbox.plugins`` (``PluginConfig``, ``PluginTemplateExtension``)
* ``netbox.navigation.menu`` (``MENUS`` / ``get_menus``)
* ``netbox.search.backends`` (``search_backend``)

Real NetBox boot coverage lives in ``tests/test_netbox_boot.py`` and runs
inside official NetBox containers.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class StubSearchBackend:
    """In-memory stand-in for ``netbox.search.backends.search_backend``."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []
        self.results: list[object] = []
        self.error: BaseException | None = None

    def search(self, query, user=None):
        self.calls.append((query, user))
        if self.error is not None:
            raise self.error
        return list(self.results)

    def reset(self) -> None:
        self.calls.clear()
        self.results = []
        self.error = None


def _install_netbox_stubs() -> None:
    def make_module(name: str, *, package: bool = False, **attrs) -> types.ModuleType:
        module = types.ModuleType(name)
        if package:
            module.__path__ = []  # type: ignore[attr-defined]
        for key, value in attrs.items():
            setattr(module, key, value)
        sys.modules[name] = module
        return module

    class PluginConfig:
        name = ""
        verbose_name = ""
        description = ""
        version = ""
        author = ""
        author_email = ""
        base_url = None
        min_version = None
        max_version = None
        default_settings: dict = {}
        required_settings: list = []
        middleware: list = []
        queues: list = []
        django_apps: list = []
        search_indexes = None
        data_backends = None
        graphql_schema = None
        menu = None
        menu_items = None
        template_extensions = None
        user_preferences = None

    class PluginTemplateExtension:
        models = None
        model = None

        def __init__(self, context):
            self.context = context

    netbox = make_module("netbox", package=True)
    netbox.plugins = make_module(  # type: ignore[attr-defined]
        "netbox.plugins",
        PluginConfig=PluginConfig,
        PluginTemplateExtension=PluginTemplateExtension,
    )
    netbox.navigation = make_module("netbox.navigation", package=True)  # type: ignore[attr-defined]
    search_backend = StubSearchBackend()
    netbox.navigation.menu = make_module(  # type: ignore[attr-defined]
        "netbox.navigation.menu",
        MENUS=(),
        get_menus=lambda: (),
    )
    netbox.search = make_module("netbox.search", package=True)  # type: ignore[attr-defined]
    netbox.search.backends = make_module(  # type: ignore[attr-defined]
        "netbox.search.backends",
        search_backend=search_backend,
    )


_install_netbox_stubs()


def _configure_django() -> None:
    import django
    from django.conf import settings

    if settings.configured:
        return

    settings.configure(
        DEBUG=False,
        SECRET_KEY="test-secret-key-not-for-production-0123456789abcdef",
        ALLOWED_HOSTS=["testserver", "localhost"],
        INSTALLED_APPS=[
            "django.contrib.contenttypes",
            "django.contrib.auth",
            "django.contrib.staticfiles",
        ],
        DATABASES={
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": ":memory:",
            }
        },
        ROOT_URLCONF="tests.urls",
        STATIC_URL="/static/",
        LOGIN_URL="/login/",
        USE_TZ=True,
        PLUGINS=["netbox_command_palette"],
        PLUGINS_CONFIG={"netbox_command_palette": {}},
    )
    django.setup()


_configure_django()


from django.conf import settings  # noqa: E402


@pytest.fixture(autouse=True)
def default_plugin_settings():
    """Give every test a clean PLUGINS_CONFIG and restore it afterwards."""
    original = settings.PLUGINS_CONFIG
    settings.PLUGINS_CONFIG = {"netbox_command_palette": {}}
    try:
        yield settings.PLUGINS_CONFIG
    finally:
        settings.PLUGINS_CONFIG = original


@pytest.fixture
def plugin_settings(default_plugin_settings):
    """Mutable ``PLUGINS_CONFIG['netbox_command_palette']`` for one test."""

    def configure(**values):
        default_plugin_settings["netbox_command_palette"] = dict(values)
        return default_plugin_settings["netbox_command_palette"]

    return configure


@pytest.fixture
def search_backend():
    backend = sys.modules["netbox.search.backends"].search_backend
    backend.reset()
    try:
        yield backend
    finally:
        backend.reset()


@pytest.fixture
def menu_module():
    return sys.modules["netbox.navigation.menu"]
