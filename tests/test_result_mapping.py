"""Unit tests for mapping search results and navigation menus to palette items."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlparse

import pytest
from django.test import RequestFactory

from netbox_command_palette import views
from tests.factories import (
    FakeSearchResult,
    FakeUser,
    Menu,
    MenuButton,
    MenuGroup,
    MenuItem,
    make_search_model,
    make_search_object,
)

rf = RequestFactory()

ALL_PERMISSIONS = {
    "dcim.view_device",
    "dcim.view_site",
    "dcim.add_device",
    "dcim.add_site",
}


def _request(user=None, query=None):
    params = {} if query is None else {"q": query}
    request = rf.get("/plugins/command-palette/query/", data=params)
    request.user = user if user is not None else FakeUser(permissions=ALL_PERMISSIONS)
    return request


def _sample_menus():
    devices = MenuItem(
        link="dcim:device_list",
        link_text="Devices",
        permissions=["dcim.view_device"],
        buttons=[
            MenuButton(
                link="dcim:device_add",
                title="Add",
                icon_class="mdi mdi-plus-thick",
                permissions=["dcim.add_device"],
            ),
            MenuButton(
                link="dcim:device_import",
                title="Import",
                icon_class="mdi mdi-upload",
                permissions=["dcim.add_device"],
            ),
        ],
    )
    sites = MenuItem(
        link="dcim:site_list",
        link_text="Sites",
        permissions=["dcim.view_site"],
        buttons=[
            MenuButton(
                link="dcim:site_add",
                title="Add",
                icon_class="mdi mdi-plus-thick",
                permissions=["dcim.add_site"],
            ),
        ],
    )
    return [
        Menu(
            label="Devices",
            icon_class="mdi mdi-server",
            groups=[
                MenuGroup(label="Devices", items=[devices]),
                MenuGroup(label="Sites", items=[sites]),
            ],
        )
    ]


class TestSearchMapping:
    def test_maps_search_results_to_items(self, search_backend):
        model = make_search_model(app_label="dcim", model_name="device", verbose_name="device")
        obj = make_search_object(model, pk=7, label="edge-sw-01", url="/dcim/devices/7/")
        search_backend.results = [FakeSearchResult(object=obj)]
        request = _request(query="edge")

        items = views._build_search_items(request, "edge")

        assert items == [
            {
                "id": "search-dcim.device-7",
                "title": "edge-sw-01",
                "subtitle": "Device",
                "icon": "mdi-magnify",
                "url": "/dcim/devices/7/",
                "action": "navigate",
            },
            {
                "id": "search-view-all",
                "title": "View all search results for 'edge'",
                "subtitle": "NetBox global search",
                "icon": "mdi-magnify",
                "url": "/search/?q=edge",
                "action": "navigate",
            },
        ]

    def test_multiple_models_get_distinct_item_ids(self, search_backend):
        device_model = make_search_model(model_name="device", verbose_name="device")
        site_model = make_search_model(model_name="site", verbose_name="site")
        search_backend.results = [
            FakeSearchResult(
                object=make_search_object(device_model, pk=1, label="dev-1", url="/dcim/devices/1/")
            ),
            FakeSearchResult(
                object=make_search_object(site_model, pk=2, label="site-1", url="/dcim/sites/2/")
            ),
        ]

        items = views._build_search_items(_request(), "edge")

        assert [item["id"] for item in items[:2]] == [
            "search-dcim.device-1",
            "search-dcim.site-2",
        ]
        assert [item["subtitle"] for item in items[:2]] == ["Device", "Site"]

    def test_view_all_entry_url_encodes_query(self, search_backend):
        model = make_search_model()
        obj = make_search_object(model, pk=1, label="core-switch-1", url="/dcim/devices/1/")
        search_backend.results = [FakeSearchResult(object=obj)]

        items = views._build_search_items(_request(), "core switch")

        view_all = items[-1]
        assert view_all["id"] == "search-view-all"
        assert view_all["title"] == "View all search results for 'core switch'"
        parsed = urlparse(view_all["url"])
        assert parsed.path == "/search/"
        assert parse_qs(parsed.query) == {"q": ["core switch"]}

    def test_per_model_limit_keeps_first_results_per_model(self, search_backend, plugin_settings):
        plugin_settings(max_search_items_per_model=2, max_search_results=10)
        device_model = make_search_model(model_name="device", verbose_name="device")
        site_model = make_search_model(model_name="site", verbose_name="site")
        search_backend.results = [
            FakeSearchResult(object=make_search_object(device_model, pk=i, label=f"dev-{i}"))
            for i in (1, 2, 3, 4)
        ] + [
            FakeSearchResult(object=make_search_object(site_model, pk=9, label="site-9")),
        ]

        items = views._build_search_items(_request(), "dev")
        object_items = [item for item in items if item["id"] != "search-view-all"]

        assert [item["id"] for item in object_items] == [
            "search-dcim.device-1",
            "search-dcim.device-2",
            "search-dcim.site-9",
        ]

    def test_per_model_limit_is_independent_per_model(self, search_backend, plugin_settings):
        plugin_settings(max_search_items_per_model=1, max_search_results=10)
        device_model = make_search_model(model_name="device", verbose_name="device")
        site_model = make_search_model(model_name="site", verbose_name="site")
        search_backend.results = [
            FakeSearchResult(object=make_search_object(device_model, pk=1)),
            FakeSearchResult(object=make_search_object(device_model, pk=2)),
            FakeSearchResult(object=make_search_object(site_model, pk=3)),
            FakeSearchResult(object=make_search_object(site_model, pk=4)),
        ]

        items = views._build_search_items(_request(), "dev")
        object_items = [item for item in items if item["id"] != "search-view-all"]

        assert [item["id"] for item in object_items] == [
            "search-dcim.device-1",
            "search-dcim.site-3",
        ]

    def test_total_limit_caps_object_results(self, search_backend, plugin_settings):
        plugin_settings(max_search_results=2, max_search_items_per_model=5)
        results = []
        for index in range(4):
            model = make_search_model(model_name=f"model{index}", verbose_name="thing")
            results.append(FakeSearchResult(object=make_search_object(model, pk=index)))
        search_backend.results = results

        items = views._build_search_items(_request(), "thing")
        object_items = [item for item in items if item["id"] != "search-view-all"]

        assert [item["id"] for item in object_items] == [
            "search-dcim.model0-0",
            "search-dcim.model1-1",
        ]
        assert items[-1]["id"] == "search-view-all"

    def test_default_limits_apply_without_plugin_config(self, search_backend):
        model = make_search_model(model_name="device", verbose_name="device")
        search_backend.results = [
            FakeSearchResult(object=make_search_object(model, pk=i)) for i in range(1, 8)
        ]

        items = views._build_search_items(_request(), "dev")
        object_items = [item for item in items if item["id"] != "search-view-all"]

        assert len(object_items) == 5

    def test_default_total_limit_is_fifteen(self, search_backend):
        search_backend.results = [
            FakeSearchResult(
                object=make_search_object(
                    make_search_model(model_name=f"model{i}", verbose_name="thing"),
                    pk=i,
                )
            )
            for i in range(20)
        ]

        items = views._build_search_items(_request(), "thing")
        object_items = [item for item in items if item["id"] != "search-view-all"]

        assert len(object_items) == 15

    def test_skips_results_without_object(self, search_backend):
        model = make_search_model()
        search_backend.results = [
            FakeSearchResult(object=None),
            FakeSearchResult(object=make_search_object(model, pk=3)),
        ]

        items = views._build_search_items(_request(), "dev")
        object_items = [item for item in items if item["id"] != "search-view-all"]

        assert [item["id"] for item in object_items] == ["search-dcim.device-3"]

    def test_skips_objects_whose_url_lookup_fails(self, search_backend, plugin_settings):
        plugin_settings(max_search_items_per_model=1, max_search_results=10)
        model = make_search_model()
        search_backend.results = [
            FakeSearchResult(
                object=make_search_object(
                    model,
                    pk=1,
                    label="broken",
                    url_error=RuntimeError("no absolute url"),
                )
            ),
            FakeSearchResult(object=make_search_object(model, pk=2, label="working")),
        ]

        items = views._build_search_items(_request(), "dev")
        object_items = [item for item in items if item["id"] != "search-view-all"]

        assert [item["id"] for item in object_items] == ["search-dcim.device-2"]

    def test_backend_error_is_handled_and_view_all_still_returned(self, search_backend):
        search_backend.error = RuntimeError("search backend unavailable")

        items = views._build_search_items(_request(), "power")

        assert [item["id"] for item in items] == ["search-view-all"]

    def test_search_not_called_for_short_or_empty_queries(self, search_backend):
        request = _request()

        assert views._build_search_items(request, "") == []
        assert views._build_search_items(request, "x") == []
        assert search_backend.calls == []

    def test_search_backend_receives_trimmed_query_and_user(self, search_backend):
        user = FakeUser()
        request = _request(user=user)

        views._build_search_items(request, "core")

        assert search_backend.calls == [("core", user)]

    def test_view_all_omitted_when_search_route_is_missing(self, search_backend, monkeypatch):
        model = make_search_model()
        search_backend.results = [FakeSearchResult(object=make_search_object(model, pk=1))]
        original_safe_reverse = views._safe_reverse

        def fake_safe_reverse(name):
            if name == "search":
                return ""
            return original_safe_reverse(name)

        monkeypatch.setattr(views, "_safe_reverse", fake_safe_reverse)

        items = views._build_search_items(_request(), "dev")

        assert [item["id"] for item in items] == ["search-dcim.device-1"]

    def test_subtitle_uses_titled_verbose_name(self, search_backend):
        model = make_search_model(
            app_label="ipam", model_name="ipaddress", verbose_name="ip address"
        )
        search_backend.results = [
            FakeSearchResult(object=make_search_object(model, pk=1, label="10.0.0.1"))
        ]

        items = views._build_search_items(_request(), "10")

        assert items[0]["subtitle"] == "Ip Address"
        assert items[0]["id"] == "search-ipam.ipaddress-1"


class TestMenuMapping:
    def test_maps_navigation_items_and_subtitles(self, monkeypatch, plugin_settings):
        monkeypatch.setattr(views, "_get_menus", _sample_menus)
        actions, navigation = views._build_menu_items(_request(query=""), "")

        assert navigation == [
            {
                "id": "nav-home",
                "title": "Dashboard",
                "subtitle": "NetBox Home",
                "icon": "mdi-view-dashboard-outline",
                "url": "/",
                "action": "navigate",
            },
            {
                "id": "nav-dcim:device_list",
                "title": "Devices",
                "subtitle": "Devices",
                "icon": "mdi-server",
                "url": "/dcim/devices/",
                "action": "navigate",
            },
            {
                "id": "nav-dcim:site_list",
                "title": "Sites",
                "subtitle": "Devices › Sites",
                "icon": "mdi-server",
                "url": "/dcim/sites/",
                "action": "navigate",
            },
        ]
        assert [action["id"] for action in actions] == [
            "action-dcim:device_add",
            "action-dcim:site_add",
            "action-toggle-theme",
        ]

    def test_empty_query_only_maps_add_buttons(self, monkeypatch, plugin_settings):
        monkeypatch.setattr(views, "_get_menus", _sample_menus)
        actions, _ = views._build_menu_items(_request(query=""), "")

        assert actions == [
            {
                "id": "action-dcim:device_add",
                "title": "Add Devices",
                "subtitle": "Devices",
                "icon": "mdi-plus-thick",
                "url": "/dcim/devices/add/",
                "action": "navigate",
            },
            {
                "id": "action-dcim:site_add",
                "title": "Add Sites",
                "subtitle": "Devices › Sites",
                "icon": "mdi-plus-thick",
                "url": "/dcim/sites/add/",
                "action": "navigate",
            },
            {
                "id": "action-toggle-theme",
                "title": "Toggle Color Mode",
                "subtitle": "Switch between light and dark theme",
                "icon": "mdi-theme-light-dark",
                "url": "",
                "action": "toggle-theme",
            },
        ]

    def test_query_matches_single_menu_entry(self, monkeypatch, plugin_settings):
        monkeypatch.setattr(views, "_get_menus", _sample_menus)
        actions, navigation = views._build_menu_items(_request(query="site"), "site")

        assert [item["id"] for item in navigation] == ["nav-dcim:site_list"]
        assert [action["id"] for action in actions] == ["action-dcim:site_add"]
        assert actions[0]["title"] == "Add Sites"

    def test_query_matches_menu_label_entries_and_import_buttons(
        self, monkeypatch, plugin_settings
    ):
        monkeypatch.setattr(views, "_get_menus", _sample_menus)
        actions, navigation = views._build_menu_items(_request(query="device"), "device")

        # The "Devices" menu label matches, so entries in its "Sites" group match too.
        assert [item["id"] for item in navigation] == [
            "nav-dcim:device_list",
            "nav-dcim:site_list",
        ]
        assert [action["id"] for action in actions] == [
            "action-dcim:device_add",
            "action-dcim:device_import",
            "action-dcim:site_add",
        ]
        assert [action["title"] for action in actions] == [
            "Add Devices",
            "Import Devices",
            "Add Sites",
        ]
        assert [action["icon"] for action in actions] == [
            "mdi-plus-thick",
            "mdi-upload",
            "mdi-plus-thick",
        ]

    def test_add_button_title_case_is_insensitive_for_empty_query(
        self, monkeypatch, plugin_settings
    ):
        menu = Menu(
            label="Things",
            groups=[
                MenuGroup(
                    label="Things",
                    items=[
                        MenuItem(
                            link_text="Widget",
                            link="home",
                            buttons=[
                                MenuButton(link="search", title="ADD", icon_class="mdi mdi-plus"),
                            ],
                        )
                    ],
                )
            ],
        )
        monkeypatch.setattr(views, "_get_menus", lambda: [menu])

        actions, _ = views._build_menu_items(_request(query=""), "")

        assert [action["id"] for action in actions] == ["action-search", "action-toggle-theme"]
        assert actions[0]["title"] == "ADD Widget"

    def test_permissions_filter_navigation_and_actions(self, monkeypatch, plugin_settings):
        monkeypatch.setattr(views, "_get_menus", _sample_menus)
        user = FakeUser(permissions={"dcim.view_site", "dcim.add_device"})

        actions, navigation = views._build_menu_items(_request(user=user, query=""), "")

        assert [item["id"] for item in navigation] == ["nav-home", "nav-dcim:site_list"]
        # The device item is permission-filtered, so its Add button never runs.
        assert [action["id"] for action in actions] == ["action-toggle-theme"]

    def test_add_button_permission_is_checked_separately(self, monkeypatch, plugin_settings):
        monkeypatch.setattr(views, "_get_menus", _sample_menus)
        user = FakeUser(permissions={"dcim.view_device", "dcim.view_site"})

        actions, navigation = views._build_menu_items(_request(user=user, query=""), "")

        assert [item["id"] for item in navigation] == [
            "nav-home",
            "nav-dcim:device_list",
            "nav-dcim:site_list",
        ]
        assert [action["id"] for action in actions] == ["action-toggle-theme"]
        assert ["dcim.add_device"] in user.permission_checks
        assert ["dcim.add_site"] in user.permission_checks

    def test_staff_only_items_accept_superuser_without_is_staff(self, monkeypatch, plugin_settings):
        menu = Menu(
            label="Admin",
            groups=[
                MenuGroup(
                    label="Admin",
                    items=[
                        MenuItem(link="home", link_text="Admin Home", staff_only=True),
                        MenuItem(link="search", link_text="Public Home"),
                    ],
                )
            ],
        )
        monkeypatch.setattr(views, "_get_menus", lambda: [menu])

        regular_user = FakeUser(is_staff=None, is_superuser=False)
        _, regular_navigation = views._build_menu_items(
            _request(user=regular_user, query="admin"), "admin"
        )
        assert [item["id"] for item in regular_navigation] == ["nav-search"]

        superuser = FakeUser(is_staff=None, is_superuser=True)
        _, superuser_navigation = views._build_menu_items(
            _request(user=superuser, query="admin"), "admin"
        )
        assert [item["id"] for item in superuser_navigation] == ["nav-home", "nav-search"]

    def test_staff_only_menu_item_uses_legacy_is_staff_on_older_netbox(
        self, monkeypatch, plugin_settings
    ):
        menu = Menu(
            label="Admin",
            groups=[
                MenuGroup(
                    label="Admin",
                    items=[MenuItem(link="home", link_text="Admin Home", staff_only=True)],
                )
            ],
        )
        monkeypatch.setattr(views, "_get_menus", lambda: [menu])

        staff_user = FakeUser(is_staff=True, is_superuser=False)
        _, navigation = views._build_menu_items(_request(user=staff_user, query="admin"), "admin")
        assert [item["id"] for item in navigation] == ["nav-home"]

        non_staff_user = FakeUser(is_staff=False, is_superuser=False)
        _, non_staff_navigation = views._build_menu_items(
            _request(user=non_staff_user, query="admin"), "admin"
        )
        assert non_staff_navigation == []

    def test_auth_required_items_are_hidden_from_anonymous_users(
        self, monkeypatch, plugin_settings
    ):
        menu = Menu(
            label="Navigation",
            groups=[
                MenuGroup(
                    label="Navigation",
                    items=[
                        MenuItem(link="home", link_text="Dashboard Link", auth_required=True),
                        MenuItem(link="search", link_text="Public Page"),
                    ],
                )
            ],
        )
        monkeypatch.setattr(views, "_get_menus", lambda: [menu])
        anonymous = FakeUser(authenticated=False, permissions=set())

        _, navigation = views._build_menu_items(_request(user=anonymous, query="page"), "page")

        assert [item["id"] for item in navigation] == ["nav-search"]

    def test_empty_query_limits_navigation_and_actions(self, monkeypatch, plugin_settings):
        items = []
        for index in range(1, 13):
            items.append(
                MenuItem(
                    link="home",
                    link_text=f"Item {index}",
                    buttons=[
                        MenuButton(
                            link="dcim:device_add",
                            title="Add",
                            icon_class="mdi mdi-plus",
                        )
                    ],
                )
            )
        # Each item needs a unique URL id but reverse("home") is fine; use distinct links.
        for index, item in enumerate(items, start=1):
            item.link = "search" if index % 2 == 0 else "home"
        menu = Menu(label="Many", groups=[MenuGroup(label="Many", items=items)])
        monkeypatch.setattr(views, "_get_menus", lambda: [menu])

        actions, navigation = views._build_menu_items(_request(query=""), "")

        assert len(navigation) == views.DEFAULT_EMPTY_NAV_LIMIT == 10
        assert navigation[0]["id"] == "nav-home"
        # 8 button actions (DEFAULT_EMPTY_ACTIONS_LIMIT) plus the client-side action.
        assert len(actions) == views.DEFAULT_EMPTY_ACTIONS_LIMIT + 1 == 9
        assert actions[-1]["id"] == "action-toggle-theme"
        assert all(action["id"] != "action-toggle-theme" for action in actions[:-1])

    def test_query_limits_navigation_and_actions(self, monkeypatch, plugin_settings):
        items = [
            MenuItem(
                link="home",
                link_text=f"Device {index}",
                buttons=[
                    MenuButton(
                        link="dcim:device_add",
                        title="Add",
                        icon_class="mdi mdi-plus",
                    )
                ],
            )
            for index in range(1, 21)
        ]
        menu = Menu(label="Devices", groups=[MenuGroup(label="Devices", items=items)])
        monkeypatch.setattr(views, "_get_menus", lambda: [menu])

        actions, navigation = views._build_menu_items(_request(query="device"), "device")

        assert len(navigation) == views.MAX_QUERY_NAV == 15
        assert all(item["id"] == "nav-home" for item in navigation)
        assert len(actions) == views.MAX_QUERY_ACTIONS == 12

    def test_dashboard_entry_matches_search_aliases(self, monkeypatch, plugin_settings):
        monkeypatch.setattr(views, "_get_menus", lambda: [])
        for query in ("dashboard", "home", "overview", "DASH"):
            _, navigation = views._build_menu_items(_request(query=query), query)
            assert [item["id"] for item in navigation] == ["nav-home"], query
        for query in ("device", "power", "site"):
            _, navigation = views._build_menu_items(_request(query=query), query)
            assert navigation == [], query

    @pytest.mark.parametrize(
        "query",
        [
            "",
            "theme",
            "dark",
            "light",
            "mode",
            "color",
            "appearance",
            "Toggle Color Mode",
            "between",
        ],
    )
    def test_client_action_matches_title_subtitle_and_keywords(
        self, monkeypatch, plugin_settings, query
    ):
        monkeypatch.setattr(views, "_get_menus", lambda: [])

        actions, _ = views._build_menu_items(_request(query=query), query)

        assert [action["id"] for action in actions] == ["action-toggle-theme"]

    @pytest.mark.parametrize("query", ["device", "power", "xyz", "router"])
    def test_client_action_does_not_match_unrelated_queries(
        self, monkeypatch, plugin_settings, query
    ):
        monkeypatch.setattr(views, "_get_menus", lambda: [])

        actions, _ = views._build_menu_items(_request(query=query), query)

        assert actions == []

    def test_missing_optional_fields_use_fallbacks(self, monkeypatch, plugin_settings):
        class SparseItem:
            link = "dcim:site_list"
            link_text = "Sites"
            buttons = None

        class SparseMenu:
            label = "Organization"
            icon_class = ""
            groups = [MenuGroup(label="Sites", items=[SparseItem()])]

        monkeypatch.setattr(views, "_get_menus", lambda: [SparseMenu()])

        actions, navigation = views._build_menu_items(_request(query="sites"), "sites")

        assert navigation[-1] == {
            "id": "nav-dcim:site_list",
            "title": "Sites",
            "subtitle": "Organization › Sites",
            "icon": "mdi-folder-outline",
            "url": "/dcim/sites/",
            "action": "navigate",
        }
        assert actions == []

    def test_button_icon_falls_back_to_plus(self, monkeypatch, plugin_settings):
        menu = Menu(
            label="Things",
            groups=[
                MenuGroup(
                    label="Things",
                    items=[
                        MenuItem(
                            link="home",
                            link_text="Widget",
                            buttons=[
                                MenuButton(link="search", title="Add", icon_class="fa fa-plus"),
                            ],
                        )
                    ],
                )
            ],
        )
        monkeypatch.setattr(views, "_get_menus", lambda: [menu])

        actions, _ = views._build_menu_items(_request(query=""), "")

        assert actions[0]["icon"] == "mdi-plus"

    def test_menu_with_none_or_empty_collections_is_skipped(self, monkeypatch, plugin_settings):
        class EmptyMenu:
            label = "Empty"
            icon_class = None
            groups = None

        class GroupWithoutItems:
            label = "Nothing"
            items = None

        monkeypatch.setattr(
            views,
            "_get_menus",
            lambda: [EmptyMenu(), Menu(label="X", groups=[GroupWithoutItems()])],
        )

        actions, navigation = views._build_menu_items(_request(query=""), "")

        assert [item["id"] for item in navigation] == ["nav-home"]
        assert [action["id"] for action in actions] == ["action-toggle-theme"]

    def test_items_and_buttons_without_resolvable_links_are_skipped(
        self, monkeypatch, plugin_settings
    ):
        menu = Menu(
            label="Mixed",
            groups=[
                MenuGroup(
                    label="Mixed",
                    items=[
                        MenuItem(link=None, link_text="Missing Link"),
                        MenuItem(link="missing:route", link_text="Broken Link"),
                        MenuItem(
                            link="home",
                            link_text="Working",
                            buttons=[
                                MenuButton(link=None, title="Add", icon_class="mdi mdi-plus"),
                                MenuButton(
                                    link="missing:route", title="Add", icon_class="mdi mdi-plus"
                                ),
                                MenuButton(link="search", title="Add", icon_class="mdi mdi-plus"),
                            ],
                        ),
                    ],
                )
            ],
        )
        monkeypatch.setattr(views, "_get_menus", lambda: [menu])

        actions, navigation = views._build_menu_items(_request(query=""), "")

        assert [item["id"] for item in navigation] == ["nav-home", "nav-home"]
        assert [action["id"] for action in actions[:1]] == ["action-search"]
        assert actions[-1]["id"] == "action-toggle-theme"


class TestCommandPaletteView:
    def test_returns_groups_in_fixed_order(self, monkeypatch, search_backend):
        monkeypatch.setattr(views, "_get_menus", _sample_menus)
        model = make_search_model()
        search_backend.results = [
            FakeSearchResult(object=make_search_object(model, pk=1, label="edge-sw-01"))
        ]

        response = views.CommandPaletteView.as_view()(_request(query="device"))

        assert response.status_code == 200
        assert response["Content-Type"] == "application/json"
        payload = json.loads(response.content)
        assert payload["query"] == "device"
        assert [group["id"] for group in payload["groups"]] == [
            "search",
            "actions",
            "navigation",
        ]
        assert [group["label"] for group in payload["groups"]] == [
            "Search Results",
            "Quick Actions",
            "Navigation",
        ]
        by_id = {group["id"]: group["items"] for group in payload["groups"]}
        assert [item["id"] for item in by_id["search"]] == [
            "search-dcim.device-1",
            "search-view-all",
        ]
        assert [item["id"] for item in by_id["actions"]] == [
            "action-dcim:device_add",
            "action-dcim:device_import",
            "action-dcim:site_add",
        ]
        assert [item["id"] for item in by_id["navigation"]] == [
            "nav-dcim:device_list",
            "nav-dcim:site_list",
        ]

    def test_omits_empty_groups(self, monkeypatch, search_backend):
        monkeypatch.setattr(views, "_get_menus", lambda: [])

        response = views.CommandPaletteView.as_view()(_request(query="x"))

        assert response.status_code == 200
        assert json.loads(response.content) == {"query": "x", "groups": []}

    def test_empty_query_omits_empty_search_group(self, monkeypatch, search_backend):
        monkeypatch.setattr(views, "_get_menus", _sample_menus)

        response = views.CommandPaletteView.as_view()(_request(query=""))

        payload = json.loads(response.content)
        assert [group["id"] for group in payload["groups"]] == ["actions", "navigation"]

    def test_redirects_anonymous_users_to_login(self):
        request = _request(user=FakeUser(authenticated=False))

        response = views.CommandPaletteView.as_view()(request)

        assert response.status_code == 302
        assert response["Location"].startswith("/login/?")
        assert "next=" in response["Location"]

    def test_rejects_non_get_methods(self):
        request = rf.post("/plugins/command-palette/query/")
        request.user = FakeUser()

        response = views.CommandPaletteView.as_view()(request)

        assert response.status_code == 405
