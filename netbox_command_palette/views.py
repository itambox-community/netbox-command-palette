"""Keyboard-driven command palette data endpoint for NetBox."""

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.urls import NoReverseMatch, reverse
from django.views import View
from netbox.search.backends import search_backend

QUICK_ACTION_SPECS = (
    {
        "id": "action-new-device",
        "title": "New Device",
        "subtitle": "Create a new device",
        "icon": "mdi-server-plus",
        "url_name": "dcim:device_add",
        "permission": "dcim.add_device",
        "action": "navigate",
        "keywords": ("create", "add", "new", "device", "hardware", "switch", "router", "server"),
    },
    {
        "id": "action-new-vm",
        "title": "New Virtual Machine",
        "subtitle": "Create a new virtual machine",
        "icon": "mdi-monitor-multiple",
        "url_name": "virtualization:virtualmachine_add",
        "permission": "virtualization.add_virtualmachine",
        "action": "navigate",
        "keywords": ("create", "add", "new", "vm", "virtual machine"),
    },
    {
        "id": "action-new-ip",
        "title": "New IP Address",
        "subtitle": "Create a new IP address",
        "icon": "mdi-ip-network-outline",
        "url_name": "ipam:ipaddress_add",
        "permission": "ipam.add_ipaddress",
        "action": "navigate",
        "keywords": ("create", "add", "new", "ip", "address", "ipam"),
    },
    {
        "id": "action-new-prefix",
        "title": "New Prefix",
        "subtitle": "Create a new IP prefix / subnet",
        "icon": "mdi-sitemap-outline",
        "url_name": "ipam:prefix_add",
        "permission": "ipam.add_prefix",
        "action": "navigate",
        "keywords": ("create", "add", "new", "prefix", "subnet", "cidr", "ipam"),
    },
    {
        "id": "action-new-site",
        "title": "New Site",
        "subtitle": "Create a new site",
        "icon": "mdi-map-marker-plus-outline",
        "url_name": "dcim:site_add",
        "permission": "dcim.add_site",
        "action": "navigate",
        "keywords": ("create", "add", "new", "site", "location", "datacenter"),
    },
    {
        "id": "action-new-rack",
        "title": "New Rack",
        "subtitle": "Create a new rack",
        "icon": "mdi-server-network",
        "url_name": "dcim:rack_add",
        "permission": "dcim.add_rack",
        "action": "navigate",
        "keywords": ("create", "add", "new", "rack", "cabinet"),
    },
    {
        "id": "action-new-cable",
        "title": "New Cable",
        "subtitle": "Connect two endpoints with a cable",
        "icon": "mdi-cable-data",
        "url_name": "dcim:cable_add",
        "permission": "dcim.add_cable",
        "action": "navigate",
        "keywords": ("create", "add", "new", "cable", "patch", "connect"),
    },
    {
        "id": "action-new-tenant",
        "title": "New Tenant",
        "subtitle": "Create a new tenant",
        "icon": "mdi-domain-plus",
        "url_name": "tenancy:tenant_add",
        "permission": "tenancy.add_tenant",
        "action": "navigate",
        "keywords": ("create", "add", "new", "tenant", "customer", "org"),
    },
    {
        "id": "action-toggle-theme",
        "title": "Toggle Color Mode",
        "subtitle": "Switch between light and dark theme",
        "icon": "mdi-theme-light-dark",
        "url_name": None,
        "permission": None,
        "action": "toggle-theme",
        "keywords": ("theme", "dark", "light", "mode", "color", "appearance"),
    },
)

NAVIGATION_SPECS = (
    {
        "id": "nav-home",
        "title": "Dashboard",
        "subtitle": "Go to the NetBox home dashboard",
        "icon": "mdi-view-dashboard-outline",
        "url_name": "home",
        "permission": None,
        "keywords": ("home", "dashboard", "overview"),
    },
    {
        "id": "nav-devices",
        "title": "Devices",
        "subtitle": "Browse devices",
        "icon": "mdi-server",
        "url_name": "dcim:device_list",
        "permission": "dcim.view_device",
        "keywords": ("devices", "device", "hardware", "dcim"),
    },
    {
        "id": "nav-vms",
        "title": "Virtual Machines",
        "subtitle": "Browse virtual machines",
        "icon": "mdi-monitor",
        "url_name": "virtualization:virtualmachine_list",
        "permission": "virtualization.view_virtualmachine",
        "keywords": ("vm", "vms", "virtual machines", "virtualization"),
    },
    {
        "id": "nav-ip-addresses",
        "title": "IP Addresses",
        "subtitle": "Browse IP addresses",
        "icon": "mdi-ip-network",
        "url_name": "ipam:ipaddress_list",
        "permission": "ipam.view_ipaddress",
        "keywords": ("ip", "ips", "addresses", "ipam"),
    },
    {
        "id": "nav-prefixes",
        "title": "Prefixes",
        "subtitle": "Browse IP prefixes and subnets",
        "icon": "mdi-sitemap",
        "url_name": "ipam:prefix_list",
        "permission": "ipam.view_prefix",
        "keywords": ("prefix", "prefixes", "subnets", "cidr", "ipam"),
    },
    {
        "id": "nav-vlans",
        "title": "VLANs",
        "subtitle": "Browse VLANs",
        "icon": "mdi-lan",
        "url_name": "ipam:vlan_list",
        "permission": "ipam.view_vlan",
        "keywords": ("vlan", "vlans", "network", "ipam"),
    },
    {
        "id": "nav-sites",
        "title": "Sites",
        "subtitle": "Browse sites",
        "icon": "mdi-map-marker-outline",
        "url_name": "dcim:site_list",
        "permission": "dcim.view_site",
        "keywords": ("site", "sites", "locations", "datacenter"),
    },
    {
        "id": "nav-racks",
        "title": "Racks",
        "subtitle": "Browse racks",
        "icon": "mdi-server-network",
        "url_name": "dcim:rack_list",
        "permission": "dcim.view_rack",
        "keywords": ("rack", "racks", "cabinets"),
    },
    {
        "id": "nav-tenants",
        "title": "Tenants",
        "subtitle": "Browse tenants",
        "icon": "mdi-domain",
        "url_name": "tenancy:tenant_list",
        "permission": "tenancy.view_tenant",
        "keywords": ("tenant", "tenants", "customers"),
    },
    {
        "id": "nav-changelog",
        "title": "Change Log",
        "subtitle": "View object change history",
        "icon": "mdi-history",
        "url_name": "core:objectchange_list",
        "permission": "core.view_objectchange",
        "keywords": ("changelog", "changes", "history", "audit"),
    },
)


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


def _build_spec_items(request, specs, query):
    user = request.user
    items = []
    for spec in specs:
        perm = spec.get("permission")
        if perm and not user.has_perm(perm):
            continue
        title = spec["title"]
        subtitle = spec["subtitle"]
        if not _matches(query, title, subtitle, *spec.get("keywords", ())):
            continue
        url = _safe_reverse(spec.get("url_name"))
        if spec.get("url_name") and not url:
            continue
        items.append(
            {
                "id": spec["id"],
                "title": title,
                "subtitle": subtitle,
                "icon": spec["icon"],
                "url": url,
                "action": spec.get("action", "navigate"),
            }
        )
    return items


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

        actions = _build_spec_items(request, QUICK_ACTION_SPECS, query)
        if actions:
            groups.append({"id": "actions", "label": "Quick Actions", "items": actions})

        navigation = _build_spec_items(request, NAVIGATION_SPECS, query)
        if navigation:
            groups.append({"id": "navigation", "label": "Navigation", "items": navigation})

        return JsonResponse({"query": query, "groups": groups})
