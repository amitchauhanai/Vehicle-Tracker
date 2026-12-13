import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal, get_db
from app.errors import install_error_handlers
from app.middleware import install_request_logging
from app.routers import analytics, cameras, detections, live, snapshots, tracking, vehicles
from app.routers import map as map_routes
from app.utils.security import check_configuration
from app.websocket.watcher import watch_camera_status

settings = get_settings()

logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("vehicle_tracking")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the server starts, and once when it stops."""
    check_configuration(settings)  # refuses to start in production with a weak API key

    if not hasattr(app.state, "session_factory"):
        app.state.session_factory = SessionLocal  # tests replace this with a test database

    watcher = None
    interval = settings.status_check_interval_seconds
    if interval > 0 and getattr(app.state, "run_status_watcher", True):
        watcher = asyncio.create_task(watch_camera_status(app, interval))

    yield  # the application runs here

    if watcher is not None:
        watcher.cancel()
        with suppress(asyncio.CancelledError):
            await watcher


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Backend API for multi-camera vehicle detection, counting and tracking.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
install_error_handlers(app)
install_request_logging(app)

app.include_router(cameras.router)
app.include_router(snapshots.router)
app.include_router(vehicles.router)
app.include_router(detections.router)
app.include_router(tracking.router)
app.include_router(analytics.router)
app.include_router(map_routes.router)
app.include_router(live.router)


@app.get("/", tags=["General"])
def welcome():
    return {"message": f"Welcome to {settings.app_name}", "docs": "/docs"}


@app.get("/health", tags=["General"])
def health(db: Session = Depends(get_db)):
    """200 when the database answers, 503 when it does not (monitoring tools look at the status code)."""
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except SQLAlchemyError:
        logger.error("Health check: database unreachable")
        return JSONResponse(
            status_code=503, content={"status": "degraded", "database": "unreachable"}
        )