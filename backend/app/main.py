from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text

from app.api.routes import router
from app.core.config import settings
from app.database.session import Base, engine


def _ensure_student_columns():
    """Safely add new platform username columns to existing deployments."""
    inspector = inspect(engine)
    if "students" not in inspector.get_table_names():
        return
    existing_cols = {c["name"] for c in inspector.get_columns("students")}
    new_cols = ["codechef_username", "leetcode_username"]
    with engine.begin() as conn:
        for col in new_cols:
            if col not in existing_cols:
                conn.execute(text(f"ALTER TABLE students ADD COLUMN {col} VARCHAR(80)"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_student_columns()
    yield


app = FastAPI(
    title="CodeTrack — Competitive Programming Progress Tracker",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

# Serve built React frontend when deployed as a single free web service
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
