FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Libraries first, so code changes don't reinstall them on every build.
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# main.py expects the frontend folder to sit beside the backend folder.
COPY backend /app/backend
COPY frontend /app/frontend
WORKDIR /app/backend

# Don't run the app as root.
RUN useradd --system --no-create-home loopin
USER loopin

EXPOSE 8000
# Apply database migrations, then start the server.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
