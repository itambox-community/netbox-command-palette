"""Unit tests for query handling in the command palette backend."""

from __future__ import annotations

import json

import pytest
from django.test import RequestFactory
from django.urls import NoReverseMatch

from netbox_command_palette import views
from tests.factories import FakeUser

rf = RequestFactory()


def _make_request(query=None, user=None):
    params = {} if query is None else {"q": query}
    request = rf.get("/plugins/command-palette/query/", data=params)
    request.user = user if user is not None else FakeUser()
    return request


def _call_view(query=None, user=None):
    request = _make_request(query=query, user=user)
    return views.CommandPaletteView.as_view()(request)


class TestMatches:
    def test_empty_query_matches_everything(self):
        assert views._matches("", "Devices", "DCIM") is True
        assert views._matches("", None, "") is True
        assert views._matches("", ) is True

    def test_single_token_is_case_insensitive_substring(self):
        assert views._matches("DEV", "Devices", "DCIM") is True
        assert views._matches("power", "Power Ports", "Devices", "DCIM") is True
        assert views._matches("switch", "Devices", "DCIM") is False

    def test_all_tokens_must_match(self):
        assert views._matches("add device", "Add Device", "DCIM") is True
        assert views._matches("add site", "Add Device", "DCIM") is False

    def test_tokens_can_match_across_values(self):
        assert views._matches("device dcim", "Devices", "DCIM") is True
        assert views._matches("dcim switch", "Devices", "DCIM") is False

    def test_tokens_are_split_on_whitespace(self):
        assert views._matches("  add   device  ", "Add Device") is True
        assert views._matches("\tdevice\n", "Add Device") is True

    def test_none_and_empty_values_are_ignored(self):
        assert views._matches("none", None, "") is False
        assert views._matches("device", None, "Devices", "") is True

    def test_non_string_values_are_stringified(self):
        assert views._matches("42", 42) is True
        assert views._matches("none", 0) is False


class TestExtractMdiIcon:
    def test_returns_first_mdi_token(self):
        assert views._extract_mdi_icon("mdi mdi-server mdi-switch") == "mdi-server"
        assert views._extract_mdi_icon("mdi-view-grid") == "mdi-view-grid"

    def test_uses_fallback_without_mdi_token(self):
        assert views._extract_mdi_icon("fa fa-server") == "mdi-chevron-right"
        assert views._extract_mdi_icon("mdi") == "mdi-chevron-right"

    def test_uses_custom_fallback(self):
        assert views._extract_mdi_icon("", fallback="mdi-folder-outline") == "mdi-folder-outline"
        assert views._extract_mdi_icon(None, fallback="mdi-plus") == "mdi-plus"

    def test_coerces_non_string_values(self):
        assert views._extract_mdi_icon(123, fallback="mdi-x") == "mdi-x"


class TestSafeReverse:
    def test_reverses_named_routes(self):
        assert views._safe_reverse("home") == "/"
        assert views._safe_reverse("dcim:device_list") == "/dcim/devices/"

    def test_returns_empty_string_for_missing_name(self):
        assert views._safe_reverse(None) == ""
        assert views._safe_reverse("") == ""

    def test_returns_empty_string_when_route_cannot_be_reversed(self):
        assert views._safe_reverse("does-not-exist") == ""
        assert views._safe_reverse("dcim:does_not_exist") == ""

    def test_returns_empty_string_on_no_reverse_match(self, monkeypatch):
        def raise_no_reverse(name):
            raise NoReverseMatch(name)

        monkeypatch.setattr(views, "reverse", raise_no_reverse)
        assert views._safe_reverse("home") == ""


class TestHasPermissions:
    def test_no_permissions_required(self):
        user = FakeUser(permissions=())
        assert views._has_permissions(user, None) is True
        assert views._has_permissions(user, ()) is True
        assert user.permission_checks == []

    def test_checks_user_permissions(self):
        user = FakeUser(permissions={"dcim.view_device"})
        assert views._has_permissions(user, ["dcim.view_device"]) is True
        assert views._has_permissions(user, ["dcim.view_device", "dcim.add_device"]) is False
        assert user.permission_checks == [
            ["dcim.view_device"],
            ["dcim.view_device", "dcim.add_device"],
        ]

    def test_staff_only_accepts_legacy_is_staff_users(self):
        user = FakeUser(is_staff=True, is_superuser=False)
        assert views._has_permissions(user, None, staff_only=True) is True

    def test_staff_only_accepts_superusers_without_is_staff(self):
        # NetBox 4.5+ removed User.is_staff; superusers must still pass.
        user = FakeUser(is_staff=None, is_superuser=True)
        assert views._has_permissions(user, None, staff_only=True) is True

    def test_staff_only_rejects_regular_users_without_is_staff(self):
        user = FakeUser(is_staff=None, is_superuser=False, permissions={"dcim.view_device"})
        assert views._has_permissions(user, ["dcim.view_device"], staff_only=True) is False
        assert user.permission_checks == []

    def test_staff_only_rejects_non_staff_is_staff_false(self):
        user = FakeUser(is_staff=False, is_superuser=False)
        assert views._has_permissions(user, None, staff_only=True) is False

    def test_staff_only_still_checks_permissions_after_staff_gate(self):
        user = FakeUser(is_staff=None, is_superuser=True, permissions=set())
        assert views._has_permissions(user, ["dcim.view_device"], staff_only=True) is False


class TestGetMenus:
    def test_uses_static_menus_when_available(self, monkeypatch, menu_module):
        static_menu = object()
        monkeypatch.setattr(views, "_STATIC_MENUS", (static_menu,))

        def fail():
            raise AssertionError("get_menus() must not be called when MENUS exists")

        monkeypatch.setattr(menu_module, "get_menus", fail)
        assert list(views._get_menus()) == [static_menu]

    def test_uses_get_menus_when_static_menus_are_unavailable(self, monkeypatch, menu_module):
        dynamic_menu = object()
        monkeypatch.setattr(views, "_STATIC_MENUS", None)
        monkeypatch.setattr(menu_module, "get_menus", lambda: (dynamic_menu,))
        assert list(views._get_menus()) == [dynamic_menu]

    def test_get_menus_reads_module_function_at_call_time(self, monkeypatch, menu_module):
        monkeypatch.setattr(views, "_STATIC_MENUS", None)
        first = object()
        second = object()
        monkeypatch.setattr(menu_module, "get_menus", lambda: (first,))
        assert list(views._get_menus()) == [first]
        monkeypatch.setattr(menu_module, "get_menus", lambda: (second,))
        assert list(views._get_menus()) == [second]


class TestQueryNormalization:
    @pytest.fixture(autouse=True)
    def no_menus(self, monkeypatch):
        monkeypatch.setattr(views, "_get_menus", lambda: ())

    def test_missing_query_defaults_to_empty_string(self, search_backend):
        response = _call_view(query=None)
        assert response.status_code == 200
        payload = json.loads(response.content)
        assert payload["query"] == ""
        by_id = {group["id"]: group["items"] for group in payload["groups"]}
        assert set(by_id) == {"actions", "navigation"}
        assert [item["id"] for item in by_id["actions"]] == ["action-toggle-theme"]
        assert [item["id"] for item in by_id["navigation"]] == ["nav-home"]
        assert search_backend.calls == []

    def test_query_is_trimmed_before_matching_and_searching(self, search_backend):
        user = FakeUser()
        response = _call_view(query="  device  ", user=user)
        payload = json.loads(response.content)
        assert payload["query"] == "device"
        assert [call[0] for call in search_backend.calls] == ["device"]
        assert search_backend.calls[0][1] is user

    def test_whitespace_only_query_becomes_empty(self, search_backend):
        response = _call_view(query="   ")
        assert json.loads(response.content)["query"] == ""
        assert search_backend.calls == []

    def test_single_character_query_does_not_search(self, search_backend):
        response = _call_view(query="z")
        assert json.loads(response.content) == {"query": "z", "groups": []}
        assert search_backend.calls == []

    def test_two_character_query_triggers_search(self, search_backend):
        response = _call_view(query="ab")
        payload = json.loads(response.content)
        assert [call[0] for call in search_backend.calls] == ["ab"]
        # Even without matching objects the "view all" entry is returned.
        assert [group["id"] for group in payload["groups"]] == ["search"]

    def test_internal_whitespace_and_case_are_preserved(self, search_backend):
        response = _call_view(query="Core Switch")
        payload = json.loads(response.content)
        assert payload["query"] == "Core Switch"
        assert [call[0] for call in search_backend.calls] == ["Core Switch"]

    def test_trimmed_query_is_used_for_menu_matching(self, monkeypatch, search_backend):
        seen_queries = []

        def fake_get_menus():
            return ()

        monkeypatch.setattr(views, "_get_menus", fake_get_menus)
        original_matches = views._matches

        def recording_matches(query, *values):
            seen_queries.append(query)
            return original_matches(query, *values)

        monkeypatch.setattr(views, "_matches", recording_matches)
        _call_view(query="  power  ")
        assert seen_queries
        assert set(seen_queries) == {"power"}
