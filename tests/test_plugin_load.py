"""Import-level plugin load checks across the supported NetBox API profiles.

These tests run in an isolated subprocess per minor line and stub the NetBox
navigation API that actually differs across the matrix:

* NetBox 4.1-4.4 expose a module-level ``MENUS`` tuple.
* NetBox 4.5+ expose ``get_menus()`` and no ``MENUS`` symbol.

The real container boot is covered separately in ``tests/test_netbox_boot.py``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.netbox_matrix import STATIC_MENUS_LAST_MINOR, SUPPORTED_NETBOX_MINORS

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PLUGINS_STUB = """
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
    default_settings = {}
    required_settings = []
    middleware = []
    queues = []
    django_apps = []


class PluginTemplateExtension:
    models = None
    model = None

    def __init__(self, context):
        self.context = context
"""

STATIC_MENU_STUB = """
from types import SimpleNamespace

MENUS = (SimpleNamespace(label="Stub Navigation", groups=()),)
"""

DYNAMIC_MENU_STUB = """
from types import SimpleNamespace


def get_menus():
    return (SimpleNamespace(label="Stub Navigation", groups=()),)
"""

SEARCH_BACKEND_STUB = """
class _SearchBackend:
    def search(self, query, user=None):
        return []


search_backend = _SearchBackend()
"""

RUNNER = r"""
import json
import sys

stub_dir, project_root = sys.argv[1], sys.argv[2]
sys.path.insert(0, project_root)
sys.path.insert(0, stub_dir)

from django.conf import settings

settings.configure(
    SECRET_KEY="x" * 50,
    STATIC_URL="/static/",
    PLUGINS_CONFIG={"netbox_command_palette": {}},
    INSTALLED_APPS=[
        "django.contrib.contenttypes",
        "django.contrib.auth",
        "django.contrib.staticfiles",
    ],
)
import django

django.setup()

import netbox_command_palette
from netbox_command_palette import template_content, urls, views

menus = list(views._get_menus())
print(
    "NCP_PROBE="
    + json.dumps(
        {
            "config_name": netbox_command_palette.config.name,
            "config_base_url": netbox_command_palette.config.base_url,
            "static_menus_bound": views._STATIC_MENUS is not None,
            "menu_labels": [str(getattr(menu, "label", "")) for menu in menus],
            "app_name": urls.app_name,
            "query_pattern": urls.urlpatterns[0].name,
            "extension": template_content.CommandPaletteExtension.__name__,
        }
    )
)
"""


def _write_stub_tree(root: Path, menu_api: str) -> None:
    (root / "netbox" / "navigation").mkdir(parents=True)
    (root / "netbox" / "search").mkdir(parents=True)
    (root / "netbox" / "__init__.py").write_text("", encoding="utf-8")
    (root / "netbox" / "plugins.py").write_text(PLUGINS_STUB, encoding="utf-8")
    (root / "netbox" / "navigation" / "__init__.py").write_text("", encoding="utf-8")
    menu_source = STATIC_MENU_STUB if menu_api == "static" else DYNAMIC_MENU_STUB
    (root / "netbox" / "navigation" / "menu.py").write_text(menu_source, encoding="utf-8")
    (root / "netbox" / "search" / "__init__.py").write_text("", encoding="utf-8")
    (root / "netbox" / "search" / "backends.py").write_text(
        SEARCH_BACKEND_STUB, encoding="utf-8"
    )


def _expected_menu_api(minor: str) -> str:
    current = tuple(int(part) for part in minor.split("."))
    boundary = tuple(int(part) for part in STATIC_MENUS_LAST_MINOR.split("."))
    return "static" if current <= boundary else "dynamic"


def _run_probe(tmp_path: Path, menu_api: str) -> dict:
    stub_dir = tmp_path / "stubs"
    _write_stub_tree(stub_dir, menu_api)
    result = subprocess.run(
        [sys.executable, "-c", RUNNER, str(stub_dir), str(PROJECT_ROOT)],
        capture_output=True,
        text=True,
        timeout=60,
        env=os.environ.copy(),
    )
    assert result.returncode == 0, (
        f"Plugin import probe failed for {menu_api} menu API.\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    marker = "NCP_PROBE="
    line = next(
        (line for line in result.stdout.splitlines() if line.startswith(marker)),
        None,
    )
    assert line is not None, f"Probe output missing marker:\n{result.stdout}"
    return json.loads(line[len(marker) :])


@pytest.mark.parametrize(
    ("minor", "tag"),
    list(SUPPORTED_NETBOX_MINORS.items()),
    ids=[f"netbox-{minor}" for minor in SUPPORTED_NETBOX_MINORS],
)
def test_plugin_imports_against_supported_netbox_api(tmp_path, minor, tag):
    menu_api = _expected_menu_api(minor)
    report = _run_probe(tmp_path, menu_api)

    assert report["config_name"] == "netbox_command_palette"
    assert report["config_base_url"] == "command-palette"
    assert report["menu_labels"] == ["Stub Navigation"]
    assert report["static_menus_bound"] is (menu_api == "static")
    assert report["app_name"] == "netbox_command_palette"
    assert report["query_pattern"] == "query"
    assert report["extension"] == "CommandPaletteExtension"
