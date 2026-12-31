from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, insights, meta, records, users
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

settings = get_settings()
setup_logging(settings.log_level)

app = FastAPI(
    title="LOOPIN API",
    version="1.0.0",
    docs_url=None if settings.is_production else "/api/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/api/openapi.json",
)
register_error_handlers(app)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith("/api/") and not request.url.path.startswith("/api/docs"):
        response.headers["Cache-Control"] = "no-store"
    return response


for router in (auth.router, users.router, meta.router, records.router, insights.router):
    app.include_router(router, prefix="/api/v1")

# In development FastAPI also serves the frontend, so both share one origin (no CORS).
# This must stay last: it catches every path the API did not.
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
