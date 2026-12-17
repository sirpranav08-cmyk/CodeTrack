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
