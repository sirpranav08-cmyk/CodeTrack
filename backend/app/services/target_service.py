from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.models import Student, Target
from app.schemas.schemas import TargetProgressOut


DEFAULT_ATCODER_TARGETS = {"A": 20, "B": 30, "C": 25, "D": 15, "E": 10}
DEFAULT_CODEFORCES_TARGETS = {
    "900": 20,
    "1000": 20,
    "1100": 15,
    "1200": 15,
    "1300": 10,
    "1400": 10,
    "1500": 5,
    "1600": 5,
}


def compute_target_progress(target: Target, student: Student) -> TargetProgressOut:
    actual = 0
    if target.platform == "atcoder" and student.atcoder_stats:
        actual = int((student.atcoder_stats.difficulty_statistics or {}).get(target.difficulty, 0) or 0)
    elif target.platform == "codeforces" and student.codeforces_stats:
        actual = int((student.codeforces_stats.difficulty_statistics or {}).get(target.difficulty, 0) or 0)

    t_count = int(target.target_count)
    remaining = max(0, t_count - actual)
    if t_count == 0:
        pct = 100.0 if actual > 0 else 0.0
    else:
        pct = min(100.0, round((actual / t_count) * 100.0, 1))

    if actual >= t_count and t_count > 0:
        status = "achieved"
    elif pct >= 40.0:
        status = "ongoing"
    else:
        status = "low"

    return TargetProgressOut(
        id=target.id,
        student_id=student.id,
        student_name=student.name,
        platform=target.platform,
        difficulty=target.difficulty,
        target_count=t_count,
        actual_solved=actual,
        remaining=remaining,
        completion_pct=pct,
        status=status,
    )


def list_targets_with_progress(
    db: Session,
    student_id: Optional[int] = None,
    platform: Optional[str] = None,
) -> List[TargetProgressOut]:
    query = (
        db.query(Target)
        .join(Student, Target.student_id == Student.id)
        .options(
            joinedload(Target.student).joinedload(Student.atcoder_stats),
            joinedload(Target.student).joinedload(Student.codeforces_stats),
        )
        .order_by(Target.student_id.asc(), Target.platform.asc(), Target.id.asc())
    )
    if student_id is not None:
        query = query.filter(Target.student_id == student_id)
    if platform is not None:
        query = query.filter(Target.platform == platform)

    targets = query.all()
    return [compute_target_progress(t, t.student) for t in targets]


def seed_default_targets_for_student(db: Session, student_id: int) -> None:
    for diff, count in DEFAULT_ATCODER_TARGETS.items():
        exists = (
            db.query(Target)
            .filter(Target.student_id == student_id, Target.platform == "atcoder", Target.difficulty == diff)
            .first()
        )
        if not exists:
            db.add(Target(student_id=student_id, platform="atcoder", difficulty=diff, target_count=count))

    for diff, count in DEFAULT_CODEFORCES_TARGETS.items():
        exists = (
            db.query(Target)
            .filter(Target.student_id == student_id, Target.platform == "codeforces", Target.difficulty == diff)
            .first()
        )
        if not exists:
            db.add(Target(student_id=student_id, platform="codeforces", difficulty=diff, target_count=count))
    db.commit()
