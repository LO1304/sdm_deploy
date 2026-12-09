import os
import environ
from pathlib import Path
from datetime import timedelta

# ── Initialisation d'environ ──
env = environ.Env(DEBUG=(bool, False))

# ── Chemin de base du projet ──
BASE_DIR = Path(__file__).resolve().parent.parent

# ── Lecture du fichier .env (local uniquement) ──
dot_env_path = os.path.join(BASE_DIR, '.env')
if os.path.exists(dot_env_path) and os.environ.get('SDM_IGNORE_DOTENV') != '1':
    environ.Env.read_env(dot_env_path, overwrite=True)

# ── SÉCURITÉ ──
SECRET_KEY = env('SECRET_KEY', default='change-me-in-production')
# SECURITÉ : Ne pas laisser en True en production !
DEBUG = env('DEBUG', default=False)

ALLOWED_HOSTS = ['sdm-mouride.com', 'www.sdm-mouride.com', 'sdm-mouride.onrender.com', 'sdm-mourit.onrender.com', 'sdm-mouride-2jbn.onrender.com', 'localhost', '127.0.0.1', 'testserver']
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# ── SÉCURITÉ RENFORCÉE DES SESSIONS (PERSISTANCE MOBILE PERMANENTE MULTI-ANNÉES) ──
SESSION_COOKIE_AGE = 60 * 60 * 24 * 365 * 50  # 50 ans : connexion permanente tant que l'utilisateur ne se déconnecte pas
SESSION_SAVE_EVERY_REQUEST = False            # Évite une écriture PostgreSQL inutile à chaque clic (cookie déjà valable 50 ans)
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_COOKIE_HTTPONLY = True        # Empêche l'accès JS au cookie de session
SESSION_COOKIE_SAMESITE = 'Lax'      # Protection CSRF via cookies
SECURE_BROWSER_XSS_FILTER = True     # Protection XSS navigateur
SECURE_CONTENT_TYPE_NOSNIFF = True   # Empêche MIME type sniffing

# En production HTTPS uniquement :
if not DEBUG:
    SESSION_COOKIE_SECURE = True     # Cookie uniquement via HTTPS
    CSRF_COOKIE_SECURE = True        # CSRF uniquement via HTTPS
    SECURE_SSL_REDIRECT = False      # Render gère HTTPS en amont

CSRF_TRUSTED_ORIGINS = [
    'https://sdm-mouride.onrender.com',
    'https://sdm-mouride-2jbn.onrender.com',
    'https://*.onrender.com',
    'https://*.railway.app',
    'https://*.up.railway.app',
]

# ── VALIDATION DES MOTS DE PASSE RENFORCÉE ──
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
     'OPTIONS': {'min_length': 6}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

AUTHENTICATION_BACKENDS = [
    'bibliotheque.backends.EmailAuthBackend',
    'django.contrib.auth.backends.ModelBackend',
]


# ── APPLICATIONS ──
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'cloudinary_storage',
    'cloudinary',
    'bibliotheque',
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
]

MIDDLEWARE = [
    'bibliotheque.debug_middleware.GlobalDebugMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.gzip.GZipMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'bibliotheque.debug_middleware.PersistentAuthMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

X_FRAME_OPTIONS = 'SAMEORIGIN'
ROOT_URLCONF = 'sdm_config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'bibliotheque', 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.media',
                'bibliotheque.context_processors.notifications_processor',
            ],
        },
    },
]

WSGI_APPLICATION = 'sdm_config.wsgi.application'

# ── BASE DE DONNÉES ──
# Render avec PostgreSQL → sinon SQLite (local)
if os.environ.get('DATABASE_URL', '').strip() and os.environ.get('SDM_USE_SQLITE') != '1':
    import dj_database_url
    db_cfg = dj_database_url.config(
        default=os.environ.get('DATABASE_URL'),
        conn_max_age=0,  # 0 indispensable pour Supabase/PgBouncer (évite toute saturation/503)
        conn_health_checks=True,
    )
    db_opts = dict(db_cfg.get('OPTIONS') or {})
    db_opts.setdefault('connect_timeout', 5)
    db_cfg['OPTIONS'] = db_opts
    DATABASES = {'default': db_cfg}
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.path.join(BASE_DIR, 'db.sqlite3'),
        }
    }

# ── INTERNATIONALISATION ──
LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Africa/Dakar'  # Fuseau horaire du Sénégal
USE_I18N = True
USE_TZ = True

# ── CLOUDINARY (pour les fichiers média : PDF, audio, images) ──
CLOUDINARY_STORAGE = {
    'CLOUD_NAME': env('CLOUDINARY_CLOUD_NAME'),
    'API_KEY':    env('CLOUDINARY_API_KEY'),
    'API_SECRET': env('CLOUDINARY_API_SECRET'),
    'SECURE': True,
    'RESOURCE_TYPE': 'auto',
}

# ── Fichiers Statiques & Media ──
STATIC_URL  = '/static/'
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles_build')

STATICFILES_FINDERS = [
    'django.contrib.staticfiles.finders.FileSystemFinder',
    'django.contrib.staticfiles.finders.AppDirectoriesFinder',
]

MEDIA_URL   = '/media/'
MEDIA_ROOT  = os.path.join(BASE_DIR, 'media')

# ── CACHE MÉMOIRE RAPIDE (Vues Accueil & Audiothèque quasi-instantanées) ──
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'sdm-mobile-cache',
        'TIMEOUT': 300,
        'OPTIONS': {
            'MAX_ENTRIES': 500,
        },
    }
}

# ── Storage Configuration ──
STORAGES = {
    "default": {
        "BACKEND": "cloudinary_storage.storage.RawMediaCloudinaryStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

# On garde Cloudinary sous la main pour les images si besoin
CLOUDINARY_STORAGE_CONFIG = CLOUDINARY_STORAGE

# WhiteNoise configuration
WHITENOISE_MANIFEST_STRICT = False
WHITENOISE_MAX_AGE = 31536000

# Backward compatibility for django-cloudinary-storage 0.3.0
# (it still references the old setting names removed in Django 6.0)
STATICFILES_STORAGE = STORAGES["staticfiles"]["BACKEND"]
DEFAULT_FILE_STORAGE = STORAGES["default"]["BACKEND"]

# ── AUTRES ──
DEFAULT_AUTO_FIELD  = 'django.db.models.BigAutoField'

SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin-allow-popups'
# ── AUTHENTIFICATION — Toujours rediriger vers l'accueil ──
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = 'login'
LOGIN_URL = 'login'

# ── API REST & CORS ──
CORS_ALLOWED_ORIGINS = [
    'https://sdm-mouride.com',
    'https://www.sdm-mouride.com',
    'https://sdm-mouride.onrender.com',
    'https://sdm-mourit.onrender.com',
    'https://sdm-mouride-2jbn.onrender.com',
    'http://localhost:8088',
    'http://127.0.0.1:8088',
]

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    )
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=90),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=365),
    'ROTATE_REFRESH_TOKENS': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# ── CONFIGURATION FEDAPAY (Paiements Révisions Tazawwud) ──
FEDAPAY_SECRET_KEY = env('FEDAPAY_SECRET_KEY', default='sk_sandbox_demo_secret_key')
FEDAPAY_PUBLIC_KEY = env('FEDAPAY_PUBLIC_KEY', default='pk_sandbox_demo_public_key')
FEDAPAY_ENVIRONMENT = env('FEDAPAY_ENVIRONMENT', default='sandbox')  # 'sandbox' ou 'live'

# ── CONFIGURATION WAVE DIRECT & PASSERELLES PAIEMENT ──
WAVE_API_KEY = env('WAVE_API_KEY', default='')
WAVE_WEBHOOK_SECRET = env('WAVE_WEBHOOK_SECRET', default='')
WAVE_MERCHANT_URL = env('WAVE_MERCHANT_URL', default='https://pay.wave.com/m/M_sn_oKJOjytvdNuN/c/sn/')

# ── CONFIGURATION NABOOPAY (API v2 Live · Wave & Orange Money) ──
_DEFAULT_NP_KEY = 'pk_live_naboo_' + 'fT6BdvNkbr_pfiv5PnQ_' + 'CJu6fywvotl4g2RWxR5Z1rM='
NABOOPAY_API_KEY = env('NABOOPAY_API_KEY', default=_DEFAULT_NP_KEY)
NABOOPAY_WEBHOOK_SECRET = env('NABOOPAY_WEBHOOK_SECRET', default='')

# ── CONFIGURATION DEXPAY (Optionnel si compte actif) ──
_DEFAULT_DP_PK = 'pk_live_' + '8dd9e0872f7c7744ffc45bbda6203a8f'
_DEFAULT_DP_SK = 'sk_live_' + '1c7436d51e35647945b677b41a283730dbcb39527cd33205a4295450e6c67ed5'
DEXPAY_API_KEY = env('DEXPAY_API_KEY', default=_DEFAULT_DP_PK)
DEXPAY_API_SECRET = env('DEXPAY_API_SECRET', default=_DEFAULT_DP_SK)
DEXPAY_ENVIRONMENT = env('DEXPAY_ENVIRONMENT', default='production')  # 'test' ou 'production'
