import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.models import (
    AtCoderStatistic,
    CodeforcesStatistic,
    ContestHistory,
    Student,
)
from app.schemas.schemas import (
    AtCoderStatOut,
    CodeforcesStatOut,
    FetchStatsResponse,
    FetchStudentResult,
    StudentCombinedStats,
    StudentResponse,
)
from app.services.atcoder_service import fetch_atcoder_user_stats
from app.services.codeforces_service import fetch_codeforces_user_stats


def build_student_combined_stats(student: Student) -> StudentCombinedStats:
    ac = AtCoderStatOut.model_validate(student.atcoder_stats) if student.atcoder_stats else None
    cf = CodeforcesStatOut.model_validate(student.codeforces_stats) if student.codeforces_stats else None
    ac_total = ac.total_solved if ac else 0
    cf_total = cf.total_solved if cf else 0
    return StudentCombinedStats(
        student=StudentResponse.model_validate(student),
        atcoder=ac,
        codeforces=cf,
        combined_total_solved=ac_total + cf_total,
    )


def get_all_stats(db: Session, student_ids: Optional[List[int]] = None) -> List[StudentCombinedStats]:
    query = (
        db.query(Student)
        .options(
            joinedload(Student.atcoder_stats),
            joinedload(Student.codeforces_stats),
        )
        .order_by(Student.id.asc())
    )
    if student_ids is not None:
        query = query.filter(Student.id.in_(student_ids))
    students = query.all()
    return [build_student_combined_stats(s) for s in students]


async def _fetch_one_student(
    student_id: int,
    ac_user: Optional[str],
    cf_user: Optional[str],
    force_refresh: bool,
) -> Dict[str, Any]:
    ac_data = None
    ac_err = None
    cf_data = None
    cf_err = None

    async def _run_ac():
        if not ac_user:
            return None, None
        try:
            return await fetch_atcoder_user_stats(ac_user, force_refresh=force_refresh), None
        except Exception as exc:
            return None, str(exc)

    async def _run_cf():
        if not cf_user:
            return None, None
        try:
            return await fetch_codeforces_user_stats(cf_user, force_refresh=force_refresh), None
        except Exception as exc:
            return None, str(exc)

    (ac_data, ac_err), (cf_data, cf_err) = await asyncio.gather(_run_ac(), _run_cf())
    return {
        "student_id": student_id,
        "ac_data": ac_data,
        "ac_err": ac_err,
        "cf_data": cf_data,
        "cf_err": cf_err,
    }


async def fetch_and_persist_stats(
    db: Session,
    student_ids: Optional[List[int]] = None,
    force_refresh: bool = False,
) -> FetchStatsResponse:
    query = db.query(Student).order_by(Student.id.asc())
    if student_ids is not None:
        query = query.filter(Student.id.in_(student_ids))
    else:
        query = query.filter(Student.is_active.is_(True))

    students = query.all()
    if not students:
        return FetchStatsResponse(
            generated_at=datetime.now(timezone.utc),
            processed_count=0,
            results=[],
            stats=[],
        )

    tasks = [
        _fetch_one_student(s.id, s.atcoder_username, s.codeforces_username, force_refresh)
        for s in students
    ]
    fetched_list = await asyncio.gather(*tasks)
    fetched_by_id = {item["student_id"]: item for item in fetched_list}

    now = datetime.now(timezone.utc)
    results: List[FetchStudentResult] = []

    for student in students:
        item = fetched_by_id[student.id]
        ac_data = item["ac_data"]
        ac_err = item["ac_err"]
        cf_data = item["cf_data"]
        cf_err = item["cf_err"]

        # Persist AtCoder stats
        if student.atcoder_username:
            ac_row = db.query(AtCoderStatistic).filter(AtCoderStatistic.student_id == student.id).first()
            if not ac_row:
                ac_row = AtCoderStatistic(student_id=student.id)
                db.add(ac_row)
            if ac_data is not None:
                ac_row.current_rating = ac_data["current_rating"]
                ac_row.highest_rating = ac_data["highest_rating"]
                ac_row.total_solved = ac_data["total_solved"]
                ac_row.contest_count = ac_data["contest_count"]
                ac_row.difficulty_statistics = ac_data["difficulty_statistics"]
                ac_row.recent_submissions = ac_data["recent_submissions"]
                ac_row.last_error = None
                ac_row.last_updated = now

                # Replace AtCoder contest history
                db.query(ContestHistory).filter(
                    ContestHistory.student_id == student.id,
                    ContestHistory.platform == "atcoder",
                ).delete()
                for ch in ac_data.get("contest_history", []):
                    db.add(
                        ContestHistory(
                            student_id=student.id,
                            platform="atcoder",
                            contest_name=ch["contest_name"][:255],
                            old_rating=ch["old_rating"],
                            new_rating=ch["new_rating"],
                            rating_change=ch["rating_change"],
                            contest_date=datetime.fromisoformat(ch["contest_date"]),
                        )
                    )
            else:
                ac_row.last_error = (ac_err or "Failed to fetch AtCoder stats")[:500]
                ac_row.last_updated = now

        # Persist Codeforces stats
        if student.codeforces_username:
            cf_row = db.query(CodeforcesStatistic).filter(CodeforcesStatistic.student_id == student.id).first()
            if not cf_row:
                cf_row = CodeforcesStatistic(student_id=student.id)
                db.add(cf_row)
            if cf_data is not None:
                cf_row.current_rating = cf_data["current_rating"]
                cf_row.maximum_rating = cf_data["maximum_rating"]
                cf_row.current_rank = cf_data["current_rank"]
                cf_row.maximum_rank = cf_data["maximum_rank"]
                cf_row.total_solved = cf_data["total_solved"]
                cf_row.contest_count = cf_data["contest_count"]
                cf_row.difficulty_statistics = cf_data["difficulty_statistics"]
                cf_row.recent_submissions = cf_data["recent_submissions"]
                cf_row.last_error = None
                cf_row.last_updated = now

                # Replace Codeforces contest history
                db.query(ContestHistory).filter(
                    ContestHistory.student_id == student.id,
                    ContestHistory.platform == "codeforces",
                ).delete()
                for ch in cf_data.get("contest_history", []):
                    db.add(
                        ContestHistory(
                            student_id=student.id,
                            platform="codeforces",
                            contest_name=ch["contest_name"][:255],
                            old_rating=ch["old_rating"],
                            new_rating=ch["new_rating"],
                            rating_change=ch["rating_change"],
                            contest_date=datetime.fromisoformat(ch["contest_date"]),
                        )
                    )
            else:
                cf_row.last_error = (cf_err or "Failed to fetch Codeforces stats")[:500]
                cf_row.last_updated = now

        results.append(
            FetchStudentResult(
                student_id=student.id,
                student_name=student.name,
                atcoder_ok=(ac_err is None) if student.atcoder_username else True,
                codeforces_ok=(cf_err is None) if student.codeforces_username else True,
                atcoder_error=ac_err,
                codeforces_error=cf_err,
            )
        )

    db.commit()
    stats = get_all_stats(db, [s.id for s in students])
    return FetchStatsResponse(
        generated_at=now,
        processed_count=len(students),
        results=results,
        stats=stats,
    )
