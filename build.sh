#!/usr/bin/env bash
# exit on error
set -o errexit

echo "=== Building React Frontend ==="
cd Bingo-frontemd
npm ci
npm run lint
npm test
npm run build
cd ..

echo "=== Installing Python Backend Dependencies ==="
pip install -r Bingo-backend/requirements.txt

echo "=== Running Django Collectstatic ==="
python Bingo-backend/manage.py collectstatic --noinput

echo "=== Running Django Migrations ==="
python Bingo-backend/manage.py migrate --noinput

echo "=== Build Complete ==="
