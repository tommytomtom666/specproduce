from django.apps import AppConfig


class StudioConfig(AppConfig):
    name = "studio"

    def ready(self):
        """Plugs the modules together. Whoever wants another implementation registers it here."""
        from .electronics import controls
        from .engine import execution
        if controls not in execution.EXTENSIONS:
            execution.EXTENSIONS.append(controls)
