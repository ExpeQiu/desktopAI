from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import DATA_DIR, ROOT, settings
from backend.logger import get_logger
from backend.store import init as init_store, status as store_status
from backend.routes import chat, cues, head, health, journal, maintain, quotes, recurring, reminders, scenes, tools

log = get_logger("ox-steward")

app = FastAPI(title="ox-steward", version="0.1.1")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*", "null", "http://127.0.0.1:8765"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(scenes.router)
app.include_router(chat.router)
app.include_router(quotes.router)
app.include_router(reminders.router)
app.include_router(recurring.router)
app.include_router(cues.router)
app.include_router(tools.router)
app.include_router(head.router)
app.include_router(journal.router)
app.include_router(maintain.router)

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
