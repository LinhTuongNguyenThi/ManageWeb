
import os
from pathlib import Path

from dotenv import load_dotenv


# =====================================================
# 1. BASE DIRECTORY AND ENVIRONMENT
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# =====================================================
# 2. SECURITY
# =====================================================

# Giữ nguyên SECRET_KEY hiện tại trong settings.py
SECRET_KEY = 'django-insecure-wbk=&$3ccopg)j@ez@o-=25oodecg-(wq=+)oqk@4c85t5v6h*'

# Đọc DEBUG từ .env, mặc định True
DEBUG = os.getenv('DEBUG', 'True').lower() == 'true'

# Đọc ALLOWED_HOSTS từ .env
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        'ALLOWED_HOSTS',
        'localhost,127.0.0.1'
    ).split(',')
    if host.strip()
]


# =====================================================
# 3. APPLICATION DEFINITION
# =====================================================

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # VetClinic applications
    'accounts.apps.AccountsConfig',
    'pets',
    'appointments',
    'medical',
    'inventory',
    'billing',
    'archive',
    'data_import',
]


# =====================================================
# 4. MIDDLEWARE
# =====================================================

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


# =====================================================
# 5. URL AND WSGI
# =====================================================

ROOT_URLCONF = 'config.urls'

WSGI_APPLICATION = 'config.wsgi.application'


# =====================================================
# 6. TEMPLATES
# =====================================================

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',

        'DIRS': [
            BASE_DIR / 'templates',
        ],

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


# =====================================================
# 7. DATABASE - POSTGRESQL
# =====================================================

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST', 'localhost'),
        'PORT': os.getenv('DB_PORT', '5432'),

        'CONN_MAX_AGE': 60,
    }
}


# =====================================================
# 8. PASSWORD VALIDATION
# =====================================================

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


# =====================================================
# 9. INTERNATIONALIZATION
# =====================================================

LANGUAGE_CODE = 'vi'

TIME_ZONE = 'Asia/Ho_Chi_Minh'

USE_I18N = True

USE_TZ = True


# =====================================================
# 10. STATIC FILES
# =====================================================

STATIC_URL = '/static/'

STATICFILES_DIRS = [
    BASE_DIR / 'static',
]


# =====================================================
# 11. MEDIA FILES - UPLOADED FILES
# =====================================================

MEDIA_URL = '/media/'

MEDIA_ROOT = BASE_DIR / 'media'


# =====================================================
# 12. LARGE FILE UPLOAD CONFIGURATION
# =====================================================

# File lớn hơn 10MB sẽ được Django chuyển sang lưu tạm trên ổ đĩa
# thay vì giữ toàn bộ trong RAM.
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# Giới hạn dữ liệu POST không bao gồm nội dung file upload.
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

# Số lượng file upload tối đa trong một request.
DATA_UPLOAD_MAX_NUMBER_FILES = 10

# =====================================================
# 11. DEFAULT PRIMARY KEY
# =====================================================

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# =====================================================
# 12. EMAIL CONFIGURATION - BREVO SMTP
# =====================================================

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

EMAIL_HOST = os.getenv(
    'EMAIL_HOST',
    'smtp-relay.brevo.com'
)

EMAIL_PORT = int(
    os.getenv('EMAIL_PORT', '587')
)

EMAIL_USE_TLS = (
    os.getenv('EMAIL_USE_TLS', 'True').lower() == 'true'
)

EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')

EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')

DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL')


# =====================================================
# 13. SESSION AND COOKIE SECURITY
# =====================================================

SESSION_COOKIE_HTTPONLY = True

SESSION_COOKIE_SAMESITE = 'Lax'

CSRF_COOKIE_SAMESITE = 'Lax'


# =====================================================
# 14. BROWSER SECURITY
# =====================================================

SECURE_CONTENT_TYPE_NOSNIFF = True

X_FRAME_OPTIONS = 'DENY'
