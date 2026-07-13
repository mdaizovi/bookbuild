from django.apps import apps
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandError

from translations.languages import _get_default_language, _get_translation_languages
from translations.languages import _get_supported_language
from translations.models import Translatable, Translation

# python manage.py copy_translations --language de
# python manage.py copy_translations --language de --book 1
# python manage.py copy_translations --language de --dry-run


BOOK_SCOPE_FILTERS = {
    "Book": lambda book_id: {"pk": book_id},
    "Chapter": lambda book_id: {"book_id": book_id},
    "Section": lambda book_id: {"chapter__book_id": book_id},
    "Subsection": lambda book_id: {"section__chapter__book_id": book_id},
    "FooterDetail": lambda book_id: {
        "subsection__section__chapter__book_id": book_id
    },
}


class Command(BaseCommand):
    help = (
        "Copy current translatable field values into Translation records "
        "for a secondary language (e.g. store German source text under 'de')."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--language",
            type=str,
            required=True,
            help="Secondary language code to store copied text under (e.g. de)",
        )
        parser.add_argument(
            "--book",
            type=int,
            help="Optional book ID; limits copying to that book's content",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show what would be copied without writing to the database",
        )

    def handle(self, *args, **options):
        language = _get_supported_language(options["language"])
        default_language = _get_default_language()
        if language == default_language:
            secondary = ", ".join(_get_translation_languages())
            raise CommandError(
                f"'{language}' is the default language ({settings.LANGUAGE_CODE}). "
                f"Choose a secondary language: {secondary or '(none configured)'}"
            )

        book_id = options.get("book")
        dry_run = options["dry_run"]
        models = self._get_translatable_models()

        created = 0
        updated = 0
        skipped = 0

        for model in models:
            queryset = self._get_queryset(model, book_id)
            content_type = ContentType.objects.get_for_model(model)
            field_names = model._get_translatable_fields_names()

            for obj in queryset.iterator():
                for field_name in field_names:
                    text = getattr(obj, field_name) or ""
                    if not text.strip():
                        skipped += 1
                        continue

                    label = f"{model.__name__} #{obj.pk} {field_name}"
                    if dry_run:
                        preview = text.replace("\r\n", " ").replace("\n", " ")
                        if len(preview) > 80:
                            preview = preview[:77] + "..."
                        self.stdout.write(f"  [{language}] {label}: {preview}")
                        continue

                    _, was_created = Translation.objects.update_or_create(
                        content_type=content_type,
                        object_id=str(obj.pk),
                        field=field_name,
                        language=language,
                        defaults={"text": text},
                    )
                    if was_created:
                        created += 1
                    else:
                        updated += 1

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"Dry run complete for language '{language}'. No changes written."
                )
            )
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Copied translations to '{language}': "
                f"{created} created, {updated} updated, {skipped} empty fields skipped."
            )
        )

    def _get_translatable_models(self):
        return [
            model
            for model in apps.get_models()
            if issubclass(model, Translatable)
            and not model._meta.abstract
            and model._meta.app_label == "ebook_exporter"
        ]

    def _get_queryset(self, model, book_id):
        queryset = model.objects.all()
        if book_id is None:
            return queryset

        scope_filter = BOOK_SCOPE_FILTERS.get(model.__name__)
        if scope_filter is None:
            raise CommandError(
                f"Cannot scope {model.__name__} to a book; omit --book or extend "
                "BOOK_SCOPE_FILTERS in copy_translations.py."
            )
        return queryset.filter(**scope_filter(book_id))
