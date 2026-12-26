"""Keyboard-driven command palette data endpoint for NetBox.

Dynamically derives navigation entries and quick actions (Add / Import) from
NetBox's native navigation menu registry (``MENUS`` on NetBox <= 4.4,
``get_menus()`` on NetBox >= 4.5) and combines them with live results from
NetBox's ``search_backend``.
"""

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.urls import NoReverseMatch, reverse
from django.views import View

try:
    from netbox.navigation.menu import MENUS as _STATIC_MENUS
except ImportError:  # NetBox >= 4.5
    _STATIC_MENUS = None
from netbox.search.backends import search_backend

DEFAULT_EMPTY_ACTIONS_LIMIT = 8
DEFAULT_EMPTY_NAV_LIMIT = 10
MAX_QUERY_ACTIONS = 12
MAX_QUERY_NAV = 15

CLIENT_ACTIONS = (
    {
        "id": "action-toggle-theme",
        "title": "Toggle Color Mode",
        "subtitle": "Switch between light and dark theme",
        "icon": "mdi-theme-light-dark",
        "url": "",
        "action": "toggle-theme",
        "keywords": ("theme", "dark", "light", "mode", "color", "appearance"),
    },
)


def _get_menus():
    if _STATIC_MENUS is not None:
        return _STATIC_MENUS
    from netbox.navigation.menu import get_menus

    return get_menus()


def _matches(query, *values):
    if not query:
        return True
    haystack = " ".join(str(v) for v in values if v not in (None, "")).casefold()
    return all(token in haystack for token in query.casefold().split())


def _safe_reverse(url_name):
    if not url_name:
        return ""
    try:
        return reverse(url_name)
    except NoReverseMatch:
        return ""


def _extract_mdi_icon(icon_class, fallback="mdi-chevron-right"):
    if not icon_class:
        return fallback
    for token in str(icon_class).split():
        if token.startswith("mdi-"):
            return token
    return fallback


def _has_permissions(user, permissions, staff_only=False):
    if staff_only and not (
        getattr(user, "is_staff", False) or getattr(user, "is_superuser", False)
    ):
        return False
    if not permissions:
        return True
    return user.has_perms(permissions)


def _build_menu_items(request, query):
    """Derive Navigation items and Quick Actions from NetBox's navigation menus."""
    user = request.user
    nav_items = []
    action_items = []

    nav_limit = MAX_QUERY_NAV if query else DEFAULT_EMPTY_NAV_LIMIT
    action_limit = MAX_QUERY_ACTIONS if query else DEFAULT_EMPTY_ACTIONS_LIMIT

    # Always include Dashboard at the top of Navigation when matching
    home_url = _safe_reverse("home")
    if home_url and _matches(query, "Dashboard", "Home", "Overview"):
        nav_items.append(
            {
                "id": "nav-home",
                "title": "Dashboard",
                "subtitle": "NetBox Home",
                "icon": "mdi-view-dashboard-outline",
                "url": home_url,
                "action": "navigate",
            }
        )

    for menu in _get_menus():
        menu_label = str(getattr(menu, "label", "") or "")
        menu_icon = _extract_mdi_icon(
            getattr(menu, "icon_class", ""), fallback="mdi-folder-outline"
        )

        for group in getattr(menu, "groups", ()) or ():
            group_label = str(getattr(group, "label", "") or "")
            section_subtitle = (
                f"{menu_label} \u203a {group_label}"
                if group_label and group_label != menu_label
                else menu_label
            )

            for item in getattr(group, "items", ()) or ():
                if getattr(item, "auth_required", False) and not user.is_authenticated:
                    continue
                if not _has_permissions(
                    user, getattr(item, "permissions", None), getattr(item, "staff_only", False)
                ):
                    continue

                link_text = str(getattr(item, "link_text", "") or "")
                link_name = getattr(item, "link", None)

                # Navigation entry
                if len(nav_items) < nav_limit and _matches(
                    query, link_text, menu_label, group_label
                ):
                    url = _safe_reverse(link_name)
                    if url:
                        nav_items.append(
                            {
                                "id": f"nav-{link_name}",
                                "title": link_text,
                                "subtitle": section_subtitle,
                                "icon": menu_icon,
                                "url": url,
                                "action": "navigate",
                            }
                        )

                # Quick Action entries from MenuItemButtons (e.g. Add, Import)
                for button in getattr(item, "buttons", ()) or ():
                    if len(action_items) >= action_limit:
                        break
                    if not _has_permissions(
                        user,
                        getattr(button, "permissions", None),
                        getattr(item, "staff_only", False),
                    ):
                        continue
                    btn_title = str(getattr(button, "title", "") or "")
                    action_title = f"{btn_title} {link_text}".strip()
                    # Only include "Add" buttons when query is empty to keep default list focused
                    if not query and btn_title.casefold() != "add":
                        continue
                    if not _matches(
                        query,
                        action_title,
                        btn_title,
                        link_text,
                        menu_label,
                        group_label,
                        "new",
                        "create",
                    ):
                        continue
                    btn_link = getattr(button, "link", None)
                    btn_url = _safe_reverse(btn_link)
                    if not btn_url:
                        continue
                    action_items.append(
                        {
                            "id": f"action-{btn_link}",
                            "title": action_title,
                            "subtitle": section_subtitle,
                            "icon": _extract_mdi_icon(
                                getattr(button, "icon_class", ""), fallback="mdi-plus"
                            ),
                            "url": btn_url,
                            "action": "navigate",
                        }
                    )

    # Append client-side actions (e.g. Toggle Color Mode)
    for spec in CLIENT_ACTIONS:
        if _matches(query, spec["title"], spec["subtitle"], *spec["keywords"]):
            action_items.append(
                {
                    "id": spec["id"],
                    "title": spec["title"],
                    "subtitle": spec["subtitle"],
                    "icon": spec["icon"],
                    "url": spec["url"],
                    "action": spec["action"],
                }
            )

    return action_items, nav_items


def _build_search_items(request, query):
    if len(query) < 2:
        return []

    plugin_cfg = settings.PLUGINS_CONFIG.get("netbox_command_palette", {})
    max_total = int(plugin_cfg.get("max_search_results", 15))
    max_per_model = int(plugin_cfg.get("max_search_items_per_model", 5))

    items = []
    counts_by_model = {}
    try:
        results = search_backend.search(query, user=request.user)
    except Exception:
        results = []

    for result in results:
        if len(items) >= max_total:
            break
        obj = getattr(result, "object", None)
        if obj is None:
            continue
        model = obj.__class__
        model_key = f"{model._meta.app_label}.{model._meta.model_name}"
        if counts_by_model.get(model_key, 0) >= max_per_model:
            continue
        try:
            url = obj.get_absolute_url()
        except Exception:
            continue
        counts_by_model[model_key] = counts_by_model.get(model_key, 0) + 1
        items.append(
            {
                "id": f"search-{model_key}-{obj.pk}",
                "title": str(obj),
                "subtitle": str(model._meta.verbose_name).title(),
                "icon": "mdi-magnify",
                "url": url,
                "action": "navigate",
            }
        )

    search_url = _safe_reverse("search")
    if search_url:
        items.append(
            {
                "id": "search-view-all",
                "title": f"View all search results for '{query}'",
                "subtitle": "NetBox global search",
                "icon": "mdi-magnify",
                "url": f"{search_url}?{urlencode({'q': query})}",
                "action": "navigate",
            }
        )
    return items


class CommandPaletteView(LoginRequiredMixin, View):
    http_method_names = ["get"]

    def get(self, request, *args, **kwargs):
        query = request.GET.get("q", "").strip()
        groups = []

        search_items = _build_search_items(request, query)
        if search_items:
            groups.append({"id": "search", "label": "Search Results", "items": search_items})

        actions, navigation = _build_menu_items(request, query)
        if actions:
            groups.append({"id": "actions", "label": "Quick Actions", "items": actions})

        if navigation:
            groups.append({"id": "navigation", "label": "Navigation", "items": navigation})

        return JsonResponse({"query": query, "groups": groups})
