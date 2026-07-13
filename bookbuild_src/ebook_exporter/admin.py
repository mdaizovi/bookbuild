from django.contrib import admin
from django_admin_listfilter_dropdown.filters import (
    DropdownFilter,
    RelatedDropdownFilter,
    ChoiceDropdownFilter,
)
from translations.admin import TranslatableAdmin, TranslationInline

from ordered_model.admin import OrderedModelAdmin

from .models import (
    Author,
    Book,
    Chapter,
    Image,
    StaticFile,
    Section,
    Subsection,
    FooterDetail,
)
from .translator_admin import (
    TranslatorAdminMixin,
    add_source_display_methods,
    translator_mode_enabled,
)


# ===============================================================================
class BookAdmin(TranslatorAdminMixin, TranslatableAdmin):
    fields = (
        "title",
        ("book_type", "subject", "language"),
        "isbn",
        "cover",
        "files",
        "author",
        "description",
    )
    list_display = ("title", "book_type", "saved_at")
    inlines = [TranslationInline]


# ===============================================================================
class ImageAdmin(admin.ModelAdmin):

    list_display = ("image_tag",)
    search_fields = ("caption",)
    list_filter = ("needsCitation",)
    fields = (("caption"), "img", "image_tag")
    readonly_fields = ["image_tag"]


# ===============================================================================
class ChapterAdmin(TranslatorAdminMixin, TranslatableAdmin):
    readonly_fields = ["chapter_url", "img_url", "map_img_url"]
    list_display = ("book", "title", "playOrder", "chapter_type", "publish", "saved_at")
    list_filter = (("book", RelatedDropdownFilter),)
    inlines = [TranslationInline]


# ===============================================================================
class SectionAdmin(TranslatorAdminMixin, TranslatableAdmin):
    readonly_fields = ["img_url"]
    list_display = ("title", "chapter", "publish", "saved_at")
    list_filter = (("chapter", RelatedDropdownFilter),)
    inlines = [TranslationInline]


# ===============================================================================
class FooterDetailInline(admin.TabularInline):
    model = FooterDetail
    extra = 1


# ===============================================================================
class SubsectionAdmin(TranslatorAdminMixin, TranslatableAdmin):
    readonly_fields = ["img_url"]
    search_fields = ("title", "priority")
    list_display = ("title", "section", "priority", "order", "publish", "saved_at")
    list_filter = (
        ("section", RelatedDropdownFilter),
        ("section__chapter", RelatedDropdownFilter),
    )
    inlines = [FooterDetailInline, TranslationInline]


# ===============================================================================

if translator_mode_enabled():
    add_source_display_methods(BookAdmin, Book)
    add_source_display_methods(ChapterAdmin, Chapter)
    add_source_display_methods(SectionAdmin, Section)
    add_source_display_methods(SubsectionAdmin, Subsection)

admin.site.register(Author)
admin.site.register(Book, BookAdmin)
admin.site.register(Chapter, ChapterAdmin)
admin.site.register(Section, SectionAdmin)
admin.site.register(Subsection, SubsectionAdmin)
admin.site.register(StaticFile)
