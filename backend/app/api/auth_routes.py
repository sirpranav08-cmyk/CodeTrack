from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import (
    MIN_PASSWORD_LENGTH,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.database.session import get_db
from app.models.models import AppUser, Student
from app.services.import_service import _extract_handle
from app.services.target_service import seed_default_targets_for_student

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: Literal["admin", "teacher", "user"]
    teacher_id: Optional[int] = None
    teacher_name: Optional[str] = None
    student_count: int = 0


class TeacherPublicOut(BaseModel):
    id: int
    name: str
    email: str


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=MIN_PASSWORD_LENGTH, max_length=128)
    role: Literal["admin", "teacher", "user"] = "user"
    teacher_id: Optional[int] = None
    leetcode_profile: Optional[str] = None
    codechef_profile: Optional[str] = None
    atcoder_profile: Optional[str] = None
    codeforces_profile: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Name cannot be empty.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned or "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Please provide a valid email address.")
        return cleaned


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)
    role: Optional[Literal["admin", "teacher", "user"]] = None
    teacher_id: Optional[int] = None

    @field_validator("email")
    @classmethod
    def strip_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not cleaned:
            raise ValueError("Email cannot be empty.")
        return cleaned


class AssignTeacherRequest(BaseModel):
    teacher_id: Optional[int] = None


class CreateTeacherRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=MIN_PASSWORD_LENGTH, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_teacher_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Teacher name cannot be empty.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_teacher_email(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned or "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Please provide a valid email address.")
        return cleaned


def _serialize_user(db: Session, u: AppUser) -> UserOut:
    teacher_name = None
    if u.teacher_id:
        t = db.query(AppUser).filter(AppUser.id == u.teacher_id).first()
        teacher_name = t.name if t else None
    student_count = 0
    if u.role == "teacher":
        student_count = db.query(func.count(Student.id)).filter(Student.teacher_id == u.id).scalar() or 0
    return UserOut(
        id=u.id,
        name=u.name,
        email=u.email,
        role=u.role,
        teacher_id=u.teacher_id,
        teacher_name=teacher_name,
        student_count=student_count,
    )


def _check_handle_conflicts(
    db: Session,
    ac_handle: Optional[str],
    cf_handle: Optional[str],
    cc_handle: Optional[str],
    lc_handle: Optional[str],
):
    checks = [
        ("AtCoder", Student.atcoder_username, ac_handle),
        ("Codeforces", Student.codeforces_username, cf_handle),
        ("CodeChef", Student.codechef_username, cc_handle),
        ("LeetCode", Student.leetcode_username, lc_handle),
    ]
    for label, col, value in checks:
        if value:
            if db.query(Student).filter(func.lower(col) == value.lower()).first():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"{label} username '{value}' is already registered.",
                )


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[AppUser]:
    # Missing header -> unauthenticated (None)
    if not authorization:
        return None
    # Header present -> MUST be a valid Bearer token (never downgrade bad token to anonymous/admin)
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header format.",
        )
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token payload.",
        )
    user = db.query(AppUser).filter(AppUser.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
        )
    return user


def get_current_user(user: Optional[AppUser] = Depends(get_optional_user)) -> AppUser:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    return user


def require_admin(user: AppUser = Depends(get_current_user)) -> AppUser:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required.",
        )
    return user


@auth_router.get("/teachers", response_model=List[TeacherPublicOut])
def list_public_teachers(db: Session = Depends(get_db)):
    teachers = db.query(AppUser).filter(AppUser.role == "teacher").order_by(AppUser.name.asc()).all()
    return [TeacherPublicOut(id=t.id, name=t.name, email=t.email) for t in teachers]


@auth_router.post("/teachers", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def admin_create_teacher(
    payload: CreateTeacherRequest,
    _admin: AppUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.lower()
    if db.query(AppUser).filter(func.lower(AppUser.email) == email_norm).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    teacher = AppUser(
        name=payload.name,
        email=email_norm,
        password_hash=hash_password(payload.password),
        role="teacher",
        teacher_id=None,
    )
    db.add(teacher)
    db.commit()
    db.refresh(teacher)
    return _serialize_user(db, teacher)


@auth_router.delete("/teachers/{teacher_id}")
def admin_delete_teacher(
    teacher_id: int,
    _admin: AppUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    teacher = db.query(AppUser).filter(AppUser.id == teacher_id, AppUser.role == "teacher").first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found.")

    db.query(AppUser).filter(AppUser.teacher_id == teacher_id).update({"teacher_id": None}, synchronize_session=False)
    db.query(Student).filter(Student.teacher_id == teacher_id).update({"teacher_id": None}, synchronize_session=False)
    db.delete(teacher)
    db.commit()
    return {"deleted": True, "teacher_id": teacher_id}


@auth_router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    # Public registration is strictly for students (role == "user")
    if payload.role != "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is only allowed for student accounts. Admins must create teacher accounts.",
        )

    email_norm = payload.email.lower()
    if db.query(AppUser).filter(func.lower(AppUser.email) == email_norm).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    if not payload.teacher_id:
        raise HTTPException(status_code=400, detail="Students must select a teacher.")
    teacher = (
        db.query(AppUser)
        .filter(AppUser.id == payload.teacher_id, AppUser.role == "teacher")
        .first()
    )
    if not teacher:
        raise HTTPException(status_code=400, detail="Selected teacher does not exist.")

    lc_handle = _extract_handle(payload.leetcode_profile, "leetcode") if payload.leetcode_profile else None
    cc_handle = _extract_handle(payload.codechef_profile, "codechef") if payload.codechef_profile else None
    ac_handle = _extract_handle(payload.atcoder_profile, "atcoder") if payload.atcoder_profile else None
    cf_handle = _extract_handle(payload.codeforces_profile, "codeforces") if payload.codeforces_profile else None

    # Validate duplicate handles BEFORE committing the user row
    _check_handle_conflicts(db, ac_handle, cf_handle, cc_handle, lc_handle)

    user = AppUser(
        name=payload.name,
        email=email_norm,
        password_hash=hash_password(payload.password),
        role="user",
        teacher_id=teacher.id,
    )
    db.add(user)
    db.flush()  # get user.id inside the same transaction

    student_to_seed_id = None
    if any([lc_handle, cc_handle, ac_handle, cf_handle]):
        student = Student(
            name=user.name,
            email=email_norm,
            leetcode_username=lc_handle,
            codechef_username=cc_handle,
            atcoder_username=ac_handle,
            codeforces_username=cf_handle,
            owner_user_id=user.id,
            teacher_id=teacher.id,
            is_active=True,
        )
        db.add(student)
        db.flush()
        student_to_seed_id = student.id

    db.commit()
    db.refresh(user)
    if student_to_seed_id is not None:
        seed_default_targets_for_student(db, student_to_seed_id)

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"token": token, "user": _serialize_user(db, user)}


@auth_router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(AppUser).filter(func.lower(AppUser.email) == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    if payload.role and user.role != payload.role:
        raise HTTPException(
            status_code=403,
            detail=f"This account is registered as '{user.role}', not '{payload.role}'.",
        )

    # Students cannot reassign their own teacher on login; only assign if currently unassigned
    if user.role == "user" and not user.teacher_id:
        if not payload.teacher_id:
            raise HTTPException(
                status_code=400,
                detail="Please select a teacher before logging in.",
            )
        teacher = (
            db.query(AppUser)
            .filter(AppUser.id == payload.teacher_id, AppUser.role == "teacher")
            .first()
        )
        if not teacher:
            raise HTTPException(status_code=400, detail="Selected teacher not found.")
        user.teacher_id = teacher.id
        db.query(Student).filter(Student.owner_user_id == user.id).update(
            {"teacher_id": teacher.id}, synchronize_session=False
        )
        db.commit()
        db.refresh(user)

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"token": token, "user": _serialize_user(db, user)}


@auth_router.get("/me", response_model=UserOut)
def get_me(user: AppUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user(db, user)


@auth_router.get("/users", response_model=List[UserOut])
def list_all_users(
    role: Optional[str] = None,
    _admin: AppUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(AppUser).order_by(AppUser.role.asc(), AppUser.name.asc())
    if role in ("admin", "teacher", "user"):
        q = q.filter(AppUser.role == role)
    users = q.all()
    return [_serialize_user(db, u) for u in users]


@auth_router.put("/users/{user_id}/assign-teacher", response_model=UserOut)
def assign_teacher_to_user(
    user_id: int,
    payload: AssignTeacherRequest,
    _admin: AppUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target_user = db.query(AppUser).filter(AppUser.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found.")

    if payload.teacher_id is not None:
        teacher = (
            db.query(AppUser)
            .filter(AppUser.id == payload.teacher_id, AppUser.role == "teacher")
            .first()
        )
        if not teacher:
            raise HTTPException(status_code=400, detail="Selected teacher not found.")

    target_user.teacher_id = payload.teacher_id
    db.query(Student).filter(Student.owner_user_id == target_user.id).update(
        {"teacher_id": payload.teacher_id}, synchronize_session=False
    )
    db.commit()
    db.refresh(target_user)
    return _serialize_user(db, target_user)


@auth_router.delete("/users/{user_id}")
def admin_delete_user(
    user_id: int,
    admin: AppUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="You cannot delete your own admin account.")
    target_user = db.query(AppUser).filter(AppUser.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found.")

    if target_user.role == "teacher":
        db.query(AppUser).filter(AppUser.teacher_id == user_id).update(
            {"teacher_id": None}, synchronize_session=False
        )
        db.query(Student).filter(Student.teacher_id == user_id).update(
            {"teacher_id": None}, synchronize_session=False
        )
    elif target_user.role == "user":
        linked_students = db.query(Student).filter(Student.owner_user_id == user_id).all()
        for s in linked_students:
            db.delete(s)

    db.delete(target_user)
    db.commit()
    return {"deleted": True, "user_id": user_id}
