from .base import *  # noqa: F403, F401
from .base import ALLOWED_HOSTS, CORS_ALLOWED_ORIGINS, CSRF_TRUSTED_ORIGINS

DEBUG = True

if not SECRET_KEY:  # noqa: F405
    raise RuntimeError("SECRET_KEY must be set in .env before running Django.")

for dev_host in ("localhost", "127.0.0.1"):
    if dev_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(dev_host)

for dev_origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
    if dev_origin not in CORS_ALLOWED_ORIGINS:
        CORS_ALLOWED_ORIGINS.append(dev_origin)
    if dev_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(dev_origin)

AUTH_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
