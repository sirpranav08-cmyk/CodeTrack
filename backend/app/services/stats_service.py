import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.models import (
    AtCoderStatistic,
    CodeChefStatistic,
    CodeforcesStatistic,
    ContestHistory,
    LeetCodeStatistic,
    Student,
)
from app.schemas.schemas import (
    AtCoderStatOut,
    CodeChefStatOut,
    CodeforcesStatOut,
    FetchStatsResponse,
    FetchStudentResult,
    LeetCodeStatOut,
    StudentCombinedStats,
    StudentResponse,
)
from app.services.atcoder_service import fetch_atcoder_user_stats
from app.services.codechef_service import fetch_codechef_user_stats
from app.services.codeforces_service import fetch_codeforces_user_stats
from app.services.leetcode_service import fetch_leetcode_user_stats


def build_student_combined_stats(student: Student) -> StudentCombinedStats:
    ac = AtCoderStatOut.model_validate(student.atcoder_stats) if student.atcoder_stats else None
    cf = CodeforcesStatOut.model_validate(student.codeforces_stats) if student.codeforces_stats else None
    cc = CodeChefStatOut.model_validate(student.codechef_stats) if student.codechef_stats else None
    lc = LeetCodeStatOut.model_validate(student.leetcode_stats) if student.leetcode_stats else None
    combined = (
        (ac.total_solved if ac else 0)
        + (cf.total_solved if cf else 0)
        + (cc.total_solved if cc else 0)
        + (lc.total_solved if lc else 0)
    )
    return StudentCombinedStats(
        student=StudentResponse.model_validate(student),
        atcoder=ac,
        codeforces=cf,
        codechef=cc,
        leetcode=lc,
        combined_total_solved=combined,
    )


def get_all_stats(db: Session, student_ids: Optional[List[int]] = None) -> List[StudentCombinedStats]:
    query = (
        db.query(Student)
        .options(
            joinedload(Student.atcoder_stats),
            joinedload(Student.codeforces_stats),
            joinedload(Student.codechef_stats),
            joinedload(Student.leetcode_stats),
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
    cc_user: Optional[str],
    lc_user: Optional[str],
    force_refresh: bool,
) -> Dict[str, Any]:
    async def _safe_call(user: Optional[str], fn):
        if not user:
            return None, None
        try:
            return await fn(user, force_refresh=force_refresh), None
        except Exception as exc:
            return None, str(exc)

    (ac_data, ac_err), (cf_data, cf_err), (cc_data, cc_err), (lc_data, lc_err) = await asyncio.gather(
        _safe_call(ac_user, fetch_atcoder_user_stats),
        _safe_call(cf_user, fetch_codeforces_user_stats),
        _safe_call(cc_user, fetch_codechef_user_stats),
        _safe_call(lc_user, fetch_leetcode_user_stats),
    )
    return {
        "student_id": student_id,
        "ac_data": ac_data,
        "ac_err": ac_err,
        "cf_data": cf_data,
        "cf_err": cf_err,
        "cc_data": cc_data,
        "cc_err": cc_err,
        "lc_data": lc_data,
        "lc_err": lc_err,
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
        _fetch_one_student(
            s.id,
            s.atcoder_username,
            s.codeforces_username,
            s.codechef_username,
            s.leetcode_username,
            force_refresh,
        )
        for s in students
    ]
    fetched_list = await asyncio.gather(*tasks)
    fetched_by_id = {item["student_id"]: item for item in fetched_list}

    now = datetime.now(timezone.utc)
    results: List[FetchStudentResult] = []

    for student in students:
        item = fetched_by_id[student.id]
        ac_data, ac_err = item["ac_data"], item["ac_err"]
        cf_data, cf_err = item["cf_data"], item["cf_err"]
        cc_data, cc_err = item["cc_data"], item["cc_err"]
        lc_data, lc_err = item["lc_data"], item["lc_err"]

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

        # Persist CodeChef stats
        if student.codechef_username:
            cc_row = db.query(CodeChefStatistic).filter(CodeChefStatistic.student_id == student.id).first()
            if not cc_row:
                cc_row = CodeChefStatistic(student_id=student.id)
                db.add(cc_row)
            if cc_data is not None:
                cc_row.current_rating = cc_data["current_rating"]
                cc_row.highest_rating = cc_data["highest_rating"]
                cc_row.stars = cc_data["stars"]
                cc_row.global_rank = cc_data["global_rank"]
                cc_row.country_rank = cc_data["country_rank"]
                cc_row.total_solved = cc_data["total_solved"]
                cc_row.contest_count = cc_data["contest_count"]
                cc_row.last_error = None
                cc_row.last_updated = now
            else:
                cc_row.last_error = (cc_err or "Failed to fetch CodeChef stats")[:500]
                cc_row.last_updated = now

        # Persist LeetCode stats
        if student.leetcode_username:
            lc_row = db.query(LeetCodeStatistic).filter(LeetCodeStatistic.student_id == student.id).first()
            if not lc_row:
                lc_row = LeetCodeStatistic(student_id=student.id)
                db.add(lc_row)
            if lc_data is not None:
                lc_row.current_rating = lc_data["current_rating"]
                lc_row.global_ranking = lc_data["global_ranking"]
                lc_row.attended_contests = lc_data["attended_contests"]
                lc_row.total_solved = lc_data["total_solved"]
                lc_row.easy_solved = lc_data["easy_solved"]
                lc_row.medium_solved = lc_data["medium_solved"]
                lc_row.hard_solved = lc_data["hard_solved"]
                lc_row.last_error = None
                lc_row.last_updated = now
            else:
                lc_row.last_error = (lc_err or "Failed to fetch LeetCode stats")[:500]
                lc_row.last_updated = now

        results.append(
            FetchStudentResult(
                student_id=student.id,
                student_name=student.name,
                atcoder_ok=(ac_err is None) if student.atcoder_username else True,
                codeforces_ok=(cf_err is None) if student.codeforces_username else True,
                codechef_ok=(cc_err is None) if student.codechef_username else True,
                leetcode_ok=(lc_err is None) if student.leetcode_username else True,
                atcoder_error=ac_err,
                codeforces_error=cf_err,
                codechef_error=cc_err,
                leetcode_error=lc_err,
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
