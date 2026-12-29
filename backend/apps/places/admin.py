"""Admin registration for places: staff add missing towns and names here."""

from __future__ import annotations

from typing import Any

from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.common.timezones import timezone_choices
from apps.places.models import Country, Place, PlaceName, Region
from apps.places.names import normalize_place_name


class PlaceNameForm(forms.ModelForm):
    """Refuse a name that could never match or that the list already has."""

    class Meta:
        model = PlaceName
        fields = ("name",)

    def clean_name(self) -> str:
        """Check the name as lookups will see it."""

        name = self.cleaned_data["name"].strip()
        if not normalize_place_name(name):
            raise ValidationError("Use at least one letter or digit.")
        return name


class PlaceNameFormSet(forms.BaseInlineFormSet):
    """Refuse two names that compare as equal."""

    def clean(self) -> None:
        """Compare the keys, because the database constraint uses them."""

        super().clean()
        seen: set[str] = set()
        for form in self.forms:
            name = getattr(form, "cleaned_data", {}).get("name")
            if not name or form.cleaned_data.get("DELETE"):
                continue
            key = normalize_place_name(name)
            if key in seen:
                raise ValidationError(f"“{name}” is listed twice.")
            seen.add(key)


class CustomNameInline(admin.TabularInline):
    """The names that staff added."""

    model = PlaceName
    form = PlaceNameForm
    formset = PlaceNameFormSet
    extra = 1
    verbose_name = "name added by staff"
    verbose_name_plural = "names added by staff"

    def get_queryset(self, request: HttpRequest) -> QuerySet[PlaceName]:
        """Leave out names from GeoNames and the standard name."""

        return super().get_queryset(request).filter(is_custom=True, is_standard=False)


class OtherNamesMixin:
    """Show the names that came with the list, which staff cannot change."""

    @admin.display(description="Names from GeoNames")
    def listed_names(self, obj: Country | Place) -> str:
        """Return the loaded names on one line."""

        names = obj.names.filter(is_custom=False)
        return ", ".join(names.values_list("name", flat=True)) or "-"


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    """Regions come from the committed list, so staff can only read them."""

    list_display = ("name", "code", "parent")
    list_select_related = ("parent",)
    search_fields = ("name", "code")

    def has_add_permission(self, request: HttpRequest) -> bool:
        """The list already covers the whole world."""

        return False

    def has_change_permission(
        self, request: HttpRequest, obj: Region | None = None
    ) -> bool:
        """The next load would undo a change."""

        return False

    def has_delete_permission(
        self, request: HttpRequest, obj: Region | None = None
    ) -> bool:
        """Countries and quizzes use their region."""

        return False


@admin.register(Country)
class CountryAdmin(OtherNamesMixin, admin.ModelAdmin):
    """Countries come from GeoNames; staff can only add names."""

    list_display = ("name", "code", "code3", "region")
    list_select_related = ("region",)
    search_fields = ("name", "code", "code3")
    readonly_fields = ("name", "code", "code3", "region", "listed_names")
    inlines = (CustomNameInline,)

    def has_add_permission(self, request: HttpRequest) -> bool:
        """The list already has every country."""

        return False

    def has_delete_permission(
        self, request: HttpRequest, obj: Country | None = None
    ) -> bool:
        """Places depend on their country."""

        return False


@admin.register(Place)
class PlaceAdmin(OtherNamesMixin, admin.ModelAdmin):
    """Staff can add places, hide any place, and edit the ones they added."""

    list_display = ("name", "region", "country", "population", "is_active", "is_ours")
    list_filter = ("is_active", ("geoname_id", admin.EmptyFieldListFilter))
    search_fields = ("name", "=names__key")
    list_select_related = ("country",)
    autocomplete_fields = ("country",)
    ordering = ("-population", "name")
    inlines = (CustomNameInline,)

    @admin.display(boolean=True, description="Added by staff")
    def is_ours(self, obj: Place) -> bool:
        """Tell staff places from loaded ones."""

        return obj.geoname_id is None

    def get_fields(self, request: HttpRequest, obj: Place | None = None) -> list[str]:
        """Show the loaded names only where there are any."""

        fields = ["name", "region", "country", "timezone", "population", "is_active"]
        if obj is not None and obj.geoname_id is not None:
            fields += ["latitude", "longitude", "geoname_id", "listed_names"]
        return fields

    def get_readonly_fields(
        self, request: HttpRequest, obj: Place | None = None
    ) -> tuple[str, ...]:
        """A newer list would undo changes to a loaded place, so refuse them."""

        if obj is not None and obj.geoname_id is not None:
            return (
                "name",
                "region",
                "country",
                "timezone",
                "population",
                "latitude",
                "longitude",
                "geoname_id",
                "listed_names",
            )
        return ()

    def get_form(
        self,
        request: HttpRequest,
        obj: Place | None = None,
        change: bool = False,
        **kwargs: Any,
    ) -> type[forms.ModelForm]:
        """Refuse a name that no search could match, and ask for the time zone."""

        form = super().get_form(request, obj, change=change, **kwargs)

        def clean_name(self: forms.ModelForm) -> str:
            name = self.cleaned_data["name"].strip()
            if not normalize_place_name(name):
                raise ValidationError("Use at least one letter or digit.")
            return name

        if "name" in form.base_fields:
            form.clean_name = clean_name  # type: ignore[attr-defined]
        if "timezone" in form.base_fields:
            form.base_fields["timezone"] = forms.ChoiceField(
                choices=[("", "---------"), *timezone_choices()],
                help_text=form.base_fields["timezone"].help_text,
            )
        return form

    def save_model(
        self, request: HttpRequest, obj: Place, form: Any, change: bool
    ) -> None:
        """Give a staff place its standard name, so searches can find it."""

        super().save_model(request, obj, form, change)
        if obj.geoname_id is not None:
            return
        key = normalize_place_name(obj.name)
        custom_names = PlaceName.objects.filter(place=obj, is_custom=True)
        custom_names.filter(is_standard=True).exclude(key=key).delete()
        PlaceName.objects.update_or_create(
            place=obj,
            key=key,
            is_custom=True,
            defaults={"name": obj.name, "is_standard": True},
        )
