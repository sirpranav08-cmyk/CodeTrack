from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.models import ContestHistory, Student, Target
from app.schemas.schemas import ATCODER_DIFFICULTIES, CODEFORCES_DIFFICULTIES
from app.services.target_service import compute_target_progress


def get_analytics_overview(
    db: Session,
    platform: Optional[str] = None,
    student_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    query = db.query(Student).options(
        joinedload(Student.atcoder_stats),
        joinedload(Student.codeforces_stats),
        joinedload(Student.codechef_stats),
        joinedload(Student.leetcode_stats),
    )
    if student_ids is not None:
        if not student_ids:
            return {
                "total_students": 0,
                "total_atcoder_users": 0,
                "total_codeforces_users": 0,
                "total_codechef_users": 0,
                "total_leetcode_users": 0,
                "total_solved_problems": 0,
                "highest_codeforces_rating": None,
                "highest_atcoder_rating": None,
                "highest_codechef_rating": None,
                "highest_leetcode_rating": None,
                "average_rating": None,
                "total_contest_participations": 0,
                "atcoder_difficulty_totals": [{"difficulty": d, "solved": 0} for d in ATCODER_DIFFICULTIES],
                "codeforces_difficulty_totals": [{"difficulty": d, "solved": 0} for d in CODEFORCES_DIFFICULTIES],
                "target_summary": {"total_targets": 0, "achieved_targets": 0, "average_completion_pct": 0.0},
            }
        query = query.filter(Student.id.in_(student_ids))
    students = query.all()

    total_students = len(students)
    total_atcoder_users = sum(1 for s in students if s.atcoder_username)
    total_codeforces_users = sum(1 for s in students if s.codeforces_username)
    total_codechef_users = sum(1 for s in students if s.codechef_username)
    total_leetcode_users = sum(1 for s in students if s.leetcode_username)

    ac_ratings = [s.atcoder_stats.current_rating for s in students if s.atcoder_stats and s.atcoder_stats.current_rating is not None]
    cf_ratings = [s.codeforces_stats.current_rating for s in students if s.codeforces_stats and s.codeforces_stats.current_rating is not None]
    cc_ratings = [s.codechef_stats.current_rating for s in students if s.codechef_stats and s.codechef_stats.current_rating is not None]
    lc_ratings = [s.leetcode_stats.current_rating for s in students if s.leetcode_stats and s.leetcode_stats.current_rating is not None]

    ac_solved = sum(s.atcoder_stats.total_solved for s in students if s.atcoder_stats)
    cf_solved = sum(s.codeforces_stats.total_solved for s in students if s.codeforces_stats)
    cc_solved = sum(s.codechef_stats.total_solved for s in students if s.codechef_stats)
    lc_solved = sum(s.leetcode_stats.total_solved for s in students if s.leetcode_stats)

    if platform == "atcoder":
        total_solved = ac_solved
        rating_pool = ac_ratings
    elif platform == "codeforces":
        total_solved = cf_solved
        rating_pool = cf_ratings
    elif platform == "codechef":
        total_solved = cc_solved
        rating_pool = cc_ratings
    elif platform == "leetcode":
        total_solved = lc_solved
        rating_pool = lc_ratings
    else:
        total_solved = ac_solved + cf_solved + cc_solved + lc_solved
        rating_pool = cf_ratings or ac_ratings or cc_ratings or lc_ratings

    highest_cf_rating = max(cf_ratings) if cf_ratings else None
    highest_ac_rating = max(ac_ratings) if ac_ratings else None
    highest_cc_rating = max(cc_ratings) if cc_ratings else None
    highest_lc_rating = max(lc_ratings) if lc_ratings else None
    average_rating = round(sum(rating_pool) / len(rating_pool), 1) if rating_pool else None

    total_contests = sum(
        (s.atcoder_stats.contest_count if s.atcoder_stats and platform in (None, "", "atcoder") else 0)
        + (s.codeforces_stats.contest_count if s.codeforces_stats and platform in (None, "", "codeforces") else 0)
        + (s.codechef_stats.contest_count if s.codechef_stats and platform in (None, "", "codechef") else 0)
        + (s.leetcode_stats.attended_contests if s.leetcode_stats and platform in (None, "", "leetcode") else 0)
        for s in students
    )

    ac_diff_totals = {d: 0 for d in ATCODER_DIFFICULTIES}
    cf_diff_totals = {d: 0 for d in CODEFORCES_DIFFICULTIES}
    for s in students:
        if s.atcoder_stats and s.atcoder_stats.difficulty_statistics:
            for d in ATCODER_DIFFICULTIES:
                ac_diff_totals[d] += int(s.atcoder_stats.difficulty_statistics.get(d, 0) or 0)
        if s.codeforces_stats and s.codeforces_stats.difficulty_statistics:
            for d in CODEFORCES_DIFFICULTIES:
                cf_diff_totals[d] += int(s.codeforces_stats.difficulty_statistics.get(d, 0) or 0)

    t_query = (
        db.query(Target)
        .join(Student, Target.student_id == Student.id)
        .options(
            joinedload(Target.student).joinedload(Student.atcoder_stats),
            joinedload(Target.student).joinedload(Student.codeforces_stats),
        )
    )
    if student_ids is not None:
        t_query = t_query.filter(Target.student_id.in_(student_ids))
    targets = t_query.all()
    if platform in ("atcoder", "codeforces"):
        targets = [t for t in targets if t.platform == platform]

    target_progress = [compute_target_progress(t, t.student) for t in targets]
    achieved_targets = sum(1 for tp in target_progress if tp.status == "achieved")
    avg_target_pct = (
        round(sum(tp.completion_pct for tp in target_progress) / len(target_progress), 1)
        if target_progress
        else 0.0
    )

    return {
        "total_students": total_students,
        "total_atcoder_users": total_atcoder_users,
        "total_codeforces_users": total_codeforces_users,
        "total_codechef_users": total_codechef_users,
        "total_leetcode_users": total_leetcode_users,
        "total_solved_problems": total_solved,
        "highest_codeforces_rating": highest_cf_rating,
        "highest_atcoder_rating": highest_ac_rating,
        "highest_codechef_rating": highest_cc_rating,
        "highest_leetcode_rating": highest_lc_rating,
        "average_rating": average_rating,
        "total_contest_participations": total_contests,
        "atcoder_difficulty_totals": [{"difficulty": d, "solved": ac_diff_totals[d]} for d in ATCODER_DIFFICULTIES],
        "codeforces_difficulty_totals": [{"difficulty": d, "solved": cf_diff_totals[d]} for d in CODEFORCES_DIFFICULTIES],
        "target_summary": {
            "total_targets": len(target_progress),
            "achieved_targets": achieved_targets,
            "average_completion_pct": avg_target_pct,
        },
    }


def get_leaderboard(
    db: Session,
    platform: Optional[str] = None,
    student_ids: Optional[List[int]] = None,
) -> List[Dict[str, Any]]:
    query = db.query(Student).options(
        joinedload(Student.atcoder_stats),
        joinedload(Student.codeforces_stats),
        joinedload(Student.codechef_stats),
        joinedload(Student.leetcode_stats),
    )
    if student_ids is not None:
        if not student_ids:
            return []
        query = query.filter(Student.id.in_(student_ids))
    students = query.all()

    rows = []
    for s in students:
        ac_solved = s.atcoder_stats.total_solved if s.atcoder_stats else 0
        cf_solved = s.codeforces_stats.total_solved if s.codeforces_stats else 0
        cc_solved = s.codechef_stats.total_solved if s.codechef_stats else 0
        lc_solved = s.leetcode_stats.total_solved if s.leetcode_stats else 0
        ac_rating = s.atcoder_stats.current_rating if s.atcoder_stats else None
        cf_rating = s.codeforces_stats.current_rating if s.codeforces_stats else None
        cc_rating = s.codechef_stats.current_rating if s.codechef_stats else None
        lc_rating = s.leetcode_stats.current_rating if s.leetcode_stats else None

        if platform == "atcoder":
            score = ac_solved
        elif platform == "codeforces":
            score = cf_solved
        elif platform == "codechef":
            score = cc_solved
        elif platform == "leetcode":
            score = lc_solved
        else:
            score = ac_solved + cf_solved + cc_solved + lc_solved

        rows.append(
            {
                "student_id": s.id,
                "name": s.name,
                "atcoder_username": s.atcoder_username,
                "codeforces_username": s.codeforces_username,
                "codechef_username": s.codechef_username,
                "leetcode_username": s.leetcode_username,
                "atcoder_rating": ac_rating,
                "codeforces_rating": cf_rating,
                "codechef_rating": cc_rating,
                "leetcode_rating": lc_rating,
                "atcoder_solved": ac_solved,
                "codeforces_solved": cf_solved,
                "codechef_solved": cc_solved,
                "leetcode_solved": lc_solved,
                "total_solved": score,
            }
        )

    rows.sort(
        key=lambda r: (
            r["total_solved"],
            r["codeforces_rating"] or 0,
            r["atcoder_rating"] or 0,
            r["codechef_rating"] or 0,
            r["leetcode_rating"] or 0,
        ),
        reverse=True,
    )
    for idx, r in enumerate(rows, start=1):
        r["rank"] = idx
    return rows


def get_rating_history(
    db: Session,
    student_id: Optional[int] = None,
    platform: Optional[str] = None,
    student_ids: Optional[List[int]] = None,
) -> List[Dict[str, Any]]:
    query = (
        db.query(ContestHistory)
        .join(Student, ContestHistory.student_id == Student.id)
        .options(joinedload(ContestHistory.student))
        .order_by(ContestHistory.contest_date.asc())
    )
    if student_ids is not None:
        if not student_ids:
            return []
        query = query.filter(ContestHistory.student_id.in_(student_ids))
    if student_id is not None:
        query = query.filter(ContestHistory.student_id == student_id)
    if platform in ("atcoder", "codeforces"):
        query = query.filter(ContestHistory.platform == platform)

    rows = query.all()
    return [
        {
            "id": r.id,
            "student_id": r.student_id,
            "student_name": r.student.name if r.student else "",
            "platform": r.platform,
            "contest_name": r.contest_name,
            "old_rating": r.old_rating,
            "new_rating": r.new_rating,
            "rating_change": r.rating_change,
            "contest_date": r.contest_date.isoformat(),
        }
        for r in rows
    ]
