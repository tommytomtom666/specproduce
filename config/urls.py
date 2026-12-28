from django.contrib.staticfiles.views import serve
from django.urls import include, path, re_path

urlpatterns = [
    path("", include("studio.urls")),
    path("api/v1/", include("studio.api")),
    re_path(r"^static/(?P<path>.*)$", serve, {"insecure": True}),  # local use without a separate web server
]
