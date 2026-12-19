import re
from datetime import datetime, timezone
from io import BytesIO
from typing import List, Optional, Tuple

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session, joinedload

from app.models.models import ContestHistory, Student, Target
from app.schemas.schemas import ATCODER_DIFFICULTIES, CODEFORCES_DIFFICULTIES
from app.services.target_service import compute_target_progress


HEADER_FILL = PatternFill(start_color="1B2545", end_color="1B2545", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="F5F5F5")
CELL_FONT = Font(name="Calibri", size=10, color="111827")
THIN_BORDER = Border(
    left=Side(style="thin", color="D1D5DB"),
    right=Side(style="thin", color="D1D5DB"),
    top=Side(style="thin", color="D1D5DB"),
    bottom=Side(style="thin", color="D1D5DB"),
)
ACHIEVED_FILL = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")



def _safe_excel_value(val):
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + val
    return val

def _style_worksheet(ws):
    ws.freeze_panes = "A2"
    for col_idx, col_cells in enumerate(ws.columns, start=1):
        max_len = 0
        col_letter = get_column_letter(col_idx)
        for row_idx, cell in enumerate(col_cells, start=1):
            if row_idx > 1 and isinstance(cell.value, str):
                cell.value = _safe_excel_value(cell.value)
            val_str = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, len(val_str))
            cell.border = THIN_BORDER
            if row_idx == 1:
                cell.fill = HEADER_FILL
                cell.font = HEADER_FONT
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.font = CELL_FONT
                if isinstance(cell.value, (int, float)):
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 42)
    ws.row_dimensions[1].height = 24


def generate_excel_workbook(
    db: Session,
    student_ids: Optional[List[int]] = None,
    export_date: Optional[str] = None,
    include_sheets: Optional[List[str]] = None,
) -> Tuple[BytesIO, str]:
    now = datetime.now(timezone.utc)
    export_timestamp = now.strftime("%Y-%m-%d %H:%M:%S UTC")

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
    selected_ids = [s.id for s in students]

    # 1. Overview Sheet
    total_ac_solved = sum(s.atcoder_stats.total_solved for s in students if s.atcoder_stats)
    total_cf_solved = sum(s.codeforces_stats.total_solved for s in students if s.codeforces_stats)
    total_cc_solved = sum(s.codechef_stats.total_solved for s in students if s.codechef_stats)
    total_lc_solved = sum(s.leetcode_stats.total_solved for s in students if s.leetcode_stats)
    ac_ratings = [s.atcoder_stats.current_rating for s in students if s.atcoder_stats and s.atcoder_stats.current_rating is not None]
    cf_ratings = [s.codeforces_stats.current_rating for s in students if s.codeforces_stats and s.codeforces_stats.current_rating is not None]
    cc_ratings = [s.codechef_stats.current_rating for s in students if s.codechef_stats and s.codechef_stats.current_rating is not None]
    lc_ratings = [s.leetcode_stats.current_rating for s in students if s.leetcode_stats and s.leetcode_stats.current_rating is not None]

    overview_rows = [
        {"Metric": "Export Timestamp (UTC)", "Value": export_timestamp},
        {"Metric": "Selected Export Date", "Value": export_date or now.strftime("%Y-%m-%d")},
        {"Metric": "Total Students Exported", "Value": len(students)},
        {"Metric": "AtCoder Accounts", "Value": sum(1 for s in students if s.atcoder_username)},
        {"Metric": "Codeforces Accounts", "Value": sum(1 for s in students if s.codeforces_username)},
        {"Metric": "CodeChef Accounts", "Value": sum(1 for s in students if s.codechef_username)},
        {"Metric": "LeetCode Accounts", "Value": sum(1 for s in students if s.leetcode_username)},
        {"Metric": "Total AtCoder Solved", "Value": total_ac_solved},
        {"Metric": "Total Codeforces Solved", "Value": total_cf_solved},
        {"Metric": "Total CodeChef Solved", "Value": total_cc_solved},
        {"Metric": "Total LeetCode Solved", "Value": total_lc_solved},
        {"Metric": "Combined Total Solved", "Value": total_ac_solved + total_cf_solved + total_cc_solved + total_lc_solved},
        {"Metric": "Highest AtCoder Rating", "Value": max(ac_ratings) if ac_ratings else "N/A"},
        {"Metric": "Highest Codeforces Rating", "Value": max(cf_ratings) if cf_ratings else "N/A"},
        {"Metric": "Highest CodeChef Rating", "Value": max(cc_ratings) if cc_ratings else "N/A"},
        {"Metric": "Highest LeetCode Rating", "Value": max(lc_ratings) if lc_ratings else "N/A"},
    ]
    df_overview = pd.DataFrame(overview_rows)

    # 2. Student Statistics (Combined)
    combined_rows = []
    atcoder_rows = []
    codeforces_rows = []
    codechef_rows = []
    leetcode_rows = []

    for s in students:
        ac = s.atcoder_stats
        cf = s.codeforces_stats
        cc = s.codechef_stats
        lc = s.leetcode_stats
        ac_diff = (ac.difficulty_statistics or {}) if ac else {}
        cf_diff = (cf.difficulty_statistics or {}) if cf else {}

        ac_total = ac.total_solved if ac else 0
        cf_total = cf.total_solved if cf else 0
        cc_total = cc.total_solved if cc else 0
        lc_total = lc.total_solved if lc else 0

        row_comb = {
            "Student ID": s.id,
            "Student Name": s.name,
            "Email": s.email or "N/A",
            "Status": "Active" if s.is_active else "Inactive",
            "AtCoder Username": s.atcoder_username or "N/A",
            "AtCoder Rating": ac.current_rating if (ac and ac.current_rating is not None) else "N/A",
            "AtCoder Highest": ac.highest_rating if (ac and ac.highest_rating is not None) else "N/A",
            "AtCoder Solved": ac_total if s.atcoder_username else "N/A",
            "Codeforces Username": s.codeforces_username or "N/A",
            "Codeforces Rating": cf.current_rating if (cf and cf.current_rating is not None) else "N/A",
            "Codeforces Max Rating": cf.maximum_rating if (cf and cf.maximum_rating is not None) else "N/A",
            "Codeforces Rank": cf.current_rank if (cf and cf.current_rank) else "N/A",
            "Codeforces Solved": cf_total if s.codeforces_username else "N/A",
            "CodeChef Username": s.codechef_username or "N/A",
            "CodeChef Rating": cc.current_rating if (cc and cc.current_rating is not None) else "N/A",
            "CodeChef Solved": cc_total if s.codechef_username else "N/A",
            "LeetCode Username": s.leetcode_username or "N/A",
            "LeetCode Rating": lc.current_rating if (lc and lc.current_rating is not None) else "N/A",
            "LeetCode Solved": lc_total if s.leetcode_username else "N/A",
            "Combined Total Solved": ac_total + cf_total + cc_total + lc_total,
        }
        for d in ATCODER_DIFFICULTIES:
            row_comb[f"AC {d}"] = int(ac_diff.get(d, 0) or 0) if s.atcoder_username else "N/A"
        for d in CODEFORCES_DIFFICULTIES:
            row_comb[f"CF {d}"] = int(cf_diff.get(d, 0) or 0) if s.codeforces_username else "N/A"
        combined_rows.append(row_comb)

        # 3. AtCoder Sheet
        ac_row = {
            "Student Name": s.name,
            "AtCoder Username": s.atcoder_username or "N/A",
            "Current Rating": ac.current_rating if (ac and ac.current_rating is not None) else "N/A",
            "Highest Rating": ac.highest_rating if (ac and ac.highest_rating is not None) else "N/A",
            "Contests": ac.contest_count if (s.atcoder_username and ac) else "N/A",
            "Total Solved": ac_total if s.atcoder_username else "N/A",
        }
        for d in ATCODER_DIFFICULTIES:
            ac_row[d] = int(ac_diff.get(d, 0) or 0) if s.atcoder_username else "N/A"
        ac_row["Last Updated"] = ac.last_updated.strftime("%Y-%m-%d %H:%M UTC") if (ac and ac.last_updated) else "N/A"
        atcoder_rows.append(ac_row)

        # 4. Codeforces Sheet
        cf_row = {
            "Student Name": s.name,
            "Codeforces Username": s.codeforces_username or "N/A",
            "Current Rating": cf.current_rating if (cf and cf.current_rating is not None) else "N/A",
            "Maximum Rating": cf.maximum_rating if (cf and cf.maximum_rating is not None) else "N/A",
            "Current Rank": cf.current_rank if (cf and cf.current_rank) else "N/A",
            "Maximum Rank": cf.maximum_rank if (cf and cf.maximum_rank) else "N/A",
            "Contests": cf.contest_count if (s.codeforces_username and cf) else "N/A",
            "Total Solved": cf_total if s.codeforces_username else "N/A",
        }
        for d in CODEFORCES_DIFFICULTIES:
            cf_row[d] = int(cf_diff.get(d, 0) or 0) if s.codeforces_username else "N/A"
        cf_row["Last Updated"] = cf.last_updated.strftime("%Y-%m-%d %H:%M UTC") if (cf and cf.last_updated) else "N/A"
        codeforces_rows.append(cf_row)

        codechef_rows.append({
            "Student Name": s.name,
            "CodeChef Username": s.codechef_username or "N/A",
            "Current Rating": cc.current_rating if (cc and cc.current_rating is not None) else "N/A",
            "Highest Rating": cc.highest_rating if (cc and cc.highest_rating is not None) else "N/A",
            "Stars": cc.stars if (cc and cc.stars) else "N/A",
            "Global Rank": cc.global_rank if (cc and cc.global_rank is not None) else "N/A",
            "Total Solved": cc_total if s.codechef_username else "N/A",
        })

        leetcode_rows.append({
            "Student Name": s.name,
            "LeetCode Username": s.leetcode_username or "N/A",
            "Contest Rating": lc.current_rating if (lc and lc.current_rating is not None) else "N/A",
            "Global Ranking": lc.global_ranking if (lc and lc.global_ranking is not None) else "N/A",
            "Easy": lc.easy_solved if (s.leetcode_username and lc) else "N/A",
            "Medium": lc.medium_solved if (s.leetcode_username and lc) else "N/A",
            "Hard": lc.hard_solved if (s.leetcode_username and lc) else "N/A",
            "Total Solved": lc_total if s.leetcode_username else "N/A",
        })

    df_combined = pd.DataFrame(combined_rows) if combined_rows else pd.DataFrame(columns=["Student ID", "Student Name"])
    df_atcoder = pd.DataFrame(atcoder_rows) if atcoder_rows else pd.DataFrame(columns=["Student Name", "AtCoder Username"])
    df_codeforces = pd.DataFrame(codeforces_rows) if codeforces_rows else pd.DataFrame(columns=["Student Name", "Codeforces Username"])
    df_codechef = pd.DataFrame(codechef_rows) if codechef_rows else pd.DataFrame(columns=["Student Name", "CodeChef Username"])
    df_leetcode = pd.DataFrame(leetcode_rows) if leetcode_rows else pd.DataFrame(columns=["Student Name", "LeetCode Username"])

    # 5. Target Progress Sheet
    target_query = (
        db.query(Target)
        .join(Student, Target.student_id == Student.id)
        .options(
            joinedload(Target.student).joinedload(Student.atcoder_stats),
            joinedload(Target.student).joinedload(Student.codeforces_stats),
        )
        .order_by(Target.student_id.asc(), Target.platform.asc(), Target.id.asc())
    )
    if selected_ids:
        target_query = target_query.filter(Target.student_id.in_(selected_ids))
    elif student_ids is not None:
        target_query = target_query.filter(Target.student_id == -1)
    targets = target_query.all()

    target_rows = []
    for t in targets:
        tp = compute_target_progress(t, t.student)
        target_rows.append(
            {
                "Student Name": tp.student_name,
                "Platform": tp.platform.title(),
                "Difficulty": tp.difficulty,
                "Target": tp.target_count,
                "Actual Solved": tp.actual_solved,
                "Remaining": tp.remaining,
                "Completion %": tp.completion_pct,
                "Status": tp.status.title(),
            }
        )
    df_targets = (
        pd.DataFrame(target_rows)
        if target_rows
        else pd.DataFrame(columns=["Student Name", "Platform", "Difficulty", "Target", "Actual Solved", "Remaining", "Completion %", "Status"])
    )

    # 6. Contest History Sheet
    hist_query = (
        db.query(ContestHistory)
        .join(Student, ContestHistory.student_id == Student.id)
        .options(joinedload(ContestHistory.student))
        .order_by(ContestHistory.contest_date.desc())
    )
    if selected_ids:
        hist_query = hist_query.filter(ContestHistory.student_id.in_(selected_ids))
    elif student_ids is not None:
        hist_query = hist_query.filter(ContestHistory.student_id == -1)
    history = hist_query.all()

    history_rows = [
        {
            "Student Name": h.student.name if h.student else "N/A",
            "Platform": h.platform.title(),
            "Contest Name": h.contest_name,
            "Old Rating": h.old_rating,
            "New Rating": h.new_rating,
            "Rating Change": h.rating_change,
            "Contest Date": h.contest_date.strftime("%Y-%m-%d %H:%M UTC") if h.contest_date else "N/A",
        }
        for h in history
    ]
    df_history = (
        pd.DataFrame(history_rows)
        if history_rows
        else pd.DataFrame(columns=["Student Name", "Platform", "Contest Name", "Old Rating", "New Rating", "Rating Change", "Contest Date"])
    )

    all_sheets = [
        ("Overview", df_overview),
        ("Student Statistics", df_combined),
        ("AtCoder", df_atcoder),
        ("Codeforces", df_codeforces),
        ("CodeChef", df_codechef),
        ("LeetCode", df_leetcode),
        ("Target Progress", df_targets),
        ("Contest History", df_history),
    ]
    if include_sheets:
        allowed = {s.lower() for s in include_sheets}
        sheets_to_write = [(name, df) for name, df in all_sheets if name.lower() in allowed]
        if not sheets_to_write:
            sheets_to_write = all_sheets
    else:
        sheets_to_write = all_sheets

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet_name, df in sheets_to_write:
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            ws = writer.sheets[sheet_name]
            _style_worksheet(ws)
            if sheet_name == "Target Progress" and len(df) > 0:
                status_col = list(df.columns).index("Status") + 1
                for r_idx in range(2, len(df) + 2):
                    cell = ws.cell(row=r_idx, column=status_col)
                    if cell.value == "Achieved":
                        cell.fill = ACHIEVED_FILL

    buffer.seek(0)
    raw_date = (export_date or now.strftime("%Y-%m-%d")).replace("/", "-")
    date_tag = re.sub(r"[^0-9\-]", "", raw_date).strip("-") or now.strftime("%Y-%m-%d")
    filename = f"codetrack_export_{date_tag}_{now.strftime('%H%M%S')}.xlsx"
    return buffer, filename
