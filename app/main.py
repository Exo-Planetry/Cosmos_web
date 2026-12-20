import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from app.api.archive_routes import archive_router
from app.api.data_routes import data_router
from app.api.routes import router
from app.api.space_routes import space_router
from app.core.config import APP_VERSION, CORS_ORIGINS
from app.db.database import engine, init_db
from app.db.seed import seed_reference

logger = logging.getLogger(__name__)
BASE_DIR = Path(__file__).resolve().parent.parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        seeded = seed_reference()
        if seeded:
            logger.info("Seeded %s reference exoplanets", seeded)
    except Exception:
        logger.exception("Reference seeding failed during startup")
    yield


app = FastAPI(
    title="COSMOS",
    version=APP_VERSION,
    description="Scientific exoplanet research platform",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

allow_creds = "*" not in CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=allow_creds,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(space_router)
app.include_router(archive_router)
app.include_router(data_router)


@app.get("/health/live", tags=["Health"])
async def health_live():
    return {"status": "alive", "version": APP_VERSION}


@app.get("/health/ready", tags=["Health"])
async def health_ready():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected", "version": APP_VERSION}
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "unavailable", "version": APP_VERSION},
        )

# Serve static built files from React frontend
frontend_dist = (BASE_DIR / "frontend" / "dist").resolve()
if frontend_dist.exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.api_route("/{path_name:path}", methods=["GET"])
    async def catch_all(request: Request, path_name: str):
        if path_name == "api" or path_name.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        if path_name:
            candidate = (frontend_dist / path_name).resolve()
            if str(candidate).startswith(str(frontend_dist)) and candidate.is_file():
                return FileResponse(candidate)
        index_file = frontend_dist / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        raise HTTPException(status_code=404, detail="Frontend not built")
