from django.urls import path

from . import views as v

urlpatterns = [
    path("samples", v.samples, name="samples"),
    path("samples/state", v.state, name="samples_state"),
    path("samples/load/<str:key>", v.load, name="sample_load"),
]
