#!/usr/bin/env bash
set -euo pipefail

echo "Waiting for database readiness..."
python - <<'PY'
import os
import time
from sqlalchemy import create_engine, text

url = os.environ.get("DATABASE_URL", "")
if url and not url.startswith("sqlite"):
    engine = create_engine(url, pool_pre_ping=True)
    for attempt in range(30):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            print("Database connection established.")
            break
        except Exception as exc:
            print(f"DB not ready (attempt {attempt + 1}/30): {exc}")
            time.sleep(2)
    else:
        raise SystemExit("Timed out waiting for database.")
PY

echo "Applying Alembic database migrations..."
flask db upgrade

if [ "${RUN_SEED:-false}" = "true" ]; then
    echo "Ensuring default admin user..."
    flask seed
fi

echo "Starting application server..."
exec "$@"
