from django.contrib import admin

from .models import Job


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    """Only for looking: what waits, runs or went wrong."""
    list_display = ["task", "key", "queue", "state", "created", "started", "finished"]
    list_filter = ["state", "queue", "task"]
    ordering = ["-pk"]
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
