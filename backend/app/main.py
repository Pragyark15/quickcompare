import asyncio
import contextlib
import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .config import BACKEND_DIR, settings
from .database import Base, SessionLocal, engine
from .pipeline.runner import refresh_all
from .routers import admin, auth, compare, shop, vendor
from .seed import ensure_platforms, seed

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("quickcompare")
FRONTEND = BACKEND_DIR.parent / "frontend" / "dist"


def run_refresh():
    with SessionLocal() as db:
        refresh_all(db)


async def scheduler():
    """Refresh prices every REFRESH_MINUTES. Run one instance only (see README)."""
    while True:
        await asyncio.sleep(settings.refresh_minutes * 60)
        try:
            await asyncio.to_thread(run_refresh)
        except Exception:
            log.exception("Scheduled refresh failed")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        ensure_platforms(db)
        if settings.seed_demo_data:
            seed(db)
    task = asyncio.create_task(scheduler()) if settings.refresh_minutes > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="QuickCompare API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(Exception)
async def unhandled(request: Request, error: Exception):
    log.error("Unhandled error on %s", request.url.path, exc_info=error)
    return JSONResponse({"detail": "Something went wrong on the server"}, status_code=500)


for module in (auth, compare, shop, vendor, admin):
    app.include_router(module.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


# Serve the built React app (frontend/dist) from the same server.
@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/") or not FRONTEND.exists():
        raise HTTPException(404, "Not found")
    file = (FRONTEND / path).resolve()
    if path and file.is_file() and file.is_relative_to(FRONTEND.resolve()):
        return FileResponse(file)
    return FileResponse(FRONTEND / "index.html")
