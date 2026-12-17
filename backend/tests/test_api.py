from io import BytesIO
from unittest.mock import AsyncMock, patch

import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base, get_db
from app.main import app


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


@pytest.fixture()
def client(test_db):
    return TestClient(app)


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_student_crud_and_search(client):
    # Create student with both platforms
    r1 = client.post(
        "/api/students",
        json={
            "name": "Alice Kumar",
            "atcoder_username": "alice_ac",
            "codeforces_username": "alice_cf",
            "email": "alice@example.com",
        },
    )
    assert r1.status_code == 201
    s1 = r1.json()
    assert s1["name"] == "Alice Kumar"

    # Create student with only Codeforces
    r2 = client.post(
        "/api/students",
        json={
            "name": "Bob Sharma",
            "codeforces_username": "bob_cf",
        },
    )
    assert r2.status_code == 201

    # Duplicate AtCoder username rejected
    dup = client.post(
        "/api/students",
        json={"name": "Clone", "atcoder_username": "ALICE_AC"},
    )
    assert dup.status_code == 409

    # Search by name or username
    search_res = client.get("/api/students", params={"search": "bob_cf"})
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1
    assert search_res.json()[0]["name"] == "Bob Sharma"

    # Edit student
    upd = client.put(f"/api/students/{s1['id']}", json={"name": "Alice K."})
    assert upd.status_code == 200
    assert upd.json()["name"] == "Alice K."

    # Delete Bob
    d = client.delete(f"/api/students/{r2.json()['id']}")
    assert d.status_code == 200
    assert len(client.get("/api/students").json()) == 1


def test_fetch_stats_with_error_isolation_and_targets_and_excel(client, test_db):
    s1 = client.post(
        "/api/students",
        json={
            "name": "Valid Student",
            "atcoder_username": "valid_ac",
            "codeforces_username": "valid_cf",
        },
    ).json()
    s2 = client.post(
        "/api/students",
        json={
            "name": "Invalid User",
            "atcoder_username": "bad_ac",
            "codeforces_username": "unrated_cf",
        },
    ).json()

    async def mock_ac(username: str, force_refresh: bool = False):
        if username == "bad_ac":
            raise ValueError("AtCoder user 'bad_ac' not found.")
        return {
            "current_rating": 1250,
            "highest_rating": 1310,
            "total_solved": 45,
            "contest_count": 4,
            "difficulty_statistics": {"A": 20, "B": 15, "C": 8, "D": 2, "E": 0},
            "recent_submissions": [{"problem_id": "abc350_a", "result": "AC"}],
            "contest_history": [
                {
                    "platform": "atcoder",
                    "contest_name": "ABC 350",
                    "old_rating": 1100,
                    "new_rating": 1250,
                    "rating_change": 150,
                    "contest_date": "2025-05-01T12:00:00+00:00",
                }
            ],
        }

    async def mock_cf(username: str, force_refresh: bool = False):
        if username == "unrated_cf":
            return {
                "current_rating": None,
                "maximum_rating": None,
                "current_rank": "Unrated",
                "maximum_rank": "Unrated",
                "total_solved": 5,
                "contest_count": 0,
                "difficulty_statistics": {
                    "900": 3, "1000": 2, "1100": 0, "1200": 0,
                    "1300": 0, "1400": 0, "1500": 0, "1600": 0,
                },
                "recent_submissions": [],
                "contest_history": [],
            }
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
            "recent_submissions": [{"problem_name": "Two Buttons", "verdict": "OK"}],
            "contest_history": [
                {
                    "platform": "codeforces",
                    "contest_name": "Codeforces Round 900",
                    "old_rating": 1400,
                    "new_rating": 1520,
                    "rating_change": 120,
                    "contest_date": "2025-06-01T14:35:00+00:00",
                }
            ],
        }

    with (
        patch("app.services.stats_service.fetch_atcoder_user_stats", side_effect=mock_ac),
        patch("app.services.stats_service.fetch_codeforces_user_stats", side_effect=mock_cf),
    ):
        res = client.post("/api/stats/fetch", json={"student_ids": [s1["id"], s2["id"]]})
        assert res.status_code == 200
        data = res.json()
        assert data["processed_count"] == 2
        res_by_id = {r["student_id"]: r for r in data["results"]}
        assert res_by_id[s1["id"]]["atcoder_ok"] is True
        assert res_by_id[s1["id"]]["codeforces_ok"] is True
        assert res_by_id[s2["id"]]["atcoder_ok"] is False
        assert "not found" in res_by_id[s2["id"]]["atcoder_error"]
        assert res_by_id[s2["id"]]["codeforces_ok"] is True

    # Verify persistence via GET /api/stats
    all_stats = client.get("/api/stats").json()
    assert len(all_stats) == 2
    s1_stats = next(x for x in all_stats if x["student"]["id"] == s1["id"])
    assert s1_stats["atcoder"]["total_solved"] == 45
    assert s1_stats["codeforces"]["total_solved"] == 80
    assert s1_stats["combined_total_solved"] == 125

    # Verify targets calculation (AtCoder A default=20, solved=20 -> achieved)
    targets = client.get("/api/targets", params={"student_id": s1["id"], "platform": "atcoder"}).json()
    target_a = next(t for t in targets if t["difficulty"] == "A")
    assert target_a["actual_solved"] == 20
    assert target_a["remaining"] == 0
    assert target_a["completion_pct"] == 100.0
    assert target_a["status"] == "achieved"

    # Update target A to 40 -> ongoing (50%)
    upd_t = client.put(f"/api/targets/{target_a['id']}", json={"target_count": 40})
    assert upd_t.status_code == 200
    assert upd_t.json()["status"] == "ongoing"
    assert upd_t.json()["completion_pct"] == 50.0

    # Analytics overview & leaderboard
    overview = client.get("/api/analytics/overview").json()
    assert overview["total_students"] == 2
    assert overview["highest_codeforces_rating"] == 1520
    assert overview["highest_atcoder_rating"] == 1250

    lb = client.get("/api/analytics/leaderboard").json()
    assert lb[0]["student_id"] == s1["id"]

    # Excel export
    exp = client.post("/api/export/excel", json={"student_ids": [s1["id"], s2["id"]]})
    assert exp.status_code == 200
    wb = openpyxl.load_workbook(BytesIO(exp.content))
    assert wb.sheetnames == [
        "Overview",
        "Student Statistics",
        "AtCoder",
        "Codeforces",
        "CodeChef",
        "LeetCode",
        "Target Progress",
        "Contest History",
    ]
    ws_stats = wb["Student Statistics"]
    # Verify numeric cell value for Combined Total Solved
    headers = [ws_stats.cell(row=1, column=c).value for c in range(1, ws_stats.max_column + 1)]
    comb_idx = headers.index("Combined Total Solved") + 1
    assert ws_stats.cell(row=2, column=comb_idx).value == 125


def test_import_students_csv_and_url_extraction(client):
    csv_content = (
        "Student Name,AtCoder Profile,Codeforces Profile\n"
        "Riya Verma,https://atcoder.jp/users/lrv,https://codeforces.com/profile/tourist\n"
        "Kiran Rao,,kiran_cf\n"
        "Duplicate Riya,lrv,\n"
    ).encode("utf-8")

    res = client.post(
        "/api/students/import",
        files={"file": ("students.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["imported_count"] == 2
    assert data["skipped_count"] == 1
    assert data["imported_students"][0]["atcoder_username"] == "lrv"
    assert data["imported_students"][0]["codeforces_username"] == "tourist"
    assert data["imported_students"][1]["codeforces_username"] == "kiran_cf"


def test_auth_roles_teacher_mapping_and_admin_access(client):
    # Register admin & two teachers
    admin_reg = client.post(
        "/api/auth/register",
        json={"name": "Super Admin", "email": "boss@codetrack.com", "password": "secret", "role": "admin"},
    )
    assert admin_reg.status_code == 201
    admin_token = admin_reg.json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    t1_reg = client.post(
        "/api/auth/register",
        json={"name": "Teacher One", "email": "t1@codetrack.com", "password": "secret", "role": "teacher"},
    )
    assert t1_reg.status_code == 201
    t1_id = t1_reg.json()["user"]["id"]
    t1_headers = {"Authorization": f"Bearer {t1_reg.json()['token']}"}

    t2_reg = client.post(
        "/api/auth/register",
        json={"name": "Teacher Two", "email": "t2@codetrack.com", "password": "secret", "role": "teacher"},
    )
    assert t2_reg.status_code == 201
    t2_id = t2_reg.json()["user"]["id"]
    t2_headers = {"Authorization": f"Bearer {t2_reg.json()['token']}"}

    # Public teacher list
    teachers = client.get("/api/auth/teachers").json()
    assert len(teachers) == 2

    # User registration without teacher_id must fail
    bad_user = client.post(
        "/api/auth/register",
        json={"name": "No Teacher", "email": "nt@codetrack.com", "password": "secret", "role": "user"},
    )
    assert bad_user.status_code == 400

    # User registers mapped to Teacher One
    u1_reg = client.post(
        "/api/auth/register",
        json={
            "name": "Student One",
            "email": "s1@codetrack.com",
            "password": "secret",
            "role": "user",
            "teacher_id": t1_id,
        },
    )
    assert u1_reg.status_code == 201
    u1_id = u1_reg.json()["user"]["id"]
    u1_headers = {"Authorization": f"Bearer {u1_reg.json()['token']}"}
    assert u1_reg.json()["user"]["teacher_name"] == "Teacher One"

    # Student One adds their own CP profile -> auto-mapped to Teacher One
    s_create = client.post(
        "/api/students",
        json={"name": "Student One", "codeforces_username": "s1_cf", "email": "s1@codetrack.com"},
        headers=u1_headers,
    )
    assert s_create.status_code == 201

    # Teacher One sees Student One; Teacher Two sees 0; Admin sees Student One
    assert len(client.get("/api/students", headers=t1_headers).json()) == 1
    assert len(client.get("/api/students", headers=t2_headers).json()) == 0
    assert len(client.get("/api/students", headers=admin_headers).json()) == 1

    # Non-admin cannot access /api/auth/users
    assert client.get("/api/auth/users", headers=t1_headers).status_code == 403
    assert len(client.get("/api/auth/users", headers=admin_headers).json()) == 4

    # Admin reassigns Student One to Teacher Two
    reassign = client.put(
        f"/api/auth/users/{u1_id}/assign-teacher",
        json={"teacher_id": t2_id},
        headers=admin_headers,
    )
    assert reassign.status_code == 200
    assert reassign.json()["teacher_name"] == "Teacher Two"
    assert len(client.get("/api/students", headers=t1_headers).json()) == 0
    assert len(client.get("/api/students", headers=t2_headers).json()) == 1

    # On login, user selecting Teacher One remaps back to Teacher One
    login_res = client.post(
        "/api/auth/login",
        json={"email": "s1@codetrack.com", "password": "secret", "role": "user", "teacher_id": t1_id},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["teacher_name"] == "Teacher One"
    assert len(client.get("/api/students", headers=t1_headers).json()) == 1

    # Admin can create and delete additional teachers directly
    t3_res = client.post(
        "/api/auth/teachers",
        json={"name": "Teacher Three", "email": "t3@codetrack.com", "password": "secret"},
        headers=admin_headers,
    )
    assert t3_res.status_code == 201
    t3_id = t3_res.json()["id"]
    assert len(client.get("/api/auth/teachers").json()) == 3

    # Non-admin cannot create or delete teachers
    assert client.post(
        "/api/auth/teachers",
        json={"name": "Rogue", "email": "rogue@codetrack.com", "password": "secret"},
        headers=t1_headers,
    ).status_code == 403

    del_res = client.delete(f"/api/auth/teachers/{t3_id}", headers=admin_headers)
    assert del_res.status_code == 200
    assert len(client.get("/api/auth/teachers").json()) == 2


def test_student_registration_with_profile_urls_and_strict_scoping(client):
    # Create two teachers
    t1 = client.post(
        "/api/auth/register",
        json={"name": "Prof A", "email": "profa@codetrack.com", "password": "secret", "role": "teacher"},
    ).json()
    t1_id = t1["user"]["id"]
    t1_headers = {"Authorization": f"Bearer {t1['token']}"}

    t2 = client.post(
        "/api/auth/register",
        json={"name": "Prof B", "email": "profb@codetrack.com", "password": "secret", "role": "teacher"},
    ).json()
    t2_id = t2["user"]["id"]
    t2_headers = {"Authorization": f"Bearer {t2['token']}"}

    # Student 1 registers with all 4 profile URLs mapped to Prof A
    s1 = client.post(
        "/api/auth/register",
        json={
            "name": "Pranav",
            "email": "pranav@example.com",
            "password": "secret",
            "role": "user",
            "teacher_id": t1_id,
            "leetcode_profile": "https://leetcode.com/u/pranav_lc",
            "codechef_profile": "https://www.codechef.com/users/pranav_cc",
            "atcoder_profile": "https://atcoder.jp/users/pranav_ac",
            "codeforces_profile": "https://codeforces.com/profile/pranav_cf",
        },
    )
    assert s1.status_code == 201, s1.text
    s1_headers = {"Authorization": f"Bearer {s1.json()['token']}"}

    # Student 2 registers mapped to Prof B
    s2 = client.post(
        "/api/auth/register",
        json={
            "name": "Karthik",
            "email": "karthik@example.com",
            "password": "secret",
            "role": "user",
            "teacher_id": t2_id,
            "leetcode_profile": "karthik_lc",
        },
    )
    assert s2.status_code == 201, s2.text
    s2_headers = {"Authorization": f"Bearer {s2.json()['token']}"}

    # Student 1 sees only their own profile with extracted handles
    s1_list = client.get("/api/students", headers=s1_headers).json()
    assert len(s1_list) == 1
    assert s1_list[0]["leetcode_username"] == "pranav_lc"
    assert s1_list[0]["codechef_username"] == "pranav_cc"
    assert s1_list[0]["atcoder_username"] == "pranav_ac"
    assert s1_list[0]["codeforces_username"] == "pranav_cf"

    # Student 2 sees only Karthik
    s2_list = client.get("/api/students", headers=s2_headers).json()
    assert len(s2_list) == 1
    assert s2_list[0]["name"] == "Karthik"

    # Prof A sees only Pranav; Prof B sees only Karthik
    assert [x["name"] for x in client.get("/api/students", headers=t1_headers).json()] == ["Pranav"]
    assert [x["name"] for x in client.get("/api/students", headers=t2_headers).json()] == ["Karthik"]

    # Prof A cannot access Prof B's student stats
    s2_student_id = s2_list[0]["id"]
    assert client.get(f"/api/stats/{s2_student_id}", headers=t1_headers).status_code == 403
    assert client.put(f"/api/students/{s2_student_id}", json={"name": "Hack"}, headers=t1_headers).status_code == 403
    assert client.delete(f"/api/students/{s1_list[0]['id']}", headers=s1_headers).status_code == 403
