from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from .ai import language_models
from .models import AIModel

admin.site.site_header = admin.site.site_title = "SpecProduce"
admin.site.index_title = "Settings"
admin.site.login_template = "studio/admin_login.html"
admin.site.unregister(Group)   # one person, no roles


def _login_context(request, _each=admin.site.each_context):
    return _each(request) | {"no_account": not get_user_model().objects.filter(is_staff=True, is_active=True).exists()}


admin.site.each_context = _login_context


class AIModelForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        if data.get("model") and data.get("effort"):
            data["model"] = data["model"].strip()
            language_models.check(self.instance.task, data["model"], data["effort"])
        return data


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

    def get_changelist_form(self, request, **kwargs):
        return super().get_changelist_form(request, form=AIModelForm, **kwargs)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
