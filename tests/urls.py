"""URLconf used by the unit tests.

Mirrors the NetBox URL names the plugin resolves through ``reverse()``.
"""

from django.http import HttpResponse
from django.urls import include, path


def _ok(request):
    return HttpResponse("ok")


dcim_patterns = [
    path("devices/", _ok, name="device_list"),
    path("devices/add/", _ok, name="device_add"),
    path("devices/import/", _ok, name="device_import"),
    path("devices/<int:pk>/", _ok, name="device"),
    path("platforms/", _ok, name="platform_list"),
    path("platforms/add/", _ok, name="platform_add"),
    path("sites/", _ok, name="site_list"),
    path("sites/add/", _ok, name="site_add"),
    path("sites/import/", _ok, name="site_import"),
    path("racks/", _ok, name="rack_list"),
]

ipam_patterns = [
    path("ip-addresses/", _ok, name="ipaddress_list"),
    path("ip-addresses/add/", _ok, name="ipaddress_add"),
    path("prefixes/", _ok, name="prefix_list"),
    path("prefixes/add/", _ok, name="prefix_add"),
]

tenancy_patterns = [
    path("tenants/", _ok, name="tenant_list"),
    path("tenants/add/", _ok, name="tenant_add"),
]

extras_patterns = [
    path("config-contexts/", _ok, name="configcontext_list"),
]

plugin_patterns = [
    path(
        "command-palette/",
        include(("netbox_command_palette.urls", "netbox_command_palette")),
    ),
]

urlpatterns = [
    path("", _ok, name="home"),
    path("search/", _ok, name="search"),
    path("dcim/", include((dcim_patterns, "dcim"), namespace="dcim")),
    path("ipam/", include((ipam_patterns, "ipam"), namespace="ipam")),
    path("tenancy/", include((tenancy_patterns, "tenancy"), namespace="tenancy")),
    path("extras/", include((extras_patterns, "extras"), namespace="extras")),
    path("plugins/", include((plugin_patterns, "plugins"))),
]
