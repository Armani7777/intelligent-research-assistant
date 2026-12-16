"""Django settings. All deployment-specific values come from environment variables (see ../.env.example)."""

import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes"}


DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG or os.environ.get("PYTEST_VERSION"):
        SECRET_KEY = "dev-only-insecure-key-do-not-use-in-production"  # noqa: S105
    else:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false")

ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "drf_spectacular",
    "apps.core",
    "apps.accounts",
    "apps.projects",
    "apps.papers",
    "apps.library",
    "apps.files",
    "apps.algorithms",
    "apps.documents",
    "apps.reviews",
    "apps.graphs",
    "apps.assistant",
]

MIDDLEWARE = [
    "apps.core.middleware.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True, "OPTIONS": {}}]

DATABASES = {
    "default": dj_database_url.config(
        env="DATABASE_URL", default="postgres://ira:ira@localhost:5432/ira", conn_max_age=60
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Cookies: secure in production, readable CSRF cookie for the SPA (Django's documented SPA pattern).
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG and not os.environ.get("PYTEST_VERSION")
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
CSRF_FAILURE_VIEW = "apps.core.errors.csrf_failure"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.errors.exception_handler",
    "DEFAULT_THROTTLE_RATES": {"auth": os.environ.get("IRA_AUTH_THROTTLE", "10/min")},
    "UNAUTHENTICATED_USER": "django.contrib.auth.models.AnonymousUser",
    # `format` is a real query parameter (export format), not DRF's renderer override.
    "URL_FORMAT_OVERRIDE": None,
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Intelligent Research Assistant API",
    "VERSION": "0.4.0",
    "OAS_VERSION": "3.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "ReadingStatusEnum": "apps.library.models.LibraryItem.Status",
        "ProjectStatusEnum": "apps.projects.models.Project.Status",
        "ImportEntryStatusEnum": ["new", "duplicate_in_library", "duplicate_in_file", "error"],
        "CitationStyleEnum": "apps.documents.models.Document.Style",
        "ReviewColumnKindEnum": "apps.reviews.models.Column.Kind",
        "GraphEdgeKindEnum": ["cites"],
        "SnapshotKindEnum": "apps.documents.models.Snapshot.Kind",
        "PassageSourceEnum": ["pdf", "abstract"],
        "AssistantMessageStatusEnum": "apps.assistant.models.AssistantMessage.Status",
    },
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "apps.core.middleware.RequestIdLogFilter"}},
    "formatters": {
        "json": {
            "format": '{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s",'
            '"request_id":"%(request_id)s","message":"%(message)s"}'
        }
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json", "filters": ["request_id"]}},
    "root": {"handlers": ["console"], "level": os.environ.get("IRA_LOG_LEVEL", "INFO")},
    # httpx logs full request URLs at INFO, which would include provider API keys: keep it at WARNING.
    "loggers": {"httpx": {"level": "WARNING"}, "httpcore": {"level": "WARNING"}},
}

# Scholarly metadata providers (Phase 3). Keys come from the environment only; never logged.
OPENALEX_API_KEY = os.environ.get("OPENALEX_API_KEY", "")
OPENALEX_DAILY_BUDGET_USD = os.environ.get("OPENALEX_DAILY_BUDGET_USD", "")  # default: $1 keyed, $0.10 keyless
OPENALEX_CACHE_HOURS = int(os.environ.get("OPENALEX_CACHE_HOURS", "24"))
OPENALEX_BASE_URL = os.environ.get(
    "OPENALEX_BASE_URL", ""
)  # empty = https://api.openalex.org; e2e points it at a dead port

# Reference imports send the file as JSON text (capped at 5 MB by the serializer).
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

# ---- Background jobs (Redis is broker only; PostgreSQL stays authoritative)
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_TASK_ALWAYS_EAGER = os.environ.get("CELERY_TASK_ALWAYS_EAGER", "") == "1" or bool(
    os.environ.get("PYTEST_VERSION")
)
CELERY_TASK_EAGER_PROPAGATES = False
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_SOFT_TIME_LIMIT = 300
CELERY_TASK_TIME_LIMIT = 360

# ---- Private files: never under a served directory; read only through authorised views.
PRIVATE_MEDIA_ROOT = Path(os.environ.get("IRA_PRIVATE_MEDIA_ROOT", BASE_DIR / "var" / "files"))
PDF_MAX_BYTES = int(os.environ.get("IRA_PDF_MAX_BYTES", str(50 * 1024 * 1024)))

# ---- Algorithm layer: defaults are chosen here, never by UI code (D-032)
# text-graph-ppr: learned seed-reliability weights (stage 9 lr-loo); off = uniform weights, the paper's main model.
# text-graph-ppr (paper 2). Reliability weighting is on by default, as in the paper ("Ours" = lr-all, gamma 1).
IRA_TGPPR_RELIABILITY = os.environ.get("IRA_TGPPR_RELIABILITY", "1").lower() in ("1", "true", "yes")
IRA_EMBEDDINGS = os.environ.get("IRA_EMBEDDINGS", "1").lower() in ("1", "true", "yes")
IRA_EMBED_MODEL_DIR = os.environ.get("IRA_EMBED_MODEL_DIR", str(BASE_DIR / ".models" / "bge-small-en-v1.5"))
IRA_EMBED_THREADS = int(os.environ.get("IRA_EMBED_THREADS", str(min(4, os.cpu_count() or 1))))
IRA_ALGORITHM_DEFAULTS = {
    "retrieval": os.environ.get("IRA_RETRIEVAL_ALGORITHM", "pg-fts-passages"),
    "recommendation": os.environ.get("IRA_RECOMMENDATION_ALGORITHM", "lexical-seed"),
}

# Grounded assistant (B6). Off unless IRA_AI_PROVIDER=anthropic and ANTHROPIC_API_KEY is set in the environment.
IRA_AI_PROVIDER = os.environ.get("IRA_AI_PROVIDER", "").strip().lower()
IRA_AI_MODEL = os.environ.get("IRA_AI_MODEL", "claude-opus-5-5")
IRA_AI_EFFORT = os.environ.get("IRA_AI_EFFORT", "low")
IRA_AI_MAX_OUTPUT_TOKENS = int(os.environ.get("IRA_AI_MAX_OUTPUT_TOKENS", "6000"))
IRA_AI_MONTHLY_CAP_USD = os.environ.get("IRA_AI_MONTHLY_CAP_USD", "5")
