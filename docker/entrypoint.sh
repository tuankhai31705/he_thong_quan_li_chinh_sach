#!/bin/sh
set -eu
case "${1:-web}" in
  web)
    python manage.py migrate --noinput
    python manage.py collectstatic --noinput
    exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers "${GUNICORN_WORKERS:-3}" \
      --access-logfile - --forwarded-allow-ips="*"
    ;;
  scheduler)
    exec python manage.py run_scheduler
    ;;
  *)
    exec "$@"
    ;;
esac
