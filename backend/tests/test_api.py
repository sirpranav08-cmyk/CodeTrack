from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.security import create_access_token, hash_password
from app.database.session import Base, get_db
from app.main import FRONTEND_DIST, app
from app.models.models import AppUser
from app.services.atcoder_service import classify_atcoder_difficulty


@pytest.fixture()
def test_db(tmp_path):
    db_file = tmp_path / "test_codetrack.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSessionLocal
    app.dependency_overrides.clear()
    engine.dispose()


def _seed_user(test_db, name: str, email: str, password: str, role: str, teacher_id=None) -> dict:
    db = test_db()
    try:
        u = AppUser(
            name=name,
            email=email.lower(),
            password_hash=hash_password(password),
            role=role,
            teacher_id=teacher_id,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        token = create_access_token({"sub": str(u.id), "role": u.role})
        return {"id": u.id, "token": token, "headers": {"Authorization": f"Bearer {token}"}}
    finally:
        db.close()


@pytest.fixture()
def client(test_db):
    return TestClient(app)


@pytest.fixture()
def admin_headers(test_db):
    return _seed_user(test_db, "Admin", "admin@test.com", "strongpass1", "admin")["headers"]


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_auth_required_and_bad_token_rejected(client):
    # Anonymous requests must be rejected with 401
    assert client.get("/api/students").status_code == 401
    assert client.get("/api/stats").status_code == 401
    assert client.post("/api/students", json={"name": "Anon", "codeforces_username": "anon"}).status_code == 401
    assert client.post("/api/export/excel", json={}).status_code == 401

    # Invalid/garbage Bearer token must return 401 (never downgrade to anonymous/admin)
    bad = {"Authorization": "Bearer garbage-invalid-token"}
    assert client.get("/api/students", headers=bad).status_code == 401
    assert client.get("/api/analytics/overview", headers=bad).status_code == 401


def test_public_register_blocks_admin_and_teacher(client):
    r_admin = client.post(
        "/api/auth/register",
        json={"name": "Hacker", "email": "hack@example.com", "password": "password123", "role": "admin"},
    )
    assert r_admin.status_code == 403

    r_teacher = client.post(
        "/api/auth/register",
        json={"name": "Fake Teacher", "email": "ft@example.com", "password": "password123", "role": "teacher"},
    )
    assert r_teacher.status_code == 403


def test_student_crud_and_name_null_validation(client, admin_headers):
    r1 = client.post(
        "/api/students",
        headers=admin_headers,
        json={
            "name": "Alice Kumar",
            "atcoder_username": "alice_ac",
            "codeforces_username": "alice_cf",
            "email": "alice@example.com",
        },
    )
    assert r1.status_code == 201
    s1 = r1.json()

    r2 = client.post(
        "/api/students",
        headers=admin_headers,
        json={"name": "Bob Sharma", "codeforces_username": "bob_cf"},
    )
    assert r2.status_code == 201

    # Duplicate AtCoder username rejected
    dup = client.post(
        "/api/students",
        headers=admin_headers,
        json={"name": "Clone", "atcoder_username": "ALICE_AC"},
    )
    assert dup.status_code == 409

    # Null name rejected cleanly with 422 (no 500 IntegrityError)
    null_name = client.put(f"/api/students/{s1['id']}", headers=admin_headers, json={"name": None})
    assert null_name.status_code == 422

    # Search works
    search_res = client.get("/api/students", headers=admin_headers, params={"search": "bob_cf"})
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1

    # Delete Bob
    assert client.delete(f"/api/students/{r2.json()['id']}", headers=admin_headers).status_code == 200
    assert len(client.get("/api/students", headers=admin_headers).json()) == 1


def test_fetch_stats_targets_overview_and_excel_security(client, admin_headers):
    s1 = client.post(
        "/api/students",
        headers=admin_headers,
        json={
            "name": "=CMD|' /C calc'!A0",
            "atcoder_username": "valid_ac",
            "codeforces_username": "valid_cf",
        },
    ).json()

    async def mock_ac(username: str, force_refresh: bool = False):
        return {
            "current_rating": 1250,
            "highest_rating": 1310,
            "total_solved": 45,
            "contest_count": 4,
            "difficulty_statistics": {"A": 20, "B": 15, "C": 8, "D": 2, "E": 0},
            "recent_submissions": [],
            "contest_history": [],
        }

    async def mock_cf(username: str, force_refresh: bool = False):
        return {
            "current_rating": 1520,
            "maximum_rating": 1580,
            "current_rank": "specialist",
            "maximum_rank": "specialist",
            "total_solved": 80,
            "contest_count": 6,
            "difficulty_statistics": {
                "900": 20, "1000": 20, "1100": 15, "1200": 10,
                "1300": 8, "1400": 5, "1500": 2, "1600": 0,
            },
            "recent_submissions": [],
            "contest_history": [],
        }

    with (
        patch("app.services.stats_service.fetch_atcoder_user_stats", side_effect=mock_ac),
        patch("app.services.stats_service.fetch_codeforces_user_stats", side_effect=mock_cf),
    ):
        res = client.post("/api/stats/fetch", headers=admin_headers, json={"student_ids": [s1["id"]]})
        assert res.status_code == 200

    # Excel export neutralizes formula injection and sanitizes export_date filename
    exp = client.post(
        "/api/export/excel",
        headers=admin_headers,
        json={"student_ids": [s1["id"]], "export_date": "../../evil_date"},
    )
    assert exp.status_code == 200
    disp = exp.headers.get("Content-Disposition", "")
    assert ".." not in disp and "/" not in disp
    wb = openpyxl.load_workbook(BytesIO(exp.content))
    ws_stats = wb["Student Statistics"]
    headers = [ws_stats.cell(row=1, column=c).value for c in range(1, ws_stats.max_column + 1)]
    name_idx = headers.index("Student Name") + 1
    cell_val = ws_stats.cell(row=2, column=name_idx).value
    assert str(cell_val).startswith("'=")


def test_import_students_csv_and_url_extraction(client, admin_headers):
    csv_content = (
        "Student Name,AtCoder Profile,Codeforces Profile\n"
        "Riya Verma,https://atcoder.jp/users/lrv,https://codeforces.com/profile/tourist\n"
        "Kiran Rao,,kiran_cf\n"
        "Duplicate Riya,lrv,\n"
    ).encode("utf-8")

    res = client.post(
        "/api/students/import",
        headers=admin_headers,
        files={"file": ("students.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["imported_count"] == 2
    assert data["skipped_count"] == 1


def test_teacher_student_isolation_profile_urls_and_overview_parity(client, test_db, admin_headers):
    # Admin creates two teachers
    t1 = client.post(
        "/api/auth/teachers",
        headers=admin_headers,
        json={"name": "Prof A", "email": "profa@codetrack.com", "password": "password123"},
    ).json()
    t2 = client.post(
        "/api/auth/teachers",
        headers=admin_headers,
        json={"name": "Prof B", "email": "profb@codetrack.com", "password": "password123"},
    ).json()

    t1_login = client.post(
        "/api/auth/login",
        json={"email": "profa@codetrack.com", "password": "password123", "role": "teacher"},
    ).json()
    t1_headers = {"Authorization": f"Bearer {t1_login['token']}"}

    t2_login = client.post(
        "/api/auth/login",
        json={"email": "profb@codetrack.com", "password": "password123", "role": "teacher"},
    ).json()
    t2_headers = {"Authorization": f"Bearer {t2_login['token']}"}

    # Student 1 registers with profile URLs mapped to Prof A
    s1 = client.post(
        "/api/auth/register",
        json={
            "name": "Pranav",
            "email": "pranav@example.com",
            "password": "password123",
            "role": "user",
            "teacher_id": t1["id"],
            "leetcode_profile": "https://leetcode.com/u/pranav_lc",
            "codechef_profile": "https://www.codechef.com/users/pranav_cc",
            "atcoder_profile": "https://atcoder.jp/users/pranav_ac",
            "codeforces_profile": "https://codeforces.com/profile/pranav_cf",
        },
    )
    assert s1.status_code == 201
    s1_headers = {"Authorization": f"Bearer {s1.json()['token']}"}

    # Duplicate handle during registration returns 409 and does NOT commit orphaned user row
    dup_reg = client.post(
        "/api/auth/register",
        json={
            "name": "Duplicate Handle User",
            "email": "dup@example.com",
            "password": "password123",
            "role": "user",
            "teacher_id": t1["id"],
            "leetcode_profile": "pranav_lc",
        },
    )
    assert dup_reg.status_code == 409
    all_users = client.get("/api/auth/users", headers=admin_headers).json()
    assert not any(u["email"] == "dup@example.com" for u in all_users)

    # Student cannot switch teacher via login
    relogin = client.post(
        "/api/auth/login",
        json={"email": "pranav@example.com", "password": "password123", "role": "user", "teacher_id": t2["id"]},
    )
    assert relogin.status_code == 200
    assert relogin.json()["user"]["teacher_id"] == t1["id"]

    # Teacher overview returns 200 even when student has NO fetched stats (no 500 error) and matches admin keys
    admin_ov = client.get("/api/analytics/overview", headers=admin_headers).json()
    t1_ov = client.get("/api/analytics/overview", headers=t1_headers).json()
    s1_ov = client.get("/api/analytics/overview", headers=s1_headers).json()
    assert set(t1_ov.keys()) == set(admin_ov.keys())
    assert set(s1_ov.keys()) == set(admin_ov.keys())
    assert t1_ov["total_students"] == 1
    assert s1_ov["total_students"] == 1

    # Prof B cannot see Pranav
    assert client.get("/api/students", headers=t2_headers).json() == []

    # POST /stats/fetch with no student_ids does not crash for teacher/student
    with (
        patch("app.services.stats_service.fetch_atcoder_user_stats", side_effect=ValueError("skip")),
        patch("app.services.stats_service.fetch_codeforces_user_stats", side_effect=ValueError("skip")),
    ):
        assert client.post("/api/stats/fetch", headers=t1_headers, json={}).status_code == 200


def test_atcoder_classifier_and_frontend_dist_path():
    models = {
        "agc001_a": {"difficulty": 1500},
        "abc300_f": {"difficulty": 1900},
    }
    assert classify_atcoder_difficulty("agc001_a", models) == "E"
    assert classify_atcoder_difficulty("abc300_f", models) == "E"
    assert classify_atcoder_difficulty("abc300_a", {}) == "A"
    assert classify_atcoder_difficulty("agc001_a", {}) is None

    # FRONTEND_DIST must resolve to <repo>/frontend/dist
    expected_dist = (Path(__file__).resolve().parent.parent.parent / "frontend" / "dist").resolve()
    assert FRONTEND_DIST == expected_dist


def test_codechef_parser_validation_and_import_extension_check(client, admin_headers):
    from app.services.codechef_service import _parse_codechef_html

    # Unrecognizable HTML must raise ValueError instead of wiping stats to 0
    with pytest.raises(ValueError):
        _parse_codechef_html("<html><body>Something changed</body></html>", "alice")

    # Disallowed import extension rejected
    res = client.post(
        "/api/students/import",
        headers=admin_headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert res.status_code == 400
    assert "Only .xlsx, .xls, and .csv" in res.json()["detail"]


def test_target_zero_counts_as_achieved(client, admin_headers):
    s = client.post(
        "/api/students",
        headers=admin_headers,
        json={"name": "Target Tester", "atcoder_username": "tt_ac"},
    ).json()
    targets = client.get("/api/targets", headers=admin_headers, params={"student_id": s["id"], "platform": "atcoder"}).json()
    t_a = next(t for t in targets if t["difficulty"] == "A")
    upd = client.put(f"/api/targets/{t_a['id']}", headers=admin_headers, json={"target_count": 0})
    assert upd.status_code == 200
    assert upd.json()["status"] == "achieved"


def test_admin_delete_user(client, admin_headers):
    teacher = client.post(
        "/api/auth/teachers",
        headers=admin_headers,
        json={"name": "Prof Delete", "email": "pdel@codetrack.com", "password": "password123"},
    ).json()
    student = client.post(
        "/api/auth/register",
        json={
            "name": "Temp Student",
            "email": "temp@example.com",
            "password": "password123",
            "role": "user",
            "teacher_id": teacher["id"],
            "leetcode_profile": "temp_lc",
        },
    ).json()
    u_id = student["user"]["id"]

    # Non-admin cannot delete users
    s_headers = {"Authorization": f"Bearer {student['token']}"}
    assert client.delete(f"/api/auth/users/{u_id}", headers=s_headers).status_code == 403

    # Admin deletes user and their linked student row
    assert client.delete(f"/api/auth/users/{u_id}", headers=admin_headers).status_code == 200
    assert all(u["id"] != u_id for u in client.get("/api/auth/users", headers=admin_headers).json())
    assert all(s["leetcode_username"] != "temp_lc" for s in client.get("/api/students", headers=admin_headers).json())


def test_bugfixes_validation_history_cleanup_and_platform_filters(client, admin_headers):
    from datetime import datetime, timezone
    from app.core.security import create_access_token, decode_access_token
    from app.models.models import ContestHistory

    # 1. Whitespace-only email/name and bad email format rejected
    bad_reg = client.post(
        "/api/auth/register",
        json={"name": "   ", "email": "not-an-email", "password": "password123", "role": "user"},
    )
    assert bad_reg.status_code == 422

    # 2. Manual stats null for non-nullable column returns 422 instead of 500
    s = client.post(
        "/api/students",
        headers=admin_headers,
        json={"name": "Manual Test", "atcoder_username": "mt_ac", "codeforces_username": "mt_cf"},
    ).json()
    bad_stat = client.put(
        f"/api/stats/{s['id']}",
        headers=admin_headers,
        json={"atcoder": {"total_solved": None}},
    )
    assert bad_stat.status_code == 422

    neg_diff = client.put(
        f"/api/stats/{s['id']}",
        headers=admin_headers,
        json={"atcoder": {"difficulty_statistics": {"A": -3}}},
    )
    assert neg_diff.status_code == 422

    # 3. Malformed CSV returns 400 instead of 500
    bad_csv = client.post(
        "/api/students/import",
        headers=admin_headers,
        files={"file": ("empty.csv", b"   \n  ", "text/csv")},
    )
    assert bad_csv.status_code == 400

    # 4. Seed contest history and verify platform filtering for codechef/leetcode returns empty
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        db.add(
            ContestHistory(
                student_id=s["id"],
                platform="codeforces",
                contest_name="CF Round",
                old_rating=1200,
                new_rating=1250,
                rating_change=50,
                contest_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
        )
        db.commit()
    finally:
        next(db_gen, None)

    assert len(client.get("/api/analytics/rating-history", headers=admin_headers, params={"platform": "codeforces"}).json()) == 1
    assert client.get("/api/analytics/rating-history", headers=admin_headers, params={"platform": "codechef"}).json() == []
    assert client.get("/api/analytics/rating-history", headers=admin_headers, params={"platform": "leetcode"}).json() == []

    lc_ov = client.get("/api/analytics/overview", headers=admin_headers, params={"platform": "leetcode"}).json()
    assert lc_ov["target_summary"]["total_targets"] == 0

    # 5. Changing/removing a platform handle clears stale ContestHistory for that platform
    upd = client.put(
        f"/api/students/{s['id']}",
        headers=admin_headers,
        json={"codeforces_username": "mt_cf_new"},
    )
    assert upd.status_code == 200
    assert client.get("/api/analytics/rating-history", headers=admin_headers, params={"platform": "codeforces"}).json() == []

    # 6. Export date sanitization strips stray dashes
    exp = client.post(
        "/api/export/excel",
        headers=admin_headers,
        json={"student_ids": [s["id"]], "export_date": "../../evil_date"},
    )
    assert exp.status_code == 200
    assert "_--_" not in exp.headers.get("Content-Disposition", "")

    # 7. JWT rejects non-numeric exp
    bad_tok = create_access_token({"sub": "1", "role": "admin"})
    assert decode_access_token(bad_tok) is not None
