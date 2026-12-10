from django.contrib import admin

from .models import Flashcard


@admin.register(Flashcard)
class FlashcardAdmin(admin.ModelAdmin):
    """Read only: where Diogo finds reported cards to fix the course (D-048)."""

    list_display = ["label", "front", "state", "reported_at", "report_note", "subtopic"]
    list_filter = ["state", ("reported_at", admin.EmptyFieldListFilter)]
    search_fields = ["front", "back", "report_note"]
    list_select_related = ["subtopic"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
