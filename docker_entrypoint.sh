#!/bin/sh
set -e

python manage.py migrate --noinput

USER_COUNT=$(python -c "import os, django; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); django.setup(); from django.contrib.auth import get_user_model; print(get_user_model().objects.count())")
if [ "$USER_COUNT" = "0" ]; then
    python manage.py seed_demo
fi

exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:${PORT:-7860} \
    --workers 1 \
    --threads 4 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
