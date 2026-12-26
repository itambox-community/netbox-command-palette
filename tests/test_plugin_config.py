"""Tests for plugin metadata, packaging assumptions, and the support matrix."""

from __future__ import annotations

import re
from pathlib import Path

from netbox_command_palette import CommandPaletteConfig, config

from tests.netbox_matrix import SUPPORTED_NETBOX_MINORS

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _read(relative_path: str) -> str:
    return (PROJECT_ROOT / relative_path).read_text(encoding="utf-8")


class TestPluginConfig:
    def test_config_metadata(self):
        assert config is CommandPaletteConfig
        assert config.name == "netbox_command_palette"
        assert config.verbose_name == "NetBox Command Palette"
        assert config.base_url == "command-palette"
        assert config.author == "ITAMBox Community"
        assert config.description

    def test_supported_netbox_version_bounds(self):
        assert config.min_version == "4.1.0"
        # Newer 4.x minors are supported on a best-effort basis, so no upper bound.
        assert config.max_version is None

    def test_default_settings(self):
        assert config.default_settings == {
            "max_search_results": 15,
            "max_search_items_per_model": 5,
            "show_footer_credit": True,
        }

    def test_plugin_version_matches_pyproject(self):
        match = re.search(
            r'^version\s*=\s*"([^"]+)"',
            _read("pyproject.toml"),
            flags=re.MULTILINE,
        )
        assert match, "version not found in pyproject.toml"
        assert config.version == match.group(1)


class TestPackagingAndDocs:
    def test_static_assets_exist_in_package(self):
        static_dir = PROJECT_ROOT / "netbox_command_palette" / "static" / "netbox_command_palette"
        assert (static_dir / "command-palette.js").is_file()
        assert (static_dir / "command-palette.css").is_file()

    def test_static_assets_are_declared_as_package_data(self):
        pyproject = _read("pyproject.toml")
        assert '"static/netbox_command_palette/*"' in pyproject

    def test_readme_compatibility_matrix_matches_boot_matrix(self):
        readme = _read("README.md")
        rows = re.findall(
            r"^\|\s*(4\.\d)\s*\|\s*`(v4\.\d+\.\d+)`\s*\|",
            readme,
            flags=re.MULTILINE,
        )
        assert rows, "compatibility matrix not found in README.md"
        assert dict(rows) == SUPPORTED_NETBOX_MINORS

    def test_readme_documents_minimum_version(self):
        readme = _read("README.md")
        assert "min_version = 4.1.0" in readme

    def test_readme_documents_how_to_run_tests(self):
        readme = _read("README.md")
        assert "Running tests" in readme
        assert "pytest -m boot" in readme
        assert 'pytest -m "not boot"' in readme
