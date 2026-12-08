"""
Django settings for the BulanTanom backend (Authentication milestone).
"""

import os
import sys
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env_list(name, default=""):
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = _env_bool("DJANGO_DEBUG", False)

ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# Where Django Admin is served. The repository is public, so the default
# "admin/" is the first address anyone scanning for it tries. Production sets
# DJANGO_ADMIN_PATH to something unguessable (kept only in Render's
# Environment, never committed). Login lockout (django-axes) still protects
# it either way; this only keeps it out of automated scans.
DJANGO_ADMIN_PATH = os.environ.get("DJANGO_ADMIN_PATH", "admin").strip().strip("/") or "admin"

# Django needs the scheme-qualified origin to accept an admin POST over
# HTTPS. Without it, signing in to Django Admin in production fails CSRF
# verification - and Admin is where LGU Officers are provisioned.
CSRF_TRUSTED_ORIGINS = _env_list("CSRF_TRUSTED_ORIGINS", "")

# Render sets this to the service's own public hostname, which is not known
# until the service exists (a taken name gets a random suffix). Trusting it
# automatically means the Blueprint never has to guess it.
RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_EXTERNAL_HOSTNAME}")

# HTTPS hardening. Defaults follow DEBUG, so development over plain HTTP is
# unaffected and a real deployment is secure without remembering four flags.
SECURE_SSL_REDIRECT = _env_bool("SECURE_SSL_REDIRECT", not DEBUG)
SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_SECURE = _env_bool("CSRF_COOKIE_SECURE", not DEBUG)

# A year, the usual value. HSTS cannot be taken back once a browser has it:
# the domain stays HTTPS-only for the full duration. It started at an hour
# while the certificate was new; Render's certificate has served the site
# without a problem since 2026-10-01, so it now gets the full year.
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "0" if DEBUG else "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = _env_bool("SECURE_HSTS_PRELOAD", False)

# Behind a load balancer or reverse proxy (Render, nginx) Django
# only ever sees plain HTTP on the inside, so SECURE_SSL_REDIRECT would
# redirect to HTTPS forever - an infinite loop that looks like the app is
# down. Setting this tells Django to trust the proxy's protocol header.
# Enable it ONLY when a proxy you control actually sets that header;
# otherwise a client can forge it and claim an insecure request was secure.
if _env_bool("TRUST_PROXY_SSL_HEADER", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")


# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "axes",
    "accounts",
    "plants",
    "notifications",
    "analytics",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves collected static files in production. Must sit directly after
    # SecurityMiddleware and before everything else.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Last, so it can turn a locked-out Django Admin login into a 429.
    "axes.middleware.AxesMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

# MySQL by default. DB_ENGINE=postgresql is for hosts that only offer
# managed Postgres (Render); the app uses the ORM throughout, so nothing
# else changes between the two.
DB_ENGINE = os.environ.get("DB_ENGINE", "mysql").strip().lower()

if DB_ENGINE == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["DB_NAME"],
            "USER": os.environ["DB_USER"],
            "PASSWORD": os.environ["DB_PASSWORD"],
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
            # Hosted Postgres such as Neon only accepts TLS: set
            # DB_SSLMODE=require there. Left unset, libpq's default applies.
            "OPTIONS": (
                {"sslmode": os.environ["DB_SSLMODE"]} if os.environ.get("DB_SSLMODE") else {}
            ),
        }
    }
elif DB_ENGINE == "sqlite":
    # Only for the Playwright end-to-end run (e2e/), which needs a throwaway
    # database it can create and delete without a database server.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("DB_NAME", str(BASE_DIR / "e2e.sqlite3")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.environ["DB_NAME"],
            "USER": os.environ["DB_USER"],
            "PASSWORD": os.environ["DB_PASSWORD"],
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "3306"),
            "OPTIONS": {"charset": "utf8mb4"},
        }
    }


# Custom user model
AUTH_USER_MODEL = "accounts.User"


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = "en-us"

# Layuan Nature Integrated Farm is in Bulan, Sorsogon. Dates that a farmer
# experiences as "today" — assessment_date, plant age, the 7-day weekly lock —
# are DateFields derived from timezone.localdate(), so this must be local
# time. Left as UTC, the day rolled over at 08:00 Philippine time: an
# assessment submitted at 07:00 was recorded as the previous day and the
# weekly lock expired mid-morning instead of at midnight.
# Timestamps are still stored UTC-aware (USE_TZ below); only the local
# interpretation changes.
TIME_ZONE = "Asia/Manila"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = "static/"

# collectstatic writes here. Without it the command fails outright, which
# leaves the Django Admin unstyled under DEBUG=False - and Admin is where
# LGU Officer accounts are provisioned, so it has to work in production.
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {
        "BACKEND": (
            "storages.backends.s3.S3Storage"
            if os.environ.get("AWS_STORAGE_BUCKET_NAME", "").strip()
            # Private Cloudinary storage; see plants/cloudinary_storage.py.
            else "plants.cloudinary_storage.CloudinaryEvidenceStorage"
            if os.environ.get("CLOUDINARY_URL", "").strip()
            else "django.core.files.storage.FileSystemStorage"
        ),
    },
    "staticfiles": {
        # The manifest backend requires collectstatic to have run, so it is
        # only used where that is true. Development keeps the plain backend.
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        ),
    },
}

# Uploaded plant-condition evidence. Only the relative path is stored in
# MySQL (never the binary).
#
# MEDIA_URL is never routed - evidence is private and is streamed by
# plants.views.AssessmentEvidenceView after the caller is authorized. These
# two settings only tell Django where the bytes live.
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Object storage for evidence photos.
#
# Local disk is correct for development and wrong for most deployments: on a
# host with an ephemeral filesystem the container is rebuilt on every deploy
# and every uploaded photo is gone, while the Assessment rows that reference
# them survive. The result is a database full of evidence that 404s.
#
# Setting AWS_STORAGE_BUCKET_NAME switches uploads to any S3-compatible
# bucket (AWS S3, Cloudflare R2, Backblaze B2, DigitalOcean Spaces, Supabase
# Storage, MinIO) via AWS_S3_ENDPOINT_URL. Leave it unset and nothing changes:
# the filesystem backend is used exactly as before, which is what the test
# suite's override_settings(MEDIA_ROOT=...) relies on.
AWS_STORAGE_BUCKET_NAME = os.environ.get("AWS_STORAGE_BUCKET_NAME", "").strip()
USE_S3_MEDIA = bool(AWS_STORAGE_BUCKET_NAME)

if USE_S3_MEDIA:
    AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID", "").strip()
    AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY", "").strip()
    AWS_S3_REGION_NAME = os.environ.get("AWS_S3_REGION_NAME", "").strip() or None
    # Required by every S3-compatible provider that is not AWS itself.
    AWS_S3_ENDPOINT_URL = os.environ.get("AWS_S3_ENDPOINT_URL", "").strip() or None

    # The bucket must stay private. Evidence reaches a browser only through
    # the authorized view, which streams the object server-side.
    AWS_DEFAULT_ACL = None
    AWS_S3_FILE_OVERWRITE = False

    # boto3 1.36+ adds new integrity checksums to every upload by default,
    # which S3-compatible providers (Backblaze B2, Cloudflare R2, MinIO) have
    # rejected as unsupported headers. Only send them when an API requires
    # them; AWS itself accepts either. botocore reads these when it builds
    # the client, so they are set before any upload.
    os.environ.setdefault("AWS_REQUEST_CHECKSUM_CALCULATION", "when_required")
    os.environ.setdefault("AWS_RESPONSE_CHECKSUM_VALIDATION", "when_required")

    # Deliberately unsigned. Nothing in this project calls .url on an
    # evidence file - the serializer returns the authorized endpoint instead
    # (see plants.serializers.get_evidence_image_url). Signed URLs would mean
    # any future .url call silently minted a working, shareable link that
    # bypasses authorization. Unsigned, such a call fails against the private
    # bucket, so the mistake surfaces instead of leaking a photo.
    AWS_QUERYSTRING_AUTH = False

# Cloudinary, as an alternative to an S3 bucket: setting CLOUDINARY_URL
# (cloudinary://<api_key>:<api_secret>@<cloud_name>, from the Cloudinary
# console) stores evidence there as private "authenticated" images. The
# SDK reads that variable itself; nothing else is needed.
CLOUDINARY_TIMEOUT_SECONDS = int(os.environ.get("CLOUDINARY_TIMEOUT_SECONDS", "20"))

# Hard cap on evidence uploads, enforced in the serializer as well.
MAX_EVIDENCE_IMAGE_BYTES = int(os.environ.get("MAX_EVIDENCE_IMAGE_BYTES", 5 * 1024 * 1024))
ALLOWED_EVIDENCE_CONTENT_TYPES = ("image/jpeg", "image/png")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Swaps in a cheap password hasher for the duration of a test run; see the
# module for why. Production hashing is untouched.
TEST_RUNNER = "config.test_runner.FastTestRunner"


# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "accounts.presence.PresenceJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    # Sign-in rate limits (accounts.throttles). Per account: 5 a minute and
    # 20 an hour stop password guessing; per address: 30 a minute.
    "DEFAULT_THROTTLE_RATES": {
        "login_email": "5/min",
        "login_email_hourly": "20/hour",
        "login_ip": "30/min",
        # Sign-up verification codes: typing one back, asking for another,
        # and signing up at all (each sign-up sends an email).
        "verify_email": "20/hour",
        "resend_email": "10/hour",
        # Password-reset codes per address per day (accounts.throttles).
        "reset_email_daily": "5/day",
        "signup_email": "5/hour",
        "signup_ip": "20/hour",
    },
}

# Running under `manage.py test`.
TESTING = sys.argv[1:2] == ["test"]

# Which request header holds the real client address for the per-address rate
# limits. Render appends to X-Forwarded-For without clearing it, so a client
# can forge that header and get a fresh limit per request. Render's edge is
# Cloudflare, which sets CF-Connecting-IP itself. Empty falls back to DRF's
# X-Forwarded-For handling, which is what local development gets.
CLIENT_IP_HEADER = os.environ.get(
    "CLIENT_IP_HEADER", "CF-Connecting-IP" if RENDER_EXTERNAL_HOSTNAME else ""
).strip()

# Emailed codes (sign-up, password reset) allowed a day, across all accounts.
# The live mail provider stops at 300 a day; the rest stays free for the
# lifecycle emails, so a flood of codes cannot silence those as well.
EMAIL_CODES_PER_DAY = int(os.environ.get("EMAIL_CODES_PER_DAY", "250"))
# Of those, the most that password-reset codes may use. Reset is the one code
# anyone can ask for with just an address, so it must not be able to spend
# the budget that new-device sign-in codes need.
EMAIL_RESET_CODES_PER_DAY = int(os.environ.get("EMAIL_RESET_CODES_PER_DAY", "100"))

# Django Admin login limits (django-axes). The API's own sign-in throttles do
# not cover /admin/. Counted per account, not per address: the address is what
# an attacker can change. A lockout clears after the cool-off, or at once with
# `manage.py axes_reset`. Off under test, where client.login() has no request.
AXES_ENABLED = not TESTING
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(hours=1)
AXES_LOCKOUT_PARAMETERS = ["username"]
AXES_RESET_ON_SUCCESS = True
# Django's login form posts the address as "username", whatever USERNAME_FIELD
# says. Left at axes' default, failures are counted against no account at all.
AXES_USERNAME_FORM_FIELD = "username"
# W006 asks for the address as a lockout parameter too. Behind Render's proxy
# axes sees the proxy's address, so that would lock every Admin out together.
#
# security.W005 and W021 ask for HSTS on every subdomain and the browsers'
# preload list. The site lives at bulantanom-api.onrender.com: the domain is
# Render's, so neither is ours to promise. Both can be turned on with the
# SECURE_HSTS_* variables if the site ever moves to a domain of its own.
SILENCED_SYSTEM_CHECKS = ["axes.W006", "security.W005", "security.W021"]

# Refuse a sign-up email whose domain has no mail server (accounts.email_check).
# Off under test: test addresses use example.com, which publishes "no mail".
EMAIL_DOMAIN_CHECK = _env_bool("EMAIL_DOMAIN_CHECK", not TESTING)

# "throttle" holds the sign-in rate-limit counts. It is a database table so
# every gunicorn worker counts each attempt once; `manage.py createcachetable`
# (run by the Dockerfile on start) creates it. Under `manage.py test` it
# counts nothing: TransactionTestCase's flush skips this table, so counts
# would leak from one test's logins into the next. The rate-limit tests
# switch a real cache on for themselves.
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "throttle": (
        {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}
        if TESTING
        else {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "django_cache",
        }
    ),
}


# With DEBUG off, Django's default logging sends django.* errors only to
# ADMINS email, so an unhandled 500 left no traceback anywhere. Everything
# goes to the console here, which is what the host's log viewer shows.
_LOG_LEVEL = "CRITICAL" if TESTING else "INFO"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": _LOG_LEVEL},
    "loggers": {
        "django": {"handlers": ["console"], "level": _LOG_LEVEL, "propagate": False},
    },
}


# Shared secret for POST /api/jobs/daily/ (notifications.views.DailyJobsView).
# Left empty, that route does not exist as far as any caller can tell.
DAILY_JOBS_SECRET = os.environ.get("DAILY_JOBS_SECRET", "").strip()


# SimpleJWT
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}


# CORS — restrictive allow-list, never CORS_ALLOW_ALL_ORIGINS in this config.
CORS_ALLOWED_ORIGINS = _env_list("CORS_ALLOWED_ORIGINS", "http://localhost:3000")
CORS_ALLOW_CREDENTIALS = True


# Refresh token cookie (HttpOnly). The access token is returned in the JSON
# body only and is never persisted by the backend; the frontend keeps it in
# memory. The refresh token never reaches JavaScript.
# Header weather (plants/weather_service.py), from Open-Meteo: free and
# keyless, so there is no secret here. Defaults are Layuan Farm, Bulan,
# Sorsogon. One upstream call is cached for everyone for 30 minutes; a failed
# call is cached for 5, so an outage is not retried on every page load.
FARM_LATITUDE = float(os.environ.get("FARM_LATITUDE", "12.67"))
FARM_LONGITUDE = float(os.environ.get("FARM_LONGITUDE", "123.88"))
WEATHER_CACHE_SECONDS = int(os.environ.get("WEATHER_CACHE_SECONDS", "1800"))
WEATHER_FAILURE_CACHE_SECONDS = int(os.environ.get("WEATHER_FAILURE_CACHE_SECONDS", "300"))
WEATHER_TIMEOUT_SECONDS = int(os.environ.get("WEATHER_TIMEOUT_SECONDS", "5"))
# Attach the farm's last week of weather to each assessment. Off under tests,
# so submitting an assessment there never reaches Open-Meteo; the weather
# tests switch it on with the network mocked.
ATTACH_WEATHER_TO_ASSESSMENTS = not TESTING

# Gemini (Crop Intelligence). Server-side only — the key must never be
# exposed to the browser or prefixed NEXT_PUBLIC_. If GEMINI_API_KEY is
# empty the crop-intelligence service degrades gracefully and Farmers can
# still create plants (see plants/crop_intelligence_service.py).
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash").strip()
# Tried in order when GEMINI_MODEL is overloaded (503) or out of its daily
# quota (429). The free tier's 20 requests a day is per model, and each model
# has its own load, so a fallback keeps soil recommendations working while
# the primary model is saturated.
#
# Fastest first. Seen live (2026-12-01): with gemini-3.6-flash overloaded,
# gemini-3.1-flash-lite timed out (35s) on a photo check and used up its
# time budget, so the farmer saw "could not be verified" while
# gemini-3.5-flash-lite answered the same photo in about 3 seconds.
GEMINI_FALLBACK_MODELS = _env_list(
    "GEMINI_FALLBACK_MODELS",
    "gemini-3.5-flash-lite,gemini-flash-lite-latest,gemini-3-flash-preview,gemini-3.1-flash-lite",
)
# Passed to the API as the *server-side* deadline, so a value below the
# model's real response time makes Google itself return 504 DEADLINE_EXCEEDED.
# That still consumes a request from the daily quota, so a tight timeout
# burns quota without ever producing a result. Measured round-trips on
# gemini-3.6-flash ranged from 3s to 38s for the same prompt, so this is
# sized for the slow tail rather than the median.
GEMINI_TIMEOUT_SECONDS = int(os.environ.get("GEMINI_TIMEOUT_SECONDS", "60"))
# Crop intelligence only: after a model times out, the next fallback is still
# tried while less than this many seconds have passed in total. A busy model
# often times out rather than refusing, and the next one usually answers fast.
GEMINI_INTELLIGENCE_BUDGET_SECONDS = int(
    os.environ.get("GEMINI_INTELLIGENCE_BUDGET_SECONDS", "75")
)
# Risk evaluation sends a photo and asks for a long structured response, so
# it legitimately takes far longer than the text-only crop-intelligence call.
GEMINI_RISK_TIMEOUT_SECONDS = int(os.environ.get("GEMINI_RISK_TIMEOUT_SECONDS", "60"))
# Evidence validation returns a much smaller payload than a risk evaluation,
# so it should not wait as long before falling back to "could not verify".
GEMINI_EVIDENCE_TIMEOUT_SECONDS = int(
    os.environ.get("GEMINI_EVIDENCE_TIMEOUT_SECONDS", "35")
)
# Risk evaluation and evidence check: after a model times out (504
# DEADLINE_EXCEEDED), the next model is still tried while less than this many
# seconds have passed. Seen live: gemini-3.6-flash timed out twice on a
# farmer's photo and the check said "could not be verified" while the
# fallback models were answering in about a second. Sized to allow one more
# model after one full timeout, not to wait through every model.
GEMINI_EVIDENCE_BUDGET_SECONDS = int(os.environ.get("GEMINI_EVIDENCE_BUDGET_SECONDS", "40"))
GEMINI_RISK_BUDGET_SECONDS = int(os.environ.get("GEMINI_RISK_BUDGET_SECONDS", "65"))
# Soil recommendation sends the whole crop catalog and asks for six populated
# sections at once. Measured round-trips vary widely — 17s, 32s, 34s and one
# over 60s — so anything tighter fails intermittently with 504
# DEADLINE_EXCEEDED on perfectly valid input. Sized for the slow tail.
GEMINI_SOIL_TIMEOUT_SECONDS = int(os.environ.get("GEMINI_SOIL_TIMEOUT_SECONDS", "120"))

# Signed proof that an image already passed evidence validation, so submitting
# it does not pay for a second Gemini call. Bound to the exact image bytes,
# plant and farmer — see plants.evidence_token.
EVIDENCE_TOKEN_TTL_SECONDS = int(os.environ.get("EVIDENCE_TOKEN_TTL_SECONDS", "1800"))


# ---------------------------------------------------------------------------
# Email — account-lifecycle notices only (approval, rejection, suspension,
# reactivation, officer welcome). Never marketing, never login alerts.
#
# Credentials are server-side environment variables and must never be
# prefixed NEXT_PUBLIC_ or otherwise reach the browser.
#
# With no EMAIL_HOST configured the console backend is used, so development
# and CI print the message instead of needing a live SMTP account. That is a
# deliberate default: a missing credential should degrade to "visible in the
# log", never to a silent failure that looks like success.
# ---------------------------------------------------------------------------
EMAIL_HOST = os.environ.get("EMAIL_HOST", "").strip()
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
# STARTTLS (port 587) and implicit SSL (port 465) are mutually exclusive —
# Django raises ImproperlyConfigured if both are on. Providers differ on which
# they require, so both are configurable here; selecting SSL switches TLS off
# rather than letting the pair fail at the first send.
EMAIL_USE_SSL = _env_bool("EMAIL_USE_SSL", False)
EMAIL_USE_TLS = False if EMAIL_USE_SSL else _env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT_SECONDS", "15"))

EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "").strip() or (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST
    else "django.core.mail.backends.console.EmailBackend"
)
# For EMAIL_BACKEND=django.core.mail.backends.filebased.EmailBackend: the
# Playwright run reads the sign-in codes from the files written here.
if os.environ.get("EMAIL_FILE_PATH"):
    EMAIL_FILE_PATH = os.environ["EMAIL_FILE_PATH"]

DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", "BulanTanom <no-reply@bulantanom.local>"
)

# Used to build the login link in emails. Never hardcode localhost — the
# same code has to produce a correct link in production.
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000").rstrip("/")

# How long the "Set your password" link in a new Farmer's invite works
# (accounts.invites). An Admin can send a new link after it expires.
PASSWORD_RESET_TIMEOUT = 7 * 24 * 60 * 60


REFRESH_COOKIE_NAME = "bulantanom_refresh_token"
REFRESH_COOKIE_PATH = "/api/auth/"
# "Lax" is correct while the frontend and backend share a registrable domain
# (localhost, or app.example.com + api.example.com). Split hosting - say a
# *.vercel.app frontend against a *.onrender.com backend - is cross-site, and
# the browser then refuses to send this cookie at all: users would be signed
# out the moment their 15-minute access token expires. That case needs
# "None", which browsers only honour together with REFRESH_COOKIE_SECURE=True.
REFRESH_COOKIE_SAMESITE = os.environ.get("REFRESH_COOKIE_SAMESITE", "Lax").strip() or "Lax"
REFRESH_COOKIE_SECURE = _env_bool("REFRESH_COOKIE_SECURE", False)

# New-device sign-in check (accounts.devices): a correct password on a browser
# the account has not used before also needs a code emailed to the account.
# The proven browser keeps an HttpOnly cookie for 30 days. Off under
# `manage.py test` so the many tests that sign in do not each need a code;
# the tests of the check itself turn it on.
NEW_DEVICE_CHECK = _env_bool("NEW_DEVICE_CHECK", not TESTING)
DEVICE_COOKIE_NAME = "bulantanom_device"

# The Next.js frontend forwards /api/* here from its own address (src/proxy.ts),
# so the browser only ever talks to one site. That forwarding hides the
# visitor's address behind the frontend's, so the frontend passes it on in
# X-BulanTanom-Client-IP, trusted only alongside this shared secret. Without
# the secret every request falls back to CLIENT_IP_HEADER as before.
API_PROXY_SECRET = os.environ.get("API_PROXY_SECRET", "").strip()
