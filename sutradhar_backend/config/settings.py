"""Django settings for the SUTRADHAR AI backend.

Environment driven: copy .env.example to .env and adjust values.
PostgreSQL is used when DATABASE_URL is set; SQLite is used as a local
development fallback so the demo can run without external services.
"""
import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default=None):
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return str(env(name, str(default))).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = env(name, default) or ""
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-secret-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "*") or ["*"]

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "apps.common",
    "apps.accounts",
    "apps.cities",
    "apps.infrastructure",
    "apps.scenarios",
    "apps.simulation",
    "apps.optimisation",
    "apps.ai_engine",
    "apps.comparisons",
    "apps.seed",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DATABASE_URL = env("DATABASE_URL", "").strip()
if DATABASE_URL.startswith(("postgres://", "postgresql://")):
    parsed = urlparse(DATABASE_URL)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "localhost",
            "PORT": str(parsed.port or 5432),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# REST framework, JWT and documentation
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardResultsPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", "60/hour"),
        "user": env("THROTTLE_USER", "2000/hour"),
        "simulation": env("THROTTLE_SIMULATION", "120/hour"),
        "ai": env("THROTTLE_AI", "30/hour"),
    },
    "EXCEPTION_HANDLER": "apps.common.exceptions.api_exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("JWT_ACCESS_MINUTES", "60"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(env("JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "SUTRADHAR AI API",
    "DESCRIPTION": (
        "Cascading crisis intelligence backend for extreme heat scenarios. "
        "All demonstration data is synthetic and every modelled score is illustrative."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
CORS_ALLOW_ALL_ORIGINS = env_bool("CORS_ALLOW_ALL_ORIGINS", DEBUG)
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)
CORS_ALLOW_CREDENTIALS = False

# ---------------------------------------------------------------------------
# Simulation configuration (prototype thresholds, not official standards)
# ---------------------------------------------------------------------------
SIMULATION_CONFIG = {
    "heat": {
        "baseline_temp": 35.0,
        "elevated_temp": 40.0,
        "extreme_temp": 45.0,
        "duration_base_days": 1,
        "duration_factor_step": 0.08,
        "duration_factor_cap": 1.2,
        "vulnerability_base": 0.75,
        "vulnerability_weight": 0.5,
    },
    "electricity": {
        "base_load_factor": 0.75,
        "heat_demand_weight": 0.60,
        "heat_derating_weight": 0.15,
    },
    "water": {
        "heat_demand_weight": 0.10,
    },
    "healthcare": {
        "heat_demand_weight": 0.50,
        "pressure_scale": 60.0,
    },
    "propagation": {
        "max_iterations": 25,
        "convergence_threshold": 0.25,
        "damping": 0.5,
        "backup_mitigation_weight": 0.7,
        "hospital_propagation_floor": 0.0,
    },
    "severity_weights": {
        "heat": 0.20,
        "electricity": 0.30,
        "water": 0.25,
        "healthcare": 0.25,
    },
    "ward_weights": {
        "heat": 0.35,
        "electricity": 0.25,
        "water": 0.20,
        "healthcare": 0.20,
    },
    "risk_thresholds": {"low": 25, "moderate": 50, "high": 75},
    "max_simulation_seconds": 20,
}

# Intervention effect assumptions (per unit, used by engine and optimiser)
INTERVENTION_EFFECTS = {
    "WATER_TANKER": {"water": 6.0, "max_units_per_ward": 2, "unit": "tanker"},
    "BACKUP_GENERATOR": {
        "electricity": 8.0,
        "healthcare": 4.0,
        "max_units_per_ward": 1,
        "unit": "generator",
    },
    "COOLING_CENTRE_SLOTS": {
        "heat": 0.02,
        "slot_chunk": 50,
        "max_units_per_ward": 4,
        "unit": "chunk of 50 slots",
    },
}
INTERVENTION_APPLY_BY_DEFAULT = True

# ---------------------------------------------------------------------------
# External services (optional; failures never block the core simulation)
# ---------------------------------------------------------------------------
GEMINI_API_KEY = env("GEMINI_API_KEY", "")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-2.0-flash")
GEMINI_TIMEOUT_SECONDS = float(env("GEMINI_TIMEOUT_SECONDS", "20"))
OPEN_METEO_TIMEOUT_SECONDS = float(env("OPEN_METEO_TIMEOUT_SECONDS", "6"))

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "structured": {"()": "apps.common.logging.StructuredFormatter"},
        "simple": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "structured" if env_bool("STRUCTURED_LOGS", not DEBUG) else "simple",
        }
    },
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "sutradhar": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO"), "propagate": False},
    },
}