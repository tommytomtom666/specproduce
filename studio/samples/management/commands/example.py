from django.core.management.base import BaseCommand, CommandError

from studio.samples import loading


class Command(BaseCommand):
    help = "Loads bundled samples here and now, the same as the page Examples does in the background. Without a name it lists them."

    def add_arguments(self, parser):
        parser.add_argument("names", nargs="*", metavar="name", help="Such as 3_ventilation_unit")
        parser.add_argument("--all", action="store_true", help="All except the two that take longest")

    def handle(self, *args, names, all, **kw):
        known = loading.catalogue()
        if all:
            names = [k for k, s in known.items() if not (s.folder / "ON_REQUEST").exists()]
        if not names:
            for x in loading.listing():
                self.stdout.write(f"{x['s'].key:25} {x['state']:10} about {x['minutes']} min  {x['s'].title}")
            return
        if unknown := set(names) - set(known):
            raise CommandError(f"There is no example {', '.join(sorted(unknown))}")
        for k in names:
            try:
                loading.load(k, self._say)
            except loading.NotLoaded as e:
                raise CommandError(f"{known[k].title}: {e}") from e

    def _say(self, text):
        self.stdout.write(text)
        self.stdout.flush()
