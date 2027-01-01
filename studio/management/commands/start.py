import getpass
import os
import sys
import threading
import webbrowser

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

from studio.ai import agents, language_models
from studio.combining import assembly
from studio.engine import execution
from studio.pipeline import workflow
from studio.production import production
from studio.samples import loading
from studio.web import api


def only_interface(app):
    """The interface has no login and executes code, so it must never appear on the network."""
    def g(environ, start_response):
        if not environ.get("PATH_INFO", "").startswith("/api/v1/"):
            start_response("404 Not Found", [("Content-Type", "text/plain")])
            return [b"Not Found"]
        return app(environ, start_response)
    return g


class Command(BaseCommand):
    help = "Sets up the database and starts the server on this machine."

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=8000)
        parser.add_argument("--without-browser", action="store_true")
        parser.add_argument("--in-container", action="store_true",
                            help="for Docker only: listens on all addresses of the container, compose.yaml limits the port to this machine")
        parser.add_argument("--terminal", metavar="ADDRESS:PORT", help="additionally opens only the interface (/api/v1/) at this network address")

    def handle(self, *args, port, without_browser, in_container=False, terminal=None, **kw):
        call_command("migrate", verbosity=0)
        language_models.ensure()
        workflow.clean_up()
        assembly.clean_up()
        loading.catch_up()   # in the background
        api.token()
        if not production.park_file().exists():
            production.park_file().write_text(production.park_text(), encoding="utf-8")
        if not agents.key_present() and sys.stdin.isatty():
            self.stdout.write(language_models.missing_key())
            key = getpass.getpass("Paste the API key from OpenRouter (https://openrouter.ai/keys) or Anthropic (https://platform.claude.com), the input stays invisible (empty = later): ").strip()
            if key:
                name = "OPENROUTER_API_KEY" if key.startswith("sk-or-") else "ANTHROPIC_API_KEY"
                with open(settings.ENV_FILE, "a", encoding="utf-8") as f:
                    f.write(f"\n{name}={key}\n")
                if os.name == "posix":
                    os.chmod(settings.ENV_FILE, 0o600)
                os.environ[name] = key
        address = f"http://127.0.0.1:{port}/"
        self.stdout.write(f"SpecProduce is running at {address}  (stop with Ctrl+C)")
        if not all(execution.isolation().values()):
            self.stdout.write("Note: this system cannot lock in the generated CAD code, it runs with your user rights. Docker does that, see README.md.")
        if not (without_browser or in_container):
            threading.Timer(1.5, webbrowser.open, [address]).start()
        from waitress import serve

        from config.wsgi import application
        if terminal:
            host = terminal.rsplit(":", 1)[0]
            settings.ALLOWED_HOSTS.append(host)
            self.stdout.write(f"Interface for the terminal: http://{terminal}/api/v1/  (Token in {settings.DATA_DIR / 'interface_token'})")
            threading.Thread(target=serve, args=(only_interface(application),), kwargs={"listen": terminal, "threads": 4}, daemon=True).start()
        serve(application, host="0.0.0.0" if in_container else "127.0.0.1", port=port, threads=8)
