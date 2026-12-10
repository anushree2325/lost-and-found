import io
import json
from pathlib import Path
import sys

import pytest
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from services.store import LocalFallbackStore


@pytest.fixture()
def client(tmp_path):
    db_path = tmp_path / "test_db.json"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    store = LocalFallbackStore(db_path=db_path, upload_dir=upload_dir)
    app = create_app(custom_store=store)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def _auth_header(token: str):
    return {"Authorization": f"Bearer {token}"}


def _make_test_png(color=(30, 80, 210)) -> io.BytesIO:
    buf = io.BytesIO()
    Image.new("RGB", (120, 90), color=color).save(buf, format="PNG")
    buf.seek(0)
    return buf


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert "storage_mode" in data
    assert "ai_mode" in data


def test_register_login_and_rbac(client):
    # Register new student
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Priya Nair",
            "email": "priya@campus.edu",
            "password": "password123",
            "student_id": "ME2026-077",
            "campus_department": "Mechanical Engineering",
        },
    )
    assert reg.status_code == 201
    student_token = reg.get_json()["token"]
    assert reg.get_json()["user"]["role"] == "student"

    # Student cannot access admin endpoint
    admin_res = client.get("/api/admin/overview", headers=_auth_header(student_token))
    assert admin_res.status_code == 403

    # Seeded admin can log in and access admin overview
    login = client.post(
        "/api/auth/login",
        json={"email": "admin@campus.edu", "password": "admin123"},
    )
    assert login.status_code == 200
    admin_token = login.get_json()["token"]

    admin_ok = client.get("/api/admin/overview", headers=_auth_header(admin_token))
    assert admin_ok.status_code == 200
    assert len(admin_ok.get_json()["reports"]) >= 1


def test_full_coordinator_matching_privacy_and_verification_flow(client):
    # Student 1 reports a lost backpack
    s1_login = client.post("/api/auth/login", json={"email": "student@campus.edu", "password": "student123"})
    s1_token = s1_login.get_json()["token"]

    # Student 2 logs in
    s2_login = client.post("/api/auth/login", json={"email": "maya.patel@campus.edu", "password": "student123"})
    s2_token = s2_login.get_json()["token"]

    lost_res = client.post(
        "/api/reports",
        headers=_auth_header(s1_token),
        json={
            "type": "lost",
            "item_name": "North Face Borealis Backpack",
            "category": "Bags & Backpacks",
            "color": "Blue",
            "description": "Blue campus backpack with laptop sleeve left outside Science Building.",
            "confidential_details": "Has a yellow NASA patch inside the front pocket and a silver USB drive.",
            "location": "Science Building - Atrium",
            "date": "2026-12-10",
            "time": "10:00",
        },
    )
    assert lost_res.status_code == 201
    lost_id = lost_res.get_json()["report"]["id"]
    assert len(lost_res.get_json()["workflow"]["steps"]) == 7

    # Student 2 submits a matching found backpack WITH an uploaded PNG image
    png = _make_test_png()
    found_res = client.post(
        "/api/reports",
        headers=_auth_header(s2_token),
        data={
            "type": "found",
            "item_name": "Blue North Face Backpack",
            "category": "Bags & Backpacks",
            "color": "Blue",
            "description": "Found a blue backpack with padded laptop compartment in Science Building atrium.",
            "confidential_details": "Inside front pocket there is a yellow NASA patch and a silver USB flash drive.",
            "location": "Science Building - Atrium",
            "date": "2026-12-10",
            "time": "11:15",
            "image": (png, "backpack.png"),
        },
        content_type="multipart/form-data",
    )
    assert found_res.status_code == 201
    found_data = found_res.get_json()
    found_id = found_data["report"]["id"]
    assert found_data["report"]["image_url"].startswith("/api/uploads/")
    assert len(found_data["matches"]) >= 1
    match_id = found_data["matches"][0]["id"]
    assert found_data["matches"][0]["confidence_score"] >= 70

    # Student 1 views found report BEFORE verification: confidential_details MUST be redacted
    pre_view = client.get(f"/api/reports/{found_id}", headers=_auth_header(s1_token))
    assert pre_view.status_code == 200
    pre_rep = pre_view.get_json()["report"]
    assert pre_rep["confidential_details"] is None
    assert pre_rep["has_confidential_details"] is True
    assert pre_rep["ai_analysis"]["confidential_clues"] == []
    assert pre_rep["reporter_email"] == ""

    # Student 1 fetches verification questions (questions must NOT leak NASA or USB)
    ver_get = client.get(f"/api/verifications/{match_id}", headers=_auth_header(s1_token))
    assert ver_get.status_code == 200
    questions = ver_get.get_json()["verification"]["questions"]
    assert len(questions) >= 2
    for q in questions:
        assert "nasa" not in q["question"].lower()
        assert "usb" not in q["question"].lower()

    # Student 1 submits accurate ownership answers
    submit = client.post(
        f"/api/verifications/{match_id}/submit",
        headers=_auth_header(s1_token),
        json={
            "answers": [
                {"question_id": questions[0]["id"], "answer": "There is a yellow NASA patch inside the front pocket."},
                {"question_id": questions[1]["id"], "answer": "A silver USB flash drive is inside the front pocket."},
                {"question_id": questions[2]["id"], "answer": "North Face Borealis lost in Science Building atrium around 10am."},
            ]
        },
    )
    assert submit.status_code == 200
    sub_data = submit.get_json()
    assert sub_data["verification"]["verdict"] == "verified"
    assert sub_data["verification"]["score"] >= 75

    # Student 1 views found report AFTER verification: confidential details & contact unlocked
    post_view = client.get(f"/api/reports/{found_id}", headers=_auth_header(s1_token))
    assert post_view.status_code == 200
    post_rep = post_view.get_json()["report"]
    assert post_rep["confidential_details"] is not None
    assert post_rep["status"] == "verified"
    assert post_rep["id"] == found_id

    # Admin marks match returned
    admin_login = client.post("/api/auth/login", json={"email": "admin@campus.edu", "password": "admin123"})
    admin_token = admin_login.get_json()["token"]
    resolve = client.post(
        f"/api/admin/matches/{match_id}/resolve",
        headers=_auth_header(admin_token),
        json={"action": "mark_returned", "admin_notes": "Student picked up item with campus ID."},
    )
    assert resolve.status_code == 200
    assert resolve.get_json()["match"]["status"] == "resolved"

    lost_after = client.get(f"/api/reports/{lost_id}", headers=_auth_header(admin_token)).get_json()["report"]
    assert lost_after["status"] == "returned"

    # Dashboard & History endpoints reflect active counts and returned history
    dash_res = client.get("/api/dashboard", headers=_auth_header(s1_token))
    assert dash_res.status_code == 200
    dash = dash_res.get_json()
    assert "active_lost" in dash["stats"]
    assert "active_found" in dash["stats"]
    assert "pending_verification" in dash["stats"]
    assert isinstance(dash["lost_items"], list)
    assert isinstance(dash["found_items"], list)

    hist_res = client.get("/api/history", headers=_auth_header(s1_token))
    assert hist_res.status_code == 200
    hist = hist_res.get_json()
    assert any(r["id"] == lost_id for r in hist["returned_reports"])
    assert len(hist["workflows"]) >= 1
