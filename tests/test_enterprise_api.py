"""Automated tests for the simulated enterprise API (read-only, no data changes)."""
import pytest
from fastapi.testclient import TestClient

from enterprise.main import app
from enterprise.permissions import get_effective_permissions, has_permission
from enterprise.tokens import create_access_token

client = TestClient(app)

PASSWORD = "Password@123"


def auth_headers(email: str, password: str = PASSWORD) -> dict:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


# ---------- permission engine ----------
def test_arun_effective_permissions():
    assert get_effective_permissions(2) == {
        "email.access", "finance.report.view", "invoice.approve", "payment.approve",
    }


def test_has_permission_true_and_false():
    assert has_permission(2, "invoice.approve") is True
    assert has_permission(2, "hr.records.edit") is False


def test_disabled_and_unknown_employee_have_no_permissions():
    assert get_effective_permissions(7) == set()
    assert get_effective_permissions(0) == set()


# ---------- login ----------
def test_login_success_hides_sensitive_data():
    response = client.post(
        "/auth/login", json={"email": "arun.kumar@example.test", "password": PASSWORD}
    )
    body = response.json()
    assert response.status_code == 200
    assert body["employee_id"] == 2
    assert "password_hash" not in body


def test_login_wrong_password_and_unknown_email_look_identical():
    wrong = client.post(
        "/auth/login", json={"email": "arun.kumar@example.test", "password": "bad"}
    )
    unknown = client.post(
        "/auth/login", json={"email": "nobody@example.test", "password": PASSWORD}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_disabled_account_rejected():
    response = client.post(
        "/auth/login", json={"email": "latha.reddy@example.test", "password": PASSWORD}
    )
    assert response.status_code == 403


# ---------- authentication ----------
def test_missing_and_invalid_token_rejected():
    assert client.get("/auth/me").status_code == 401
    bad = {"Authorization": "Bearer not.a.real.token"}
    assert client.get("/auth/me", headers=bad).status_code == 401


def test_valid_token_of_disabled_account_is_rejected():
    token = create_access_token(7)  # Latha, disabled
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/auth/me", headers=headers).status_code == 403


def test_me_returns_current_permissions():
    response = client.get("/auth/me", headers=auth_headers("arun.kumar@example.test"))
    assert response.status_code == 200
    assert response.json()["department"] == "Finance"
    assert "payment.approve" in response.json()["permissions"]


# ---------- RBAC enforcement ----------
def test_finance_user_can_view_finance_but_not_hr():
    headers = auth_headers("arun.kumar@example.test")
    assert client.get("/finance/report-summary", headers=headers).status_code == 200
    assert client.get("/hr/employees", headers=headers).status_code == 403


def test_hr_user_can_view_hr_but_not_finance():
    headers = auth_headers("sunita.verma@example.test")
    hr = client.get("/hr/employees", headers=headers)
    assert hr.status_code == 200
    assert len(hr.json()["employees"]) == 13
    assert client.get("/finance/report-summary", headers=headers).status_code == 403


def test_protected_endpoint_without_token_rejected():
    assert client.get("/hr/employees").status_code == 401


# ---------- tasks ----------
def test_arun_owns_four_unblocked_tasks():
    response = client.get("/tasks/my", headers=auth_headers("arun.kumar@example.test"))
    tasks = response.json()["tasks"]
    codes = {t["task_code"] for t in tasks}
    assert {"T-1041", "T-1042", "T-1043", "T-2209"} <= codes
    assert all(not t["is_blocked"] for t in tasks)


def test_divya_has_a_blocked_task():
    response = client.get("/tasks/my", headers=auth_headers("divya.shah@example.test"))
    assert any(t["is_blocked"] for t in response.json()["tasks"])


def test_dry_run_completion_authorized_and_changes_nothing():
    headers = auth_headers("arun.kumar@example.test")
    response = client.post("/tasks/T-1041/complete", headers=headers)
    assert response.status_code == 200
    assert response.json()["dry_run"] is True
    tasks = client.get("/tasks/my", headers=headers).json()["tasks"]
    t1041 = next(t for t in tasks if t["task_code"] == "T-1041")
    assert t1041["status"] != "completed"


def test_non_owner_cannot_complete_task():
    headers = auth_headers("meera.nair@example.test")
    assert client.post("/tasks/T-1041/complete", headers=headers).status_code == 403


def test_unknown_task_returns_404():
    headers = auth_headers("arun.kumar@example.test")
    assert client.post("/tasks/T-9999/complete", headers=headers).status_code == 404

