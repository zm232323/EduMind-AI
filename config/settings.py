"""
Django settings for EduMind AI project.
"""

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env if present
load_dotenv(BASE_DIR / '.env')

# Cloud host detection (Hugging Face Spaces / Render)
IS_HF_SPACE = bool(os.getenv('SPACE_ID'))
IS_RENDER = bool(os.getenv('RENDER'))
IS_CLOUD_DEPLOY = IS_HF_SPACE or IS_RENDER

# Core security & debug settings
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY') or (
    secrets.token_urlsafe(50) if IS_CLOUD_DEPLOY else 'django-insecure-dev-placeholder-change-me'
)
DEBUG = os.getenv('DJANGO_DEBUG', 'False' if IS_CLOUD_DEPLOY else 'True').lower() in ('1', 'true', 'yes')

default_hosts = '127.0.0.1,localhost'
if IS_HF_SPACE:
    default_hosts += ',.hf.space'
if IS_RENDER:
    default_hosts += ',.onrender.com'
    render_host = os.getenv('RENDER_EXTERNAL_HOSTNAME', '').strip()
    if render_host:
        default_hosts += f',{render_host}'

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv('DJANGO_ALLOWED_HOSTS', default_hosts).split(',')
    if host.strip()
]

default_csrf = []
if IS_HF_SPACE:
    default_csrf.extend(['https://*.hf.space', 'https://huggingface.co'])
if IS_RENDER:
    default_csrf.append('https://*.onrender.com')
    render_host = os.getenv('RENDER_EXTERNAL_HOSTNAME', '').strip()
    if render_host:
        default_csrf.append(f'https://{render_host}')

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', ','.join(default_csrf)).split(',')
    if origin.strip()
]

if IS_CLOUD_DEPLOY or os.getenv('DJANGO_USE_PROXY_SSL', 'False').lower() in ('1', 'true', 'yes'):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

if IS_HF_SPACE:
    # Allow Django session & CSRF cookies inside Hugging Face's embedded Space iframe
    SESSION_COOKIE_SAMESITE = 'None'
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SAMESITE = 'None'
    CSRF_COOKIE_SECURE = True
elif IS_RENDER:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # EduMind AI apps
    'apps.accounts',
    'apps.dashboard',
    'apps.quizzes',
    'apps.ml',
    'apps.deep_learning',
    'apps.genai',
    'apps.agent',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
]

if not IS_HF_SPACE:
    MIDDLEWARE.append('django.middleware.clickjacking.XFrameOptionsMiddleware')

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Database (SQLite)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images, 3D)
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}

# Project directories for AI/ML artifacts
DATA_DIR = BASE_DIR / 'data'
MODELS_DIR = BASE_DIR / 'models'

# Generative AI configuration (loaded from .env; never hardcode keys)
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY') or os.getenv('GENAI_API_KEY', '')
GEMINI_MODEL = os.getenv('GEMINI_MODEL') or os.getenv('GENAI_MODEL', 'gemini-3.1-flash-lite')
GENAI_API_KEY = GEMINI_API_KEY
GENAI_MODEL = GEMINI_MODEL

# Custom User Model & Auth Redirects
AUTH_USER_MODEL = 'accounts.User'
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'accounts:post_login_redirect'
LOGOUT_REDIRECT_URL = 'dashboard:home'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
