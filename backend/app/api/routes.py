from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.exporters.excel_exporter import generate_excel_workbook
from app.api.auth_routes import get_optional_user
from app.models.models import AppUser, AtCoderStatistic, CodeChefStatistic, CodeforcesStatistic, LeetCodeStatistic, Student, Target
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
    current_user: Optional[AppUser] = Depends(get_optional_user),
):
    query = db.query(Student).order_by(Student.id.asc())
    if current_user:
        if current_user.role == "teacher":
            query = query.filter(Student.teacher_id == current_user.id)
        elif current_user.role == "user":
            query = query.filter(
                (Student.owner_user_id == current_user.id)
                | (func.lower(func.coalesce(Student.email, "")) == current_user.email.lower())
            )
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
async def import_students(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        return import_students_from_bytes(db, content, file.filename or "upload.xlsx")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/students", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    db: Session = Depends(get_db),
    current_user: Optional[AppUser] = Depends(get_optional_user),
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
    if current_user:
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
def update_student(student_id: int, payload: StudentUpdate, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    data = payload.model_dump(exclude_unset=True)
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
    student.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(student)
    return student


@router.delete("/students/{student_id}", status_code=status.HTTP_200_OK)
def delete_student(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    db.delete(student)
    db.commit()
    return {"deleted": True, "id": student_id}


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

@router.post("/stats/fetch", response_model=FetchStatsResponse)
async def fetch_stats(payload: FetchStatsRequest, db: Session = Depends(get_db)):
    return await fetch_and_persist_stats(
        db=db,
        student_ids=payload.student_ids,
        force_refresh=payload.force_refresh,
    )


@router.get("/stats", response_model=List[StudentCombinedStats])
def read_all_stats(
    student_ids: Optional[str] = Query(default=None, description="Comma-separated student IDs"),
    db: Session = Depends(get_db),
    current_user: Optional[AppUser] = Depends(get_optional_user),
):
    parsed_ids: Optional[List[int]] = None
    if student_ids:
        try:
            parsed_ids = [int(x.strip()) for x in student_ids.split(",") if x.strip()]
        except ValueError:
            raise HTTPException(status_code=400, detail="student_ids must be comma-separated integers.")
    if current_user and current_user.role in ("teacher", "user"):
        allowed_q = db.query(Student.id)
        if current_user.role == "teacher":
            allowed_q = allowed_q.filter(Student.teacher_id == current_user.id)
        else:
            allowed_q = allowed_q.filter(
                (Student.owner_user_id == current_user.id)
                | (func.lower(func.coalesce(Student.email, "")) == current_user.email.lower())
            )
        allowed_ids = [r[0] for r in allowed_q.all()]
        if parsed_ids is not None:
            parsed_ids = [i for i in parsed_ids if i in set(allowed_ids)]
        else:
            parsed_ids = allowed_ids
        if not parsed_ids:
            return []
    return get_all_stats(db, parsed_ids)


@router.get("/stats/{student_id}", response_model=StudentCombinedStats)
def read_student_stats(student_id: int, db: Session = Depends(get_db)):
    items = get_all_stats(db, [student_id])
    if not items:
        raise HTTPException(status_code=404, detail="Student not found.")
    return items[0]


@router.put("/stats/{student_id}", response_model=StudentCombinedStats)
def update_student_stats(
    student_id: int,
    payload: ManualStatsUpdate,
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    now = datetime.now(timezone.utc)

    if payload.atcoder is not None:
        ac_row = db.query(AtCoderStatistic).filter(AtCoderStatistic.student_id == student_id).first()
        if not ac_row:
            ac_row = AtCoderStatistic(student_id=student_id)
            db.add(ac_row)
        ac_data = payload.atcoder.model_dump(exclude_unset=True)
        for k, v in ac_data.items():
            setattr(ac_row, k, v)
        ac_row.last_error = None
        ac_row.last_updated = now

    if payload.codeforces is not None:
        cf_row = db.query(CodeforcesStatistic).filter(CodeforcesStatistic.student_id == student_id).first()
        if not cf_row:
            cf_row = CodeforcesStatistic(student_id=student_id)
            db.add(cf_row)
        cf_data = payload.codeforces.model_dump(exclude_unset=True)
        for k, v in cf_data.items():
            setattr(cf_row, k, v)
        cf_row.last_error = None
        cf_row.last_updated = now

    if payload.codechef is not None:
        cc_row = db.query(CodeChefStatistic).filter(CodeChefStatistic.student_id == student_id).first()
        if not cc_row:
            cc_row = CodeChefStatistic(student_id=student_id)
            db.add(cc_row)
        for k, v in payload.codechef.model_dump(exclude_unset=True).items():
            setattr(cc_row, k, v)
        cc_row.last_error = None
        cc_row.last_updated = now

    if payload.leetcode is not None:
        lc_row = db.query(LeetCodeStatistic).filter(LeetCodeStatistic.student_id == student_id).first()
        if not lc_row:
            lc_row = LeetCodeStatistic(student_id=student_id)
            db.add(lc_row)
        for k, v in payload.leetcode.model_dump(exclude_unset=True).items():
            setattr(lc_row, k, v)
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
):
    return list_targets_with_progress(db, student_id=student_id, platform=platform)


@router.post("/targets", response_model=TargetProgressOut, status_code=status.HTTP_201_CREATED)
def create_or_upsert_target(payload: TargetCreate, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == payload.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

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
def bulk_upsert_targets(payload: TargetBulkUpsert, db: Session = Depends(get_db)):
    students = db.query(Student).filter(Student.id.in_(payload.student_ids)).all()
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
def update_target(target_id: int, payload: TargetUpdate, db: Session = Depends(get_db)):
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
    target.target_count = payload.target_count
    db.commit()
    db.refresh(target)
    return compute_target_progress(target, target.student)


@router.delete("/targets/{target_id}")
def delete_target(target_id: int, db: Session = Depends(get_db)):
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target not found.")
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
):
    return get_analytics_overview(db, platform=platform)


@router.get("/analytics/leaderboard")
def analytics_leaderboard(
    platform: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_leaderboard(db, platform=platform)


@router.get("/analytics/rating-history")
def analytics_rating_history(
    student_id: Optional[int] = Query(default=None),
    platform: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_rating_history(db, student_id=student_id, platform=platform)


# ---------------------------------------------------------------------------
# Excel Export
# ---------------------------------------------------------------------------

@router.post("/export/excel")
def export_excel(payload: ExportExcelRequest, db: Session = Depends(get_db)):
    buffer, filename = generate_excel_workbook(
        db=db,
        student_ids=payload.student_ids,
        export_date=payload.export_date,
        include_sheets=payload.include_sheets,
    )
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )
