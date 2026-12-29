#!/bin/sh
set -eu
if [ -n "${BINGO_SECRET_A:-}" ]; then
  export SECRET_KEY="${BINGO_SECRET_A}${BINGO_SECRET_B:?Missing second secret}"
  unset BINGO_SECRET_A BINGO_SECRET_B
fi
python manage.py check
python manage.py collectstatic --noinput --verbosity 0
python manage.py migrate --noinput
exec daphne -b 0.0.0.0 -p "${PORT:-8000}" -v 0 config.asgi:application
