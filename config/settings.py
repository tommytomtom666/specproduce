"""Settings. The app is meant to run on your own machine (localhost only)."""
import os
import secrets
from pathlib import Path

from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("SPECPRODUCE_DATA", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
ENV_FILE = BASE_DIR / ".env"
ENV_LOCATION = os.environ.get("SPECPRODUCE_ENV_LOCATION", str(ENV_FILE))   # how the interface names the file; in the container it lives outside
load_dotenv(ENV_FILE)

_key = DATA_DIR / "secret_key"
if not _key.exists():   # web server and workers may start at the same time, the first one wins
    _new = DATA_DIR / f"secret_key.{secrets.token_hex(4)}"
    _new.write_text(get_random_secret_key())
    try:
        os.link(_new, _key)
    except FileExistsError:
        pass
    except OSError:   # a drive without hard links
        _new.replace(_key)
    _new.unlink(missing_ok=True)
SECRET_KEY = _key.read_text()

DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]   # start --terminal adds its address
INSTALLED_APPS = ["django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions", "django.contrib.messages",
                  "django.contrib.staticfiles", "studio.jobs", "studio", "studio.combining", "studio.samples"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
                                                 "django.contrib.messages.context_processors.messages"],
                          "builtins": ["django.templatetags.i18n", "studio.templatetags.studio_extras"]}}]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DATA_DIR / "db.sqlite3",
                         "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"}}}
AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
                            {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"}]
SESSION_COOKIE_NAME = "specproduce_session"   # cookies apply to all ports of localhost, another Django app there has its own
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en"   # source language, also of everything the agents read. The browser decides at first, then the switch at the top right
LANGUAGES = [("en", "English"), ("de", "Deutsch")]
LANGUAGE_COOKIE_NAME = "specproduce_language"
LANGUAGE_COOKIE_AGE = 365 * 24 * 3600
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = os.environ.get("SPECPRODUCE_TIMEZONE", "UTC")
USE_TZ = True
STATIC_URL = "/static/"

# Long work, see studio/jobs. Without a broker the web server does it itself
SPECPRODUCE_BROKER = os.environ.get("SPECPRODUCE_BROKER", "")   # for example redis://localhost:6379/0, then start workers: python manage.py worker
SPECPRODUCE_JOBS = "studio.jobs.backends.Broker" if SPECPRODUCE_BROKER else "studio.jobs.backends.Threads"

# Large files of finished versions, see studio/storage. Without an address they stay in the folder of their version
SPECPRODUCE_S3 = {"url": os.environ.get("SPECPRODUCE_S3_URL", ""), "bucket": os.environ.get("SPECPRODUCE_S3_BUCKET", "specproduce"), "region": os.environ.get("SPECPRODUCE_S3_REGION", "us-east-1"),
                  "key": os.environ.get("SPECPRODUCE_S3_KEY", ""), "secret": os.environ.get("SPECPRODUCE_S3_SECRET", "")}
SPECPRODUCE_STORAGE = "studio.storage.backends.Bucket" if SPECPRODUCE_S3["url"] else "studio.storage.backends.Disk"

# Which model does which task is set in the admin (studio/ai/language_models.py has the defaults). These two only replace the defaults on first start
SPECPRODUCE_MODEL = os.environ.get("SPECPRODUCE_MODEL", "")
SPECPRODUCE_EFFORT = os.environ.get("SPECPRODUCE_EFFORT", "")
SPECPRODUCE_PRICES = os.environ.get("SPECPRODUCE_PRICES", "")   # dollars per million tokens: new input, cache write, cache read, output. Empty: amount from OpenRouter or list in studio/ai/costs.py
SPECPRODUCE_TIME_LIMIT = int(os.environ.get("SPECPRODUCE_TIME_LIMIT", "900"))   # seconds for one full calculation with the parameter test
SPECPRODUCE_REVIEW_ROUNDS = int(os.environ.get("SPECPRODUCE_REVIEW_ROUNDS", "3"))   # maximum number of rounds in which independent agents review the model
