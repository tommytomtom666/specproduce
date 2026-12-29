"""Settings. The app is meant to run on your own machine (localhost only)."""
import os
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
if not _key.exists():
    _key.write_text(get_random_secret_key())
SECRET_KEY = _key.read_text()

DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]   # start --terminal adds its address
INSTALLED_APPS = ["django.contrib.staticfiles", "studio"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request"]}}]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DATA_DIR / "db.sqlite3",
                         "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"}}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en"
TIME_ZONE = os.environ.get("SPECPRODUCE_TIMEZONE", "UTC")
USE_TZ = True
STATIC_URL = "/static/"

SPECPRODUCE_MODEL = os.environ.get("SPECPRODUCE_MODEL", "claude-opus-5-6")
SPECPRODUCE_EFFORT = os.environ.get("SPECPRODUCE_EFFORT", "medium")
SPECPRODUCE_PRICES = os.environ.get("SPECPRODUCE_PRICES", "")   # dollars per million tokens: new input, cache write, cache read, output. Empty: list in studio/costs.py
SPECPRODUCE_REVIEW_ROUNDS = int(os.environ.get("SPECPRODUCE_REVIEW_ROUNDS", "3"))   # maximum number of rounds in which independent agents review the model
