from pathlib import Path
import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / '.env')
DEBUG = env('DEBUG')
SECRET_KEY = env('SECRET_KEY')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])
REDIS_URL = env('REDIS_URL', default='').strip()
if REDIS_URL:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {
                'hosts': [REDIS_URL],
                'prefix': env('REDIS_CHANNEL_PREFIX', default='pc-shop'),
            },
        },
    }
elif DEBUG:
    CHANNEL_LAYERS = {'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}}
else:
    raise ImproperlyConfigured('REDIS_URL is required when DEBUG=False.')
INSTALLED_APPS = [
    'daphne',
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'accounts', 'core', 'chat',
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
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'], 'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
    ]},
}]
WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3',
                         'OPTIONS': {'transaction_mode': 'IMMEDIATE', 'timeout': 20}}}
AUTH_USER_MODEL = 'accounts.User'
AUTH_PASSWORD_VALIDATORS = [{'NAME': f'django.contrib.auth.password_validation.{name}'} for name in (
    'UserAttributeSimilarityValidator', 'MinimumLengthValidator',
    'CommonPasswordValidator', 'NumericPasswordValidator',
)]
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'core:home'
LANGUAGE_CODE = 'fa'
TIME_ZONE = 'Asia/Tehran'
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
AD_IMAGE_MAX_WIDTH = env.int('AD_IMAGE_MAX_WIDTH', default=6000)
AD_IMAGE_MAX_HEIGHT = env.int('AD_IMAGE_MAX_HEIGHT', default=6000)
AD_IMAGE_MAX_PIXELS = env.int('AD_IMAGE_MAX_PIXELS', default=24000000)
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
OTP_TTL_SECONDS = env.int('OTP_TTL_SECONDS', default=120)
OTP_MAX_ATTEMPTS = env.int('OTP_MAX_ATTEMPTS', default=5)
OTP_REQUEST_WINDOW_SECONDS = env.int('OTP_REQUEST_WINDOW_SECONDS', default=600)
OTP_PHONE_REQUEST_LIMIT = env.int('OTP_PHONE_REQUEST_LIMIT', default=3)
OTP_IP_REQUEST_LIMIT = env.int('OTP_IP_REQUEST_LIMIT', default=20)
OTP_SIGNUP_TTL_SECONDS = env.int('OTP_SIGNUP_TTL_SECONDS', default=600)
OTP_SENDER = env('OTP_SENDER', default='accounts.delivery.console_sender' if DEBUG else 'accounts.delivery.disabled_sender')
OTP_SMS_TIMEOUT_SECONDS = env.float('OTP_SMS_TIMEOUT_SECONDS', default=5.0)
OTP_SMS_URL = env('OTP_SMS_URL', default='')
OTP_SMS_API_KEY = env('OTP_SMS_API_KEY', default='')

# Keep local OTP delivery visible through the server console on both WSGI and ASGI.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'otp_console': {
            'class': 'logging.StreamHandler',
            'stream': 'ext://sys.stderr',
            'filters': ['require_debug_true'],
        },
    },
    'filters': {
        'require_debug_true': {'()': 'django.utils.log.RequireDebugTrue'},
    },
    'loggers': {
        'accounts.delivery': {
            'handlers': ['otp_console'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}
