from django.contrib import admin
from django.contrib.staticfiles.views import serve
from django.urls import include, path, re_path
from django.views.i18n import JavaScriptCatalog, set_language

urlpatterns = [
    path("admin/", admin.site.urls),
    path("language", set_language, name="set_language"),
    path("wording.js", JavaScriptCatalog.as_view(domain="page"), name="wording"),
    path("", include("studio.urls")),
    path("api/v1/", include("studio.web.api")),
    re_path(r"^static/(?P<path>.*)$", serve, {"insecure": True}),  # local use without a separate web server
]
