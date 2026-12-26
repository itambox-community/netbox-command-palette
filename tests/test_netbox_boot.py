"""Plugin boot tests against the supported NetBox 4.1-4.7 minor lines.

Each test builds the plugin wheel, installs it into the official
``netboxcommunity/netbox`` image for one matrix entry, and boots NetBox against
local PostgreSQL 16 and Valkey 8 containers on a private Docker network. The
test then verifies:

* the plugin passes ``manage.py check`` and database migrations;
* ``collectstatic`` publishes the plugin's CSS and JS assets;
* the plugin and its navbar template extension are registered;
* the query API works for anonymous and authenticated requests;
* the navbar injects the palette script, stylesheet, and palette URL.

Everything runs locally and read-only with respect to external services.
Set ``NETBOX_BOOT_VERSION`` (for example ``4.5`` or ``v4.5.10``) to limit the
run to a single matrix entry. Tests are skipped when Docker is unavailable.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest

from tests.netbox_matrix import SUPPORTED_NETBOX_MINORS

pytestmark = pytest.mark.boot

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NETBOX_IMAGE = "netboxcommunity/netbox"
POSTGRES_IMAGE = "postgres:16-alpine"
VALKEY_IMAGE = "valkey/valkey:8-alpine"
PLUGINS_CONFIG_PATH = "/etc/netbox/config/plugins.py"
DOCKER_TIMEOUT = 120
PULL_TIMEOUT = 900
MIGRATE_TIMEOUT = 600
SECRET_KEY = "ncp-boot-test-secret-key-0123456789abcdef0123456789abcdef"

PLUGINS_CONFIG = """\
PLUGINS = ["netbox_command_palette"]

PLUGINS_CONFIG = {
    "netbox_command_palette": {
        "max_search_results": 15,
        "max_search_items_per_model": 5,
        "show_footer_credit": True,
    },
}
"""

PROBE_SCRIPT = r"""
import json
import os
import traceback

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from netbox.registry import registry

report = {}
try:
    report["release"] = settings.RELEASE.version
    report["plugins"] = list(settings.PLUGINS)
    report["extensions"] = sorted(
        f"{ext.__module__}.{ext.__name__}"
        for ext in registry["plugins"]["template_extensions"].get(None, [])
    )
    report["query_url"] = reverse("plugins:netbox_command_palette:query")
    report["static_files"] = {
        name: os.path.isfile(
            os.path.join(settings.STATIC_ROOT, "netbox_command_palette", name)
        )
        for name in ("command-palette.css", "command-palette.js")
    }

    user_model = get_user_model()
    user, _ = user_model.objects.get_or_create(
        username="ncp-boot-test",
        defaults={"email": "ncp-boot@example.com", "is_superuser": True},
    )
    user.is_superuser = True
    user.is_active = True
    if hasattr(user, "is_staff"):
        user.is_staff = True
    user.set_password("ncp-boot-test-password")
    user.save()

    client = Client()
    anonymous = client.get(report["query_url"], {"q": ""})
    report["anonymous_status"] = anonymous.status_code
    report["anonymous_location"] = anonymous.get("Location", "")

    client.force_login(user)

    def query(value):
        response = client.get(report["query_url"], {"q": value})
        payload = json.loads(response.content)
        return {
            "status": response.status_code,
            "query": payload.get("query"),
            "groups": {
                group["id"]: {
                    "label": group["label"],
                    "count": len(group["items"]),
                    "ids": [item["id"] for item in group["items"]],
                    "titles": [item["title"] for item in group["items"]],
                }
                for group in payload.get("groups", [])
            },
        }

    report["empty"] = query("")
    report["power"] = query("power")
    report["device"] = query("device")

    home = client.get("/")
    html = home.content.decode("utf-8", errors="replace")
    report["home_status"] = home.status_code
    report["home_has_script"] = "nb-command-palette-script" in html
    report["home_has_css"] = "command-palette.css" in html
    report["home_has_palette_url"] = report["query_url"] in html
except Exception:
    report["errors"] = [traceback.format_exc()]
else:
    report["errors"] = []

print("NCP_BOOT_REPORT=" + json.dumps(report))
"""


def _selected_targets() -> list[tuple[str, str]]:
    selector = os.environ.get("NETBOX_BOOT_VERSION", "").strip()
    targets = list(SUPPORTED_NETBOX_MINORS.items())
    if not selector:
        return targets
    matches = []
    for minor, tag in targets:
        candidates = {minor, f"v{minor}", tag, tag.lstrip("v")}
        if selector in candidates:
            matches.append((minor, tag))
    if not matches:
        known = ", ".join(sorted(SUPPORTED_NETBOX_MINORS))
        raise pytest.UsageError(
            f"NETBOX_BOOT_VERSION={selector!r} is not a supported NetBox minor "
            f"or matrix tag. Known minors: {known}."
        )
    return matches


BOOT_TARGETS = _selected_targets()


def _run(cmd: list[str], *, timeout: int = DOCKER_TIMEOUT, check: bool = True):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise AssertionError(
            f"Command timed out after {timeout}s: {' '.join(cmd)}\n"
            f"stdout:\n{exc.stdout}\nstderr:\n{exc.stderr}"
        ) from exc
    if check and result.returncode != 0:
        raise AssertionError(
            f"Command failed with exit code {result.returncode}: {' '.join(cmd)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def _exec(container: str, script: str, *, timeout: int = DOCKER_TIMEOUT):
    return _run(
        ["docker", "exec", container, "bash", "-lc", script],
        timeout=timeout,
    )


def _build_wheel(workdir: Path) -> Path:
    dist_dir = workdir / "dist"
    dist_dir.mkdir()
    attempts: list[str] = []

    uv = shutil.which("uv")
    if uv:
        result = _run(
            [uv, "build", "--wheel", "--out-dir", str(dist_dir)],
            timeout=300,
            check=False,
        )
        wheels = sorted(dist_dir.glob("netbox_command_palette-*.whl"))
        if result.returncode == 0 and wheels:
            return wheels[0]
        attempts.append(f"uv build failed:\n{result.stdout}\n{result.stderr}")

    result = _run(
        [
            sys.executable,
            "-m",
            "pip",
            "wheel",
            "--no-deps",
            "--wheel-dir",
            str(dist_dir),
            str(PROJECT_ROOT),
        ],
        timeout=300,
        check=False,
    )
    wheels = sorted(dist_dir.glob("netbox_command_palette-*.whl"))
    if result.returncode == 0 and wheels:
        return wheels[0]
    attempts.append(f"pip wheel failed:\n{result.stdout}\n{result.stderr}")

    raise AssertionError("Could not build the plugin wheel:\n\n".join(attempts))


@dataclass(frozen=True)
class DockerEnvironment:
    prefix: str
    network: str
    postgres: str
    valkey: str
    workdir: Path
    wheel: Path


@pytest.fixture(scope="session")
def docker_env(tmp_path_factory):
    if shutil.which("docker") is None:
        pytest.skip("Docker CLI is required for NetBox boot tests")
    try:
        info = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        pytest.skip(f"Docker daemon is not available: {exc}")
    if info.returncode != 0:
        pytest.skip(f"Docker daemon is not available: {info.stderr.strip()[:300]}")

    workdir = tmp_path_factory.mktemp("ncp-boot")
    wheel = _build_wheel(workdir)
    plugins_config = workdir / "plugins.py"
    plugins_config.write_text(PLUGINS_CONFIG, encoding="utf-8")
    probe_script = workdir / "probe.py"
    probe_script.write_text(PROBE_SCRIPT, encoding="utf-8")

    prefix = f"ncp-boot-{uuid.uuid4().hex[:8]}"
    network = f"{prefix}-net"
    postgres = f"{prefix}-pg"
    valkey = f"{prefix}-valkey"
    _run(["docker", "network", "create", network])

    try:
        _run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                postgres,
                "--network",
                network,
                "--label",
                f"ncp-boot={prefix}",
                "-e",
                "POSTGRES_USER=netbox",
                "-e",
                "POSTGRES_PASSWORD=netbox",
                "-e",
                "POSTGRES_DB=netbox",
                POSTGRES_IMAGE,
            ],
            timeout=PULL_TIMEOUT,
        )
        _wait_for(
            lambda: (
                _run(
                    ["docker", "exec", postgres, "pg_isready", "-U", "netbox", "-d", "postgres"],
                    check=False,
                ).returncode
                == 0
            ),
            description="PostgreSQL",
        )
        _run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                valkey,
                "--network",
                network,
                "--label",
                f"ncp-boot={prefix}",
                VALKEY_IMAGE,
                "valkey-server",
                "--save",
                "",
            ],
            timeout=PULL_TIMEOUT,
        )
        _wait_for(
            lambda: (
                "PONG"
                in _run(
                    ["docker", "exec", valkey, "valkey-cli", "ping"],
                    check=False,
                ).stdout
            ),
            description="Valkey",
        )
        yield DockerEnvironment(
            prefix=prefix,
            network=network,
            postgres=postgres,
            valkey=valkey,
            workdir=workdir,
            wheel=wheel,
        )
    finally:
        listed = _run(
            [
                "docker",
                "ps",
                "-aq",
                "--filter",
                f"label=ncp-boot={prefix}",
            ],
            check=False,
        )
        containers = [name for name in listed.stdout.split() if name]
        if containers:
            _run(["docker", "rm", "-f", *containers], check=False)
        _run(["docker", "network", "rm", network], check=False)


def _wait_for(predicate, *, timeout: int = 60, description: str) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(1)
    raise AssertionError(f"Timed out after {timeout}s waiting for {description}")


@contextlib.contextmanager
def _running_netbox(env: DockerEnvironment, minor: str, tag: str):
    minor_slug = minor.replace(".", "_")
    container = f"{env.prefix}-nb-{minor_slug}"
    database = f"netbox_{minor_slug}"

    _run(["docker", "rm", "-f", container], check=False)
    _run(
        [
            "docker",
            "exec",
            env.postgres,
            "psql",
            "-U",
            "netbox",
            "-d",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE);',
        ],
        check=False,
    )
    _run(
        [
            "docker",
            "exec",
            env.postgres,
            "psql",
            "-U",
            "netbox",
            "-d",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            f'CREATE DATABASE "{database}";',
        ]
    )
    try:
        _run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                container,
                "--network",
                env.network,
                "--label",
                f"ncp-boot={env.prefix}",
                "-e",
                f"DB_HOST={env.postgres}",
                "-e",
                f"DB_NAME={database}",
                "-e",
                "DB_USER=netbox",
                "-e",
                "DB_PASSWORD=netbox",
                "-e",
                f"REDIS_HOST={env.valkey}",
                "-e",
                "REDIS_PORT=6379",
                "-e",
                f"SECRET_KEY={SECRET_KEY}",
                "-e",
                "ALLOWED_HOSTS=*",
                "-e",
                "SKIP_SUPERUSER=true",
                "-e",
                "DB_WAIT_TIMEOUT=2",
                "-e",
                "MAX_DB_WAIT_TIME=60",
                "-v",
                f"{env.workdir}:/boot:ro",
                "-v",
                f"{env.workdir / 'plugins.py'}:{PLUGINS_CONFIG_PATH}:ro",
                "--entrypoint",
                "sleep",
                f"{NETBOX_IMAGE}:{tag}",
                "infinity",
            ],
            timeout=PULL_TIMEOUT,
        )
        yield container
    finally:
        _run(["docker", "rm", "-f", container], check=False)


def _install_plugin(env: DockerEnvironment, container: str) -> None:
    wheel_path = f"/boot/dist/{env.wheel.name}"
    script = f"""\
set -euo pipefail
PY=/opt/netbox/venv/bin/python
WHEEL={wheel_path}
if "$PY" -m pip --version >/dev/null 2>&1; then
  "$PY" -m pip install --quiet --no-deps --no-index "$WHEEL"
elif command -v uv >/dev/null 2>&1; then
  uv pip install --python "$PY" --no-deps "$WHEEL"
else
  echo "Neither pip nor uv is available in the NetBox image" >&2
  exit 1
fi
"$PY" -c "import netbox_command_palette; print('INSTALLED', netbox_command_palette.__file__)"
"""
    result = _exec(container, script, timeout=180)
    assert "INSTALLED /opt/netbox/venv/" in result.stdout


def _manage(container: str, arguments: str, *, timeout: int = DOCKER_TIMEOUT):
    script = (
        "set -euo pipefail\n"
        "cd /opt/netbox/netbox\n"
        f"/opt/netbox/venv/bin/python manage.py {arguments}"
    )
    return _exec(container, script, timeout=timeout)


def _collect_report(container: str) -> dict:
    script = (
        "set -euo pipefail\n"
        "cd /opt/netbox/netbox\n"
        '/opt/netbox/venv/bin/python manage.py shell -c "$(cat /boot/probe.py)"'
    )
    result = _exec(container, script, timeout=180)
    marker = "NCP_BOOT_REPORT="
    line = next(
        (line for line in result.stdout.splitlines() if line.startswith(marker)),
        None,
    )
    assert line is not None, (
        "Boot probe output did not contain a report.\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    return json.loads(line[len(marker) :])


def _assert_boot_report(report: dict, tag: str) -> None:
    assert report["errors"] == [], "\n".join(report["errors"])
    assert report["release"] == tag.lstrip("v")
    assert "netbox_command_palette" in report["plugins"]
    assert "netbox_command_palette.template_content.CommandPaletteExtension" in report["extensions"]
    assert report["query_url"] == "/plugins/command-palette/query/"
    assert report["static_files"] == {
        "command-palette.css": True,
        "command-palette.js": True,
    }

    assert report["anonymous_status"] == 302
    assert report["anonymous_location"].startswith("/login/")

    empty = report["empty"]
    assert empty["status"] == 200
    assert empty["query"] == ""
    assert set(empty["groups"]) == {"actions", "navigation"}
    assert empty["groups"]["actions"]["count"] > 0
    assert "action-toggle-theme" in empty["groups"]["actions"]["ids"]
    assert empty["groups"]["navigation"]["count"] > 0
    assert "nav-home" in empty["groups"]["navigation"]["ids"]

    power = report["power"]
    assert power["status"] == 200
    assert power["query"] == "power"
    assert power["groups"]["actions"]["count"] > 0
    assert power["groups"]["navigation"]["count"] > 0
    assert any("power" in title.casefold() for title in power["groups"]["navigation"]["titles"])

    device = report["device"]
    assert device["status"] == 200
    assert device["query"] == "device"
    assert set(device["groups"]) == {"search", "actions", "navigation"}
    assert all(group["count"] > 0 for group in device["groups"].values())

    assert report["home_status"] == 200
    assert report["home_has_script"] is True
    assert report["home_has_css"] is True
    assert report["home_has_palette_url"] is True


@pytest.mark.parametrize(
    ("netbox_minor", "netbox_tag"),
    BOOT_TARGETS,
    ids=[f"netbox-{minor}" for minor, _ in BOOT_TARGETS],
)
def test_plugin_installs_and_boots_on_netbox(docker_env, netbox_minor, netbox_tag):
    with _running_netbox(docker_env, netbox_minor, netbox_tag) as container:
        _install_plugin(docker_env, container)

        check = _manage(container, "check", timeout=180)
        assert "System check identified no issues" in check.stdout + check.stderr

        _manage(container, "migrate --no-input", timeout=MIGRATE_TIMEOUT)
        _manage(container, "collectstatic --no-input", timeout=180)

        report = _collect_report(container)

    _assert_boot_report(report, netbox_tag)
