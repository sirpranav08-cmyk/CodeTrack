import re
from io import BytesIO
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import Student
from app.services.target_service import seed_default_targets_for_student

ATCODER_URL_RE = re.compile(r"atcoder\.jp/users/([^/?#\s]+)", re.IGNORECASE)
CODEFORCES_URL_RE = re.compile(r"codeforces\.com/profile/([^/?#\s]+)", re.IGNORECASE)
CODECHEF_URL_RE = re.compile(r"codechef\.com/users/([^/?#\s]+)", re.IGNORECASE)
LEETCODE_URL_RE = re.compile(r"leetcode\.com/(?:u/)?([^/?#\s]+)", re.IGNORECASE)


def _norm_col(col: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(col).strip().lower()).strip()


def _clean_cell(val: Any) -> Optional[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null", "n/a", "-"):
        return None
    return s


def _extract_handle(raw: Optional[str], platform: str) -> Optional[str]:
    if not raw:
        return None
    patterns = {
        "atcoder": ATCODER_URL_RE,
        "codeforces": CODEFORCES_URL_RE,
        "codechef": CODECHEF_URL_RE,
        "leetcode": LEETCODE_URL_RE,
    }
    regex = patterns.get(platform)
    if regex:
        m = regex.search(raw)
        if m:
            return m.group(1).strip()
    if raw.lower().startswith(("http://", "https://")):
        return None
    return raw.strip()


def _detect_columns(columns: List[Any]) -> Dict[str, Optional[str]]:
    mapped: Dict[str, Optional[str]] = {
        "name": None,
        "atcoder": None,
        "codeforces": None,
        "codechef": None,
        "leetcode": None,
        "profile": None,
        "email": None,
    }
    for col in columns:
        norm = _norm_col(col)
        if mapped["name"] is None and norm in (
            "name",
            "student name",
            "full name",
            "student",
            "candidate name",
        ):
            mapped["name"] = col
        elif mapped["atcoder"] is None and (
            "atcoder" in norm or norm in ("ac", "ac id", "ac username", "ac handle")
        ):
            mapped["atcoder"] = col
        elif mapped["codeforces"] is None and (
            "codeforces" in norm
            or "codeforce" in norm
            or norm in ("cf", "cf id", "cf username", "cf handle")
        ):
            mapped["codeforces"] = col
        elif mapped["codechef"] is None and (
            "codechef" in norm or norm in ("cc", "cc id", "cc username", "cc handle")
        ):
            mapped["codechef"] = col
        elif mapped["leetcode"] is None and (
            "leetcode" in norm or norm in ("lc", "lc id", "lc username", "lc handle")
        ):
            mapped["leetcode"] = col
        elif mapped["email"] is None and "email" in norm:
            mapped["email"] = col
        elif mapped["profile"] is None and norm in (
            "profile",
            "profile url",
            "profile link",
            "url",
            "link",
            "handle",
            "username",
        ):
            mapped["profile"] = col

    return mapped


def import_students_from_bytes(
    db: Session,
    content: bytes,
    filename: str,
    teacher_id: Optional[int] = None,
) -> Dict[str, Any]:
    lower_name = (filename or "").lower()
    buf = BytesIO(content)

    try:
        if lower_name.endswith(".csv"):
            df = pd.read_csv(buf)
        elif lower_name.endswith((".xlsx", ".xls")):
            df = pd.read_excel(buf)
        else:
            raise ValueError("Unsupported file format. Please upload a .xlsx, .xls, or .csv file.")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Could not parse uploaded file: {exc}") from exc

    if df.empty:
        return {
            "imported_count": 0,
            "skipped_count": 0,
            "error_count": 0,
            "imported_students": [],
            "skipped_details": [],
            "errors": ["The uploaded sheet is empty."],
        }

    col_map = _detect_columns(list(df.columns))
    if not col_map["name"]:
        raise ValueError("Could not find a 'Name' column. Include a column named 'Name' or 'Student Name'.")
    if not any([col_map["atcoder"], col_map["codeforces"], col_map["codechef"], col_map["leetcode"], col_map["profile"]]):
        raise ValueError(
            "Could not find a profile/username column. Include 'AtCoder', 'Codeforces', 'CodeChef', 'LeetCode', or 'Profile' columns."
        )

    imported_students: List[Dict[str, Any]] = []
    skipped_details: List[str] = []
    errors: List[str] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        name = _clean_cell(row.get(col_map["name"]))
        if not name:
            continue

        ac_user = _extract_handle(_clean_cell(row.get(col_map["atcoder"])) if col_map["atcoder"] else None, "atcoder")
        cf_user = _extract_handle(_clean_cell(row.get(col_map["codeforces"])) if col_map["codeforces"] else None, "codeforces")
        cc_user = _extract_handle(_clean_cell(row.get(col_map["codechef"])) if col_map["codechef"] else None, "codechef")
        lc_user = _extract_handle(_clean_cell(row.get(col_map["leetcode"])) if col_map["leetcode"] else None, "leetcode")
        raw_profile = _clean_cell(row.get(col_map["profile"])) if col_map["profile"] else None
        email = _clean_cell(row.get(col_map["email"])) if col_map["email"] else None

        if raw_profile:
            lp = raw_profile.lower()
            if not ac_user and "atcoder.jp" in lp:
                ac_user = _extract_handle(raw_profile, "atcoder")
            elif not cf_user and "codeforces.com" in lp:
                cf_user = _extract_handle(raw_profile, "codeforces")
            elif not cc_user and "codechef.com" in lp:
                cc_user = _extract_handle(raw_profile, "codechef")
            elif not lc_user and "leetcode.com" in lp:
                lc_user = _extract_handle(raw_profile, "leetcode")
            elif not any([ac_user, cf_user, cc_user, lc_user]):
                cf_user = _extract_handle(raw_profile, "codeforces")

        if not any([ac_user, cf_user, cc_user, lc_user]):
            errors.append(f"Row {row_num} ({name}): No valid platform username/URL found.")
            continue

        dup_reasons: List[str] = []
        checks = [
            ("AtCoder", Student.atcoder_username, ac_user),
            ("Codeforces", Student.codeforces_username, cf_user),
            ("CodeChef", Student.codechef_username, cc_user),
            ("LeetCode", Student.leetcode_username, lc_user),
        ]
        for label, col, val in checks:
            if val and db.query(Student).filter(func.lower(col) == val.lower()).first():
                dup_reasons.append(f"{label} '{val}' already exists")

        if dup_reasons:
            skipped_details.append(f"Row {row_num} ({name}): {', '.join(dup_reasons)}")
            continue

        student = Student(
            name=name[:120],
            atcoder_username=ac_user[:80] if ac_user else None,
            codeforces_username=cf_user[:80] if cf_user else None,
            codechef_username=cc_user[:80] if cc_user else None,
            leetcode_username=lc_user[:80] if lc_user else None,
            email=email[:255] if email else None,
            teacher_id=teacher_id,
            is_active=True,
        )
        db.add(student)
        db.commit()
        db.refresh(student)
        seed_default_targets_for_student(db, student.id)
        imported_students.append(
            {
                "id": student.id,
                "name": student.name,
                "atcoder_username": student.atcoder_username,
                "codeforces_username": student.codeforces_username,
                "codechef_username": student.codechef_username,
                "leetcode_username": student.leetcode_username,
            }
        )

    return {
        "imported_count": len(imported_students),
        "skipped_count": len(skipped_details),
        "error_count": len(errors),
        "imported_students": imported_students,
        "skipped_details": skipped_details,
        "errors": errors,
    }
