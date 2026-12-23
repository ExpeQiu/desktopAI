from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import DATA_DIR, ROOT, settings
from backend.logger import get_logger
from backend.store import init as init_store, status as store_status
from backend.routes import chat, cues, head, health, journal, maintain, quotes, recurring, reminders, scenes, tools

log = get_logger("desktopticker")

app = FastAPI(title="DesktopTicker", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*", "null", "http://127.0.0.1:8765", "http://127.0.0.1:8768"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for _router in (
    health,
    quotes,
    reminders,
    recurring,
    journal,
    chat,
    cues,
    head,
    scenes,
    tools,
    maintain,
):
    app.include_router(_router.router)


overlay_dir = ROOT / "overlay" / "renderer"
if overlay_dir.exists():
    app.mount("/overlay", StaticFiles(directory=str(overlay_dir), html=True), name="overlay")


@app.middleware("http")
async def no_cache_overlay(request, call_next):
    resp = await call_next(request)
    if request.url.path.startswith("/overlay"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.on_event("startup")
async def on_startup():
    kind = init_store()
    log.info(
        "startup",
        extra={
            "backend": settings.steward_backend,
            "run_id": "boot",
            "data_dir": str(DATA_DIR),
            "skill_name": kind,
        },
    )
    log.info("store_ready", extra={"run_id": "store", "skill_name": store_status().get("store")})
