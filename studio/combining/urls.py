from django.urls import path

from . import views as v

urlpatterns = [
    path("combinations", v.combinations, name="combinations"),
    path("combinations/types", v.types, name="connection_types"),
    path("combination/<int:pk>/", v.combination, name="combination"),
    path("combination/<int:pk>/values", v.values, name="combination_values"),
    path("combination/<int:pk>/preview", v.preview, name="combination_preview"),
    path("combination/<int:pk>/preview/<slug:key>/<str:name>", v.preview_file, name="combination_preview_file"),
    path("combination/<int:pk>/attach", v.attach, name="combination_attach"),
    path("combination/<int:pk>/member/<int:number>/<slug:what>", v.member, name="combination_member"),
    path("combination/<int:pk>/build", v.build, name="combination_build"),
    path("combination/<int:pk>/state", v.state, name="combination_state"),
    path("combination/<int:pk>/file/<str:name>", v.file, name="combination_file"),
    path("combination/<int:pk>/package", v.package, name="combination_package"),
    path("combination/<int:pk>/delete", v.delete, name="combination_delete"),
    path("project/<int:pk>/connections", v.connections, name="project_connections"),
    path("design/<int:pk>/attached", v.slot, name="attached"),
    path("design/<int:pk>/connections/store", v.connection_store, name="connection_store"),
    path("design/<int:pk>/connections/delete", v.connection_delete, name="connection_delete"),
    path("design/<int:pk>/connections.yaml", v.connections_file, name="connections_file"),
]
