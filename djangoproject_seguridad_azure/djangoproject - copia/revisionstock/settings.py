import os
from pathlib import Path

# python-dotenv carga el archivo .env en variables de entorno reales.
# Esto evita tener credenciales (claves, passwords, connection strings) escritas en el código.
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env(key, default=None, required=False):
    """Helper para leer variables de entorno con valor por defecto opcional."""
    value = os.getenv(key, default)
    if required and not value:
        raise RuntimeError(f"Falta la variable de entorno obligatoria: {key}")
    return value


def env_bool(key, default=False):
    value = os.getenv(key)
    if value is None:
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(key, default=''):
    value = os.getenv(key, default)
    return [item.strip() for item in value.split(',') if item.strip()]


# ─── SEGURIDAD BÁSICA ──────────────────────────────────────────────────
# La SECRET_KEY NUNCA debe quedar hardcodeada ni subirse a un repositorio.
# Se define en el archivo .env (ver .env.example).
SECRET_KEY = env('DJANGO_SECRET_KEY', required=True)

# DEBUG debe estar en False en producción. Se controla por entorno, nunca a mano en el código.
DEBUG = env_bool('DJANGO_DEBUG', default=False)

ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', default='localhost,127.0.0.1')

# Si la app corre detrás de un proxy/load balancer (Nginx) que termina SSL,
# Django necesita saber que la conexión original era HTTPS.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'stock',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'revisionstock.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'revisionstock.wsgi.application'

# ─── BASE DE DATOS (PostgreSQL en Oracle Cloud, vía SSL) ───────────────
# Para desarrollo local sin .env configurado, cae a sqlite automáticamente.
if env('DB_ENGINE', default='sqlite') == 'postgres':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': env('DB_NAME', required=True),
            'USER': env('DB_USER', required=True),
            'PASSWORD': env('DB_PASSWORD', required=True),
            'HOST': env('DB_HOST', required=True),
            'PORT': env('DB_PORT', default='5432'),
            'OPTIONS': {
                'sslmode': env('DB_SSLMODE', default='require'),
            },
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# ─── VALIDACIÓN DE CONTRASEÑAS ──────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
     'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ─── LOGIN / SESIONES ───────────────────────────────────────────────────
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'

SESSION_COOKIE_AGE = 60 * 60 * 4  # 4 horas
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True

# Estas dos quedan en False cuando DEBUG=True (HTTP local) y se activan solas en producción.
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_HTTPONLY = True

# ─── CABECERAS DE SEGURIDAD HTTP ────────────────────────────────────────
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

if not DEBUG:
    # Solo se fuerzan en producción para no romper el desarrollo local en HTTP.
    SECURE_SSL_REDIRECT = env_bool('DJANGO_SECURE_SSL_REDIRECT', default=True)
    SECURE_HSTS_SECONDS = 31536000  # 1 año
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ─── AZURE BLOB STORAGE (fotos de productos) ────────────────────────────
# Credenciales y nombres de recursos siempre desde variables de entorno.
AZURE_STORAGE_CONNECTION_STRING = env('AZURE_STORAGE_CONNECTION_STRING', default='')
AZURE_STORAGE_CONTAINER = env('AZURE_STORAGE_CONTAINER', default='product-images')
# Minutos de validez de cada URL firmada (SAS) que se entrega para ver una foto.
AZURE_SAS_EXPIRY_MINUTES = int(env('AZURE_SAS_EXPIRY_MINUTES', default='15'))
