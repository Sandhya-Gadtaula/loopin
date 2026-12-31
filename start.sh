#!/usr/bin/env bash
# One command to run LOOPIN:  bash start.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/backend"

if [ ! -f .env ]; then
  SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
  printf 'ENVIRONMENT=development\nDATABASE_URL=postgresql://loopin:loopin@localhost:5433/loopin\nSECRET_KEY=%s\n' "$SECRET" > .env
fi

# The default settings use a PostgreSQL container. To use your own database, edit backend/.env.
if grep -q "localhost:5433/loopin" .env; then
  if ! command -v docker >/dev/null; then
    echo "Docker was not found. Install Docker, or put your own DATABASE_URL in backend/.env"; exit 1
  fi
  echo "Starting the database..."
  docker start loopin-db >/dev/null 2>&1 || docker run -d --name loopin-db \
    -e POSTGRES_USER=loopin -e POSTGRES_PASSWORD=loopin -e POSTGRES_DB=loopin \
    -p 127.0.0.1:5433:5432 -v loopin-data:/var/lib/postgresql/data postgres:16 >/dev/null
  for _ in $(seq 60); do
    docker exec loopin-db pg_isready -h 127.0.0.1 -U loopin >/dev/null 2>&1 && break
    sleep 1
  done
fi

echo "Installing what LOOPIN needs (the first time takes a few minutes)..."
[ -d .venv ] || python3 -m venv .venv
PY=.venv/bin; [ -d "$PY" ] || PY=.venv/Scripts
"$PY"/python -m pip install -q -r requirements.txt
"$PY"/python -m alembic upgrade head

echo
echo "LOOPIN is running on port 8000. Keep this terminal open. Press Ctrl+C to stop."
exec "$PY"/python -m uvicorn app.main:app --port 8000
