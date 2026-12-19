from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.auth_routes import get_current_user
from app.database.session import get_db
from app.exporters.excel_exporter import generate_excel_workbook
from app.models.models import (
    AppUser,
    AtCoderStatistic,
    CodeChefStatistic,
    CodeforcesStatistic,
    ContestHistory,
    LeetCodeStatistic,
    Student,
    Target,
)
from app.schemas.schemas import (
    ExportExcelRequest,
    FetchStatsRequest,
    FetchStatsResponse,
    ManualStatsUpdate,
    StudentCombinedStats,
    StudentCreate,
    StudentResponse,
    StudentUpdate,
    TargetBulkUpsert,
    TargetCreate,
    TargetProgressOut,
    TargetUpdate,
)
from app.services.analytics_service import (
    get_analytics_overview,
    get_leaderboard,
    get_rating_history,
)
from app.services.import_service import import_students_from_bytes
from app.services.stats_service import fetch_and_persist_stats, get_all_stats
from app.services.target_service import (
    compute_target_progress,
    list_targets_with_progress,
    seed_default_targets_for_student,
)

router = APIRouter(prefix="/api")


def _allowed_student_ids(db: Session, current_user: AppUser) -> Optional[List[int]]:
    """Return allowed Student IDs for teacher/user, or None for admin."""
    if current_user.role == "admin":
        return None
    q = db.query(Student.id)
    if current_user.role == "teacher":
        q = q.filter(Student.teacher_id == current_user.id)
    else:
        q = q.filter(Student.owner_user_id == current_user.id)
    return [r[0] for r in q.all()]


def _assert_student_access(db: Session, student_id: int, current_user: AppUser) -> Student:
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    allowed = _allowed_student_ids(db, current_user)
    if allowed is not None and student.id not in set(allowed):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this student record.",
        )
    return student


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(func.count(Student.id).select())
    return {
        "status": "ok",
        "service": "CodeTrack API",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------

def _check_duplicate_usernames(
    db: Session,
    atcoder_username: Optional[str],
    codeforces_username: Optional[str],
    codechef_username: Optional[str] = None,
    leetcode_username: Optional[str] = None,
    exclude_student_id: Optional[int] = None,
):
    checks = [
        ("AtCoder", Student.atcoder_username, atcoder_username),
        ("Codeforces", Student.codeforces_username, codeforces_username),
        ("CodeChef", Student.codechef_username, codechef_username),
        ("LeetCode", Student.leetcode_username, leetcode_username),
    ]
    for label, col, value in checks:
        if value:
            q = db.query(Student).filter(func.lower(col) == value.lower())
            if exclude_student_id is not None:
                q = q.filter(Student.id != exclude_student_id)
            if q.first():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"{label} username '{value}' is already assigned to another student.",
                )


@router.get("/students", response_model=List[StudentResponse])
def list_students(
    search: Optional[str] = Query(default=None),
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    query = db.query(Student).order_by(Student.id.asc())
    allowed = _allowed_student_ids(db, current_user)
    if allowed is not None:
        if not allowed:
            return []
        query = query.filter(Student.id.in_(allowed))
    if active_only:
        query = query.filter(Student.is_active.is_(True))
    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            func.lower(Student.name).like(term)
            | func.lower(func.coalesce(Student.atcoder_username, "")).like(term)
            | func.lower(func.coalesce(Student.codeforces_username, "")).like(term)
            | func.lower(func.coalesce(Student.codechef_username, "")).like(term)
            | func.lower(func.coalesce(Student.leetcode_username, "")).like(term)
        )
    return query.all()


@router.post("/students/import")
async def import_students(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    if current_user.role == "user":
        raise HTTPException(status_code=403, detail="Only teachers and admins can bulk import students.")
    fname = (file.filename or "upload.xlsx").lower()
    if not fname.endswith((".xlsx", ".xls", ".csv")):
        raise HTTPException(status_code=400, detail="Only .xlsx, .xls, and .csv files are supported.")
    max_bytes = 10 * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds the 10 MB limit.")
    try:
        teacher_id = current_user.id if current_user.role == "teacher" else None
        result = import_students_from_bytes(
            db,
            content,
            file.filename or "upload.xlsx",
            teacher_id=teacher_id,
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/students", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    _check_duplicate_usernames(
        db,
        payload.atcoder_username,
        payload.codeforces_username,
        payload.codechef_username,
        payload.leetcode_username,
    )
    teacher_id = None
    owner_user_id = None
    email_val = payload.email
    if current_user.role == "teacher":
        teacher_id = current_user.id
    elif current_user.role == "user":
        owner_user_id = current_user.id
        teacher_id = current_user.teacher_id
        if not email_val:
            email_val = current_user.email
    student = Student(
        name=payload.name,
        atcoder_username=payload.atcoder_username,
        codeforces_username=payload.codeforces_username,
        codechef_username=payload.codechef_username,
        leetcode_username=payload.leetcode_username,
        email=email_val,
        teacher_id=teacher_id,
        owner_user_id=owner_user_id,
        is_active=payload.is_active,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    seed_default_targets_for_student(db, student.id)
    return student


@router.put("/students/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    student = _assert_student_access(db, student_id, current_user)

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and (data["name"] is None or not str(data["name"]).strip()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Student name cannot be empty or null.",
        )

    old_handles = {
        "atcoder": student.atcoder_username,
        "codeforces": student.codeforces_username,
        "codechef": student.codechef_username,
        "leetcode": student.leetcode_username,
    }
    new_ac = data.get("atcoder_username", student.atcoder_username)
    new_cf = data.get("codeforces_username", student.codeforces_username)
    new_cc = data.get("codechef_username", student.codechef_username)
    new_lc = data.get("leetcode_username", student.leetcode_username)
    if not any([new_ac, new_cf, new_cc, new_lc]):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Student must have at least one platform username (AtCoder, Codeforces, CodeChef, or LeetCode).",
        )

    _check_duplicate_usernames(db, new_ac, new_cf, new_cc, new_lc, exclude_student_id=student_id)

    for key, value in data.items():
        setattr(student, key, value)

    # Clear stale stats rows when a handle is removed or changed
    stat_models = [
        ("atcoder", old_handles["atcoder"], new_ac, AtCoderStatistic),
        ("codeforces", old_handles["codeforces"], new_cf, CodeforcesStatistic),
        ("codechef", old_handles["codechef"], new_cc, CodeChefStatistic),
        ("leetcode", old_handles["leetcode"], new_lc, LeetCodeStatistic),
    ]
    for label, old_h, new_h, model in stat_models:
        if (old_h or "").strip().lower() != (new_h or "").strip().lower():
            db.query(model).filter(model.student_id == student_id).delete(synchronize_session=False)
            if label in ("atcoder", "codeforces"):
                db.query(ContestHistory).filter(
                    ContestHistory.student_id == student_id,
                    ContestHistory.platform == label,
                ).delete(synchronize_session=False)

    student.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(student)
    return student


@router.delete("/students/{student_id}", status_code=status.HTTP_200_OK)
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    student = _assert_student_access(db, student_id, current_user)
    if current_user.role == "user":
        raise HTTPException(status_code=403, detail="Students cannot delete profile records.")
    db.delete(student)
    db.commit()
    return {"deleted": True, "id": student_id}


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

@router.post("/stats/fetch", response_model=FetchStatsResponse)
async def fetch_stats(
    payload: FetchStatsRequest,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    allowed = _allowed_student_ids(db, current_user)
    target_ids = payload.student_ids
    if allowed is not None:
        allowed_set = set(allowed)
        if target_ids is None:
            target_ids = allowed
        else:
            target_ids = [i for i in target_ids if i in allowed_set]
    return await fetch_and_persist_stats(
        db=db,
        student_ids=target_ids,
        force_refresh=payload.force_refresh,
    )


@router.get("/stats", response_model=List[StudentCombinedStats])
def read_all_stats(
    student_ids: Optional[str] = Query(default=None, description="Comma-separated student IDs"),
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    parsed_ids: Optional[List[int]] = None
    if student_ids:
        try:
            parsed_ids = [int(x.strip()) for x in student_ids.split(",") if x.strip()]
        except ValueError:
            raise HTTPException(status_code=400, detail="student_ids must be comma-separated integers.")
    allowed = _allowed_student_ids(db, current_user)
    if allowed is not None:
        if parsed_ids is not None:
            parsed_ids = [i for i in parsed_ids if i in set(allowed)]
        else:
            parsed_ids = allowed
        if not parsed_ids:
            return []
    return get_all_stats(db, parsed_ids)


@router.get("/stats/{student_id}", response_model=StudentCombinedStats)
def read_student_stats(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    _assert_student_access(db, student_id, current_user)
    items = get_all_stats(db, [student_id])
    if not items:
        raise HTTPException(status_code=404, detail="Student not found.")
    return items[0]


@router.put("/stats/{student_id}", response_model=StudentCombinedStats)
def update_student_stats(
    student_id: int,
    payload: ManualStatsUpdate,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    _assert_student_access(db, student_id, current_user)

    now = datetime.now(timezone.utc)

    def _apply_manual_fields(row, updates: dict, non_nullable: set):
        for k, v in updates.items():
            if k in non_nullable and v is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Field '{k}' cannot be null.",
                )
            setattr(row, k, v)

    if payload.atcoder is not None:
        ac_row = db.query(AtCoderStatistic).filter(AtCoderStatistic.student_id == student_id).first()
        if not ac_row:
            ac_row = AtCoderStatistic(student_id=student_id)
            db.add(ac_row)
        _apply_manual_fields(ac_row, payload.atcoder.model_dump(exclude_unset=True), {"total_solved", "difficulty_statistics"})
        ac_row.last_error = None
        ac_row.last_updated = now

    if payload.codeforces is not None:
        cf_row = db.query(CodeforcesStatistic).filter(CodeforcesStatistic.student_id == student_id).first()
        if not cf_row:
            cf_row = CodeforcesStatistic(student_id=student_id)
            db.add(cf_row)
        _apply_manual_fields(cf_row, payload.codeforces.model_dump(exclude_unset=True), {"total_solved", "difficulty_statistics"})
        cf_row.last_error = None
        cf_row.last_updated = now

    if payload.codechef is not None:
        cc_row = db.query(CodeChefStatistic).filter(CodeChefStatistic.student_id == student_id).first()
        if not cc_row:
            cc_row = CodeChefStatistic(student_id=student_id)
            db.add(cc_row)
        _apply_manual_fields(cc_row, payload.codechef.model_dump(exclude_unset=True), {"total_solved"})
        cc_row.last_error = None
        cc_row.last_updated = now

    if payload.leetcode is not None:
        lc_row = db.query(LeetCodeStatistic).filter(LeetCodeStatistic.student_id == student_id).first()
        if not lc_row:
            lc_row = LeetCodeStatistic(student_id=student_id)
            db.add(lc_row)
        _apply_manual_fields(lc_row, payload.leetcode.model_dump(exclude_unset=True), {"total_solved", "easy_solved", "medium_solved", "hard_solved"})
        lc_row.last_error = None
        lc_row.last_updated = now

    db.commit()
    return get_all_stats(db, [student_id])[0]


# ---------------------------------------------------------------------------
# Targets
# ---------------------------------------------------------------------------

@router.get("/targets", response_model=List[TargetProgressOut])
def get_targets(
    student_id: Optional[int] = Query(default=None),
    platform: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    allowed = _allowed_student_ids(db, current_user)
    if allowed is not None:
        if not allowed:
            return []
        if student_id is not None and student_id not in set(allowed):
            return []
        all_items = list_targets_with_progress(db, student_id=student_id, platform=platform)
        allowed_set = set(allowed)
        return [t for t in all_items if t.student_id in allowed_set]
    return list_targets_with_progress(db, student_id=student_id, platform=platform)


@router.post("/targets", response_model=TargetProgressOut, status_code=status.HTTP_201_CREATED)
def create_or_upsert_target(
    payload: TargetCreate,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    student = _assert_student_access(db, payload.student_id, current_user)

    existing = (
        db.query(Target)
        .filter(
            Target.student_id == payload.student_id,
            Target.platform == payload.platform,
            Target.difficulty == payload.difficulty,
        )
        .first()
    )
    if existing:
        existing.target_count = payload.target_count
        db.commit()
        db.refresh(existing)
        return compute_target_progress(existing, student)

    target = Target(
        student_id=payload.student_id,
        platform=payload.platform,
        difficulty=payload.difficulty,
        target_count=payload.target_count,
    )
    db.add(target)
    db.commit()
    db.refresh(target)
    return compute_target_progress(target, student)


@router.post("/targets/bulk", response_model=List[TargetProgressOut])
def bulk_upsert_targets(
    payload: TargetBulkUpsert,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    allowed = _allowed_student_ids(db, current_user)
    q = db.query(Student).filter(Student.id.in_(payload.student_ids))
    if allowed is not None:
        q = q.filter(Student.id.in_(allowed))
    students = q.all()
    if not students:
        raise HTTPException(status_code=404, detail="No matching students found.")

    updated: List[TargetProgressOut] = []
    for student in students:
        for item in payload.targets:
            existing = (
                db.query(Target)
                .filter(
                    Target.student_id == student.id,
                    Target.platform == item.platform,
                    Target.difficulty == item.difficulty,
                )
                .first()
            )
            if existing:
                existing.target_count = item.target_count
                target_obj = existing
            else:
                target_obj = Target(
                    student_id=student.id,
                    platform=item.platform,
                    difficulty=item.difficulty,
                    target_count=item.target_count,
                )
                db.add(target_obj)
            db.flush()
            updated.append(compute_target_progress(target_obj, student))
    db.commit()
    return updated


@router.put("/targets/{target_id}", response_model=TargetProgressOut)
def update_target(
    target_id: int,
    payload: TargetUpdate,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    _assert_student_access(db, target.student_id, current_user)
    target.target_count = payload.target_count
    db.commit()
    db.refresh(target)
    return compute_target_progress(target, target.student)


@router.delete("/targets/{target_id}")
def delete_target(
    target_id: int,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    _assert_student_access(db, target.student_id, current_user)
    db.delete(target)
    db.commit()
    return {"deleted": True, "id": target_id}


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@router.get("/analytics/overview")
def analytics_overview(
    platform: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    allowed = _allowed_student_ids(db, current_user)
    return get_analytics_overview(db, platform=platform, student_ids=allowed)


@router.get("/analytics/leaderboard")
def analytics_leaderboard(
    platform: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    allowed = _allowed_student_ids(db, current_user)
    return get_leaderboard(db, platform=platform, student_ids=allowed)


@router.get("/analytics/rating-history")
def analytics_rating_history(
    student_id: Optional[int] = Query(default=None),
    platform: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    allowed = _allowed_student_ids(db, current_user)
    if allowed is not None and student_id is not None and student_id not in set(allowed):
        return []
    return get_rating_history(db, student_id=student_id, platform=platform, student_ids=allowed)


# ---------------------------------------------------------------------------
# Excel Export
# ---------------------------------------------------------------------------

@router.post("/export/excel")
def export_excel(
    payload: ExportExcelRequest,
    db: Session = Depends(get_db),
    current_user: AppUser = Depends(get_current_user),
):
    allowed = _allowed_student_ids(db, current_user)
    export_ids = payload.student_ids
    if allowed is not None:
        allowed_set = set(allowed)
        export_ids = [i for i in (export_ids if export_ids is not None else allowed) if i in allowed_set]
    buffer, filename = generate_excel_workbook(
        db=db,
        student_ids=export_ids,
        export_date=payload.export_date,
        include_sheets=payload.include_sheets,
    )
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )
