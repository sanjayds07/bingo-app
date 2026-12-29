"""
Django settings for Bingo Backend.
"""

import os
from datetime import timedelta
from pathlib import Path

import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Initialize environ
env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ['localhost', '127.0.0.1']),
    MIN_PLAYERS_PER_ROOM=(int, 2),
    MAX_PLAYERS_PER_ROOM=(int, 10),
    DISCONNECTED_PLAYER_SKIP_SECONDS=(int, 30),
    ROOM_EXPIRY_MINUTES=(int, 120),
    GUEST_TOKEN_EXPIRY_SECONDS=(int, 604800),
    JWT_ACCESS_TOKEN_LIFETIME_MINUTES=(int, 60),
    JWT_REFRESH_TOKEN_LIFETIME_DAYS=(int, 7),
)

# Read .env file
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

# ── Security ──────────────────────────────────────────────────────────────────
import sys
from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

IS_TESTING = 'test' in sys.argv or 'pytest' in sys.modules
DEBUG = env('DEBUG')
SECRET_KEY = os.environ.get('SECRET_KEY', '')
if SECRET_KEY in ('', 'your-very-long-random-django-secret-key-here',
                  'django-insecure-production-must-override-this-secret-key-12345'):
    if not (DEBUG or IS_TESTING):
        raise ImproperlyConfigured('Set a private SECRET_KEY before starting Bingo.')
    SECRET_KEY = get_random_secret_key()

ALLOWED_HOSTS = env('ALLOWED_HOSTS')
BINGO_PRODUCTION = env.bool('BINGO_PRODUCTION', default=False)
if BINGO_PRODUCTION:
    if DEBUG or '*' in ALLOWED_HOSTS or len(SECRET_KEY) < 50:
        raise ImproperlyConfigured('Production requires DEBUG=False, explicit hosts and a strong SECRET_KEY.')
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^api/ready/$"]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool('HSTS_INCLUDE_SUBDOMAINS', default=False)
    SECURE_HSTS_PRELOAD = env.bool('HSTS_PRELOAD', default=False)
    if env.bool('TRUST_HTTPS_PROXY', default=False):
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Render deployment environments set RENDER_EXTERNAL_HOSTNAME automatically
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)



# ── Application Definition ────────────────────────────────────────────────────
DJANGO_APPS = [
    'daphne',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

THIRD_PARTY_APPS = [
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'channels',
]

LOCAL_APPS = [
    'accounts',
    'rooms',
    'games',
    'realtime',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Detect if running under tests

USE_SQLITE = env.bool('USE_SQLITE', default=True)

# ── Database — PostgreSQL / SQLite Fallback ────────────────────────────────────
if USE_SQLITE or (IS_TESTING and not env.bool('TEST_POSTGRES', default=False)):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.environ.get('BINGO_SQLITE_PATH', BASE_DIR / 'db.sqlite3'),
        }
    }
else:
    # If DATABASE_URL is provided, use django-environ's db parser.
    # Otherwise, fall back to individual parameters.
    database_url = env.str('DATABASE_URL', default='')
    if database_url:
        DATABASES = {
            'default': env.db('DATABASE_URL')
        }
    else:
        DATABASES = {
            'default': {
                'ENGINE': env('DB_ENGINE', default='django.db.backends.postgresql'),
                'NAME': env('DB_NAME', default='bingo_db'),
                'USER': env('DB_USER', default='bingo_user'),
                'PASSWORD': env('DB_PASSWORD', default='bingo_password'),
                'HOST': env('DB_HOST', default='localhost'),
                'PORT': env('DB_PORT', default='5432'),
                'CONN_MAX_AGE': 0,
                'OPTIONS': {
                    'connect_timeout': 10,
                },
            }
        }

# ── Redis / InMemory Channels ─────────────────────────────────────────────────
REDIS_URL = env('REDIS_URL', default='redis://localhost:6379/0')

USE_REDIS = env.bool('USE_REDIS', default=not USE_SQLITE)
if IS_TESTING or not USE_REDIS:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels.layers.InMemoryChannelLayer',
        },
    }
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'bingo-local-cache',
        }
    }
else:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {
                'hosts': [REDIS_URL],
                'capacity': 1500,
                'expiry': 10,
            },
        },
    }
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': REDIS_URL,
            'OPTIONS': {
                'socket_connect_timeout': 3,
                'socket_timeout': 3,
            },
        }
    }

# ── REST Framework ────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'accounts.authentication.GuestTokenAuthentication',
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
    ],
    'EXCEPTION_HANDLER': 'config.exceptions.custom_exception_handler',
    'DEFAULT_THROTTLE_CLASSES': [] if IS_TESTING else [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {} if IS_TESTING else {
        'anon': '60/min',
        'user': '120/min',
    },
}

# ── JWT ───────────────────────────────────────────────────────────────────────
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=env('JWT_ACCESS_TOKEN_LIFETIME_MINUTES')),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=env('JWT_REFRESH_TOKEN_LIFETIME_DAYS')),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': False,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# ── CORS & CSRF ───────────────────────────────────────────────────────────────
CORS_ALLOWED_ORIGINS = env.list('CORS_ALLOWED_ORIGINS', default=['http://localhost:3000', 'http://127.0.0.1:3000', 'http://localhost:5173', 'http://127.0.0.1:5173'])
CORS_ALLOW_CREDENTIALS = not BINGO_PRODUCTION
CORS_ALLOW_ALL_ORIGINS = False
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=['http://localhost:5173', 'http://127.0.0.1:5173', 'http://localhost:3000', 'http://127.0.0.1:3000'])

if RENDER_EXTERNAL_HOSTNAME:
    CSRF_TRUSTED_ORIGINS.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')

if BINGO_PRODUCTION:
    CORS_ALLOWED_ORIGINS = env.list('CORS_ALLOWED_ORIGINS', default=[])
    CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])
    if USE_SQLITE or not USE_REDIS:
        raise ImproperlyConfigured('Production requires PostgreSQL and Redis.')

# ── Password Validation ───────────────────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ── Internationalization ──────────────────────────────────────────────────────
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# ── Static Files ──────────────────────────────────────────────────────────────
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    BASE_DIR.parent / 'Bingo-frontemd' / 'dist',
]
if not DEBUG:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
    }

# ── Default Primary Key ───────────────────────────────────────────────────────
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── Custom Settings ───────────────────────────────────────────────────────────
BINGO_SETTINGS = {
    'MIN_PLAYERS_PER_ROOM': env('MIN_PLAYERS_PER_ROOM'),
    'MAX_PLAYERS_PER_ROOM': env('MAX_PLAYERS_PER_ROOM'),
    'DISCONNECTED_PLAYER_SKIP_SECONDS': env('DISCONNECTED_PLAYER_SKIP_SECONDS'),
    'ROOM_EXPIRY_MINUTES': env('ROOM_EXPIRY_MINUTES'),
    'GUEST_TOKEN_SECRET': os.environ.get('GUEST_TOKEN_SECRET', SECRET_KEY),
    'GUEST_TOKEN_EXPIRY_SECONDS': env('GUEST_TOKEN_EXPIRY_SECONDS'),
}

# ── Logging ───────────────────────────────────────────────────────────────────
if BINGO_SETTINGS['GUEST_TOKEN_SECRET'] in ('', 'your-guest-token-hmac-secret-here'):
    BINGO_SETTINGS['GUEST_TOKEN_SECRET'] = SECRET_KEY

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{levelname}] {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '[{levelname}] {asctime} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        'bingo': {
            'handlers': ['console'],
            'level': 'DEBUG' if DEBUG else 'INFO',
            'propagate': False,
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
}
