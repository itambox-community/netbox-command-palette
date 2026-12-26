"""Factories for NetBox navigation, search and user test doubles."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MenuButton:
    link: str
    title: str
    icon_class: str = "mdi mdi-plus-thick"
    permissions: Iterable[str] | None = ()
    color: str | None = None


@dataclass
class MenuItem:
    link: str
    link_text: str
    permissions: Iterable[str] | None = ()
    auth_required: bool = False
    staff_only: bool = False
    buttons: Iterable[MenuButton] = field(default_factory=tuple)


@dataclass
class MenuGroup:
    label: str
    items: Iterable[MenuItem] = field(default_factory=tuple)


@dataclass
class Menu:
    label: str
    icon_class: str = "mdi mdi-view-grid"
    groups: Iterable[MenuGroup] = field(default_factory=tuple)


class FakeUser:
    """Minimal user object supporting both pre-4.5 and 4.5+ NetBox shapes.

    Pass ``is_staff=None`` to model NetBox 4.5+, where the ``is_staff``
    attribute no longer exists on the user model.
    """

    def __init__(
        self,
        *,
        authenticated: bool = True,
        permissions: Iterable[str] = (),
        is_staff: bool | None = False,
        is_superuser: bool = False,
        has_perms_result: bool | None = None,
    ) -> None:
        self.is_authenticated = authenticated
        self._permissions = set(permissions)
        self._has_perms_result = has_perms_result
        self.permission_checks: list[list[str]] = []
        if is_staff is not None:
            self.is_staff = is_staff
        self.is_superuser = is_superuser

    def has_perms(self, perms):
        checked = list(perms)
        self.permission_checks.append(checked)
        if self._has_perms_result is not None:
            return self._has_perms_result
        return all(perm in self._permissions for perm in checked)


class _SearchObjectBase:
    _meta: Any = None
    pk: Any
    _label: str
    _url: str | None
    _url_error: BaseException | None

    def __init__(self, pk=1, label="object", url=None, url_error=None) -> None:
        self.pk = pk
        self._label = label
        self._url = url
        self._url_error = url_error

    def __str__(self) -> str:
        return self._label

    def get_absolute_url(self) -> str:
        if self._url_error is not None:
            raise self._url_error
        if self._url is not None:
            return self._url
        return f"/objects/{self.pk}/"


def make_search_model(
    *,
    app_label: str = "dcim",
    model_name: str = "device",
    verbose_name: str = "device",
):
    """Return a searchable model class with NetBox-style ``_meta`` metadata."""
    meta = type(
        "Meta",
        (),
        {
            "app_label": app_label,
            "model_name": model_name,
            "verbose_name": verbose_name,
        },
    )
    return type(
        f"Stub{app_label.title()}{model_name.title()}",
        (_SearchObjectBase,),
        {"_meta": meta},
    )


def make_search_object(
    model=None,
    *,
    pk=1,
    label="object",
    url=None,
    url_error=None,
):
    if model is None:
        model = make_search_model()
    return model(pk=pk, label=label, url=url, url_error=url_error)


@dataclass
class FakeSearchResult:
    object: Any = None
