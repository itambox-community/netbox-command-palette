from django.urls import path

from .views import CommandPaletteView

app_name = "netbox_command_palette"

urlpatterns = [
    path("query/", CommandPaletteView.as_view(), name="query"),
]
