from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, inspect, text

from app.api.auth_routes import auth_router
from app.api.routes import router
from app.core.config import settings
from app.core.security import hash_password
from app.database.session import Base, SessionLocal, engine
from app.models.models import AppUser


def _ensure_student_columns():
    """Safely add new columns to existing SQLite/PostgreSQL deployments."""
    inspector = inspect(engine)
    if "students" not in inspector.get_table_names():
        return
    existing_cols = {c["name"] for c in inspector.get_columns("students")}
    new_cols = {
        "codechef_username": "VARCHAR(80)",
        "leetcode_username": "VARCHAR(80)",
        "teacher_id": "INTEGER",
        "owner_user_id": "INTEGER",
    }
    with engine.begin() as conn:
        for col, col_type in new_cols.items():
            if col not in existing_cols:
                conn.execute(text(f"ALTER TABLE students ADD COLUMN {col} {col_type}"))


def _seed_default_accounts():
    """Ensure starter admin, multiple teachers, and demo user accounts exist."""
    db = SessionLocal()
    try:
        def ensure_user(name: str, email: str, password: str, role: str, teacher_id=None) -> AppUser:
            existing = db.query(AppUser).filter(func.lower(AppUser.email) == email.lower()).first()
            if existing:
                return existing
            user = AppUser(
                name=name,
                email=email.lower(),
                password_hash=hash_password(password),
                role=role,
                teacher_id=teacher_id,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            return user

        ensure_user("Admin", "admin@codetrack.com", "admin123", "admin")
        t1 = ensure_user("Default Teacher", "teacher@codetrack.com", "teacher123", "teacher")
        ensure_user("Teacher 2", "teacher2@codetrack.com", "teacher123", "teacher")
        ensure_user("Teacher 3", "teacher3@codetrack.com", "teacher123", "teacher")
        ensure_user("Demo Student", "user@codetrack.com", "user123", "user", teacher_id=t1.id)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_student_columns()
    _seed_default_accounts()
    yield


app = FastAPI(
    title="CodeTrack — Competitive Programming Progress Tracker",
    version="1.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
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
