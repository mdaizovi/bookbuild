"""Admin helpers for translator mode.

Enabled via TRANSLATOR_ADMIN_MODE in settings. When active, the default-language
fields (German source text on the main model) are hidden from the editable form
and shown read-only instead. Translators work in the translation inline, filtered
to TRANSLATOR_TARGET_LANGUAGE only.
"""

from django.conf import settings
from django.contrib import admin
from django.core.exceptions import ImproperlyConfigured
from translations.admin import TranslationInline
from translations.languages import (
    _get_default_language,
    _get_supported_language,
    _get_translation_languages,
)


def translator_mode_enabled():
    return getattr(settings, "TRANSLATOR_ADMIN_MODE", False)


def language_label(code):
    for lang_code, label in settings.LANGUAGES:
        if lang_code == code or lang_code.split("-")[0] == code.split("-")[0]:
            return label
    return code.upper()


def source_language_label():
    return language_label(_get_default_language())


def get_translator_target_language():
    if not translator_mode_enabled():
        return None

    configured = getattr(settings, "TRANSLATOR_TARGET_LANGUAGE", "") or ""
    if not configured:
        languages = _get_translation_languages()
        return languages[0] if languages else None

    target = _get_supported_language(configured)
    if target == _get_default_language():
        raise ImproperlyConfigured(
            "TRANSLATOR_TARGET_LANGUAGE must be a non-default translation language."
        )
    if target not in _get_translation_languages():
        raise ImproperlyConfigured(
            f"TRANSLATOR_TARGET_LANGUAGE '{target}' is not configured in LANGUAGES."
        )
    return target


class TranslatorTranslationInline(TranslationInline):
    extra = 1

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        target = get_translator_target_language()
        if target:
            return queryset.filter(language=target)
        return queryset

    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        target = get_translator_target_language()
        if not target:
            return formset

        label = language_label(target)
        base_form = formset.form

        class TargetLanguageTranslationForm(base_form):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.fields["language"].choices = [(target, label)]
                self.initial["language"] = target

        formset.form = TargetLanguageTranslationForm
        return formset


class TranslatorAdminMixin:
    def get_inlines(self, request, obj=None):
        inlines = super().get_inlines(request, obj)
        if not translator_mode_enabled():
            return inlines
        return [
            TranslatorTranslationInline if inline is TranslationInline else inline
            for inline in inlines
        ]

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        if not translator_mode_enabled() or fields is None:
            return fields
        translatable = set(self.model._get_translatable_fields_names())
        return [field for field in fields if field not in translatable]

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj) or [])
        if translator_mode_enabled():
            readonly.extend(
                f"source_{field_name}"
                for field_name in self.model._get_translatable_fields_names()
            )
        return readonly

    def get_fieldsets(self, request, obj=None):
        if not translator_mode_enabled():
            return super().get_fieldsets(request, obj)

        editable_fields = self.get_fields(request, obj)
        source_fields = [
            f"source_{field_name}"
            for field_name in self.model._get_translatable_fields_names()
        ]

        fieldsets = [(None, {"fields": editable_fields})]
        if source_fields:
            fieldsets.append(
                (
                    f"{source_language_label()} source (read-only)",
                    {"fields": source_fields, "classes": ("collapse",)},
                )
            )
        return fieldsets


def add_source_display_methods(admin_class, model):
    label = source_language_label()

    for field_name in model._get_translatable_fields_names():
        def make_display(name):
            @admin.display(
                description=f"{name.replace('_', ' ').title()} ({label} source)"
            )
            def display(_admin, obj):
                if obj is None:
                    return "—"
                return getattr(obj, name, "") or "—"

            return display

        setattr(admin_class, f"source_{field_name}", make_display(field_name))


def configure_translation_inline_labels():
    target = get_translator_target_language()
    if not target:
        return
    label = language_label(target)
    TranslatorTranslationInline.verbose_name = f"{label} translation"
    TranslatorTranslationInline.verbose_name_plural = f"{label} translation"


if translator_mode_enabled():
    configure_translation_inline_labels()
