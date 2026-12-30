from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from . import language_models
from .models import AIModel

admin.site.site_header = admin.site.site_title = "SpecProduce"
admin.site.index_title = "Settings"
admin.site.login_template = "studio/admin_login.html"
admin.site.unregister(Group)   # one person, no roles


def _login_context(request, _each=admin.site.each_context):
    return _each(request) | {"no_account": not get_user_model().objects.filter(is_staff=True, is_active=True).exists()}


admin.site.each_context = _login_context


@admin.register(AIModel)
class AIModelAdmin(admin.ModelAdmin):
    """One fixed row per task, only model and effort can be changed."""
    list_display = ["task", "model", "effort", "used_for"]
    list_editable = ["model", "effort"]
    list_display_links = None
    ordering = ["pk"]
    actions = None

    @admin.display(description="Used for")
    def used_for(self, row):
        return AIModel.USED_FOR.get(row.task, "")

    def get_queryset(self, request):
        language_models.ensure()
        return super().get_queryset(request)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
