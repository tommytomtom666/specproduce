from django.apps import AppConfig


class Samples(AppConfig):
    """The bundled sample projects, loaded one by one when somebody wants them. Everything else of the app works without it."""
    name = "studio.samples"
    label = "samples"
