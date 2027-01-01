"""Local/CI test configuration; never uses a production database or API key."""
from .settings import *  # noqa: F401,F403

SECRET_KEY = "cloudpilot-local-test-only-not-a-production-secret-12345"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
ALLOWED_HOSTS = ["testserver", "localhost"]
DEBUG = False
