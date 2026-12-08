"""Simulated enterprise API (runs on port 8001)."""
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from enterprise.dependencies import get_current_employee, require_permission
from enterprise.permissions import get_effective_permissions, has_permission
from enterprise.tokens import create_access_token
from shared.config import ENTERPRISE_DB, JWT_EXPIRY_MINUTES
from shared.db import get_connection
from shared.security import hash_password, verify_password

app = FastAPI(title="AccessLens Simulated Enterprise API")

# Used when the email does not exist, so the response time looks the same
# as for a real account (prevents revealing which emails are registered).
_DUMMY_HASH = hash_password("not-a-real-password")


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=200)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in_minutes: int
    employee_id: int
    full_name: str


def fetch_all(sql: str, params: tuple = ()) -> list[dict]:
    """Run a read-only parameterized query and return rows as dictionaries."""
    conn = get_connection(ENTERPRISE_DB)
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(sql, params)
            return cursor.fetchall()
        finally:
            cursor.close()
    finally:
        conn.close()


def find_employee_by_email(email: str) -> dict | None:
    """Fetch one employee record by email using a parameterized query."""
    rows = fetch_all(
        "SELECT employee_id, full_name, password_hash, status "
        "FROM employees WHERE email = %s",
        (email,),
    )
    return rows[0] if rows else None


@app.post("/auth/login", response_model=LoginResponse)
def login(data: LoginRequest):
    email = data.email.strip().lower()
    employee = find_employee_by_email(email)

    stored_hash = employee["password_hash"] if employee else _DUMMY_HASH
    password_ok = verify_password(data.password, stored_hash)

    if employee is None or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if employee["status"] != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    token = create_access_token(employee["employee_id"])
    return LoginResponse(
        access_token=token,
        token_type="bearer",
        expires_in_minutes=JWT_EXPIRY_MINUTES,
        employee_id=employee["employee_id"],
        full_name=employee["full_name"],
    )


@app.get("/auth/me")
def read_current_employee(current: dict = Depends(get_current_employee)):
    """Return the logged-in employee and their current effective permissions."""
    return {
        "employee_id": current["employee_id"],
        "full_name": current["full_name"],
        "email": current["email"],
        "department": current["department"],
        "permissions": sorted(get_effective_permissions(current["employee_id"])),
    }


@app.get("/finance/report-summary")
def finance_report_summary(
    current: dict = Depends(require_permission("finance.report.view")),
):
    """Read-only: number of finance-related tasks grouped by status."""
    rows = fetch_all(
        "SELECT t.status, COUNT(*) AS task_count "
        "FROM tasks t JOIN permissions p "
        "ON t.required_permission_id = p.permission_id "
        "WHERE p.code IN ('invoice.create','invoice.approve',"
        "'payment.create','payment.approve') "
        "GROUP BY t.status"
    )
    return {"requested_by": current["full_name"], "tasks_by_status": rows}


@app.get("/hr/employees")
def hr_employee_list(
    current: dict = Depends(require_permission("hr.records.view")),
):
    """Read-only: basic employee records (never includes password hashes)."""
    rows = fetch_all(
        "SELECT e.emp_code, e.full_name, d.name AS department, e.status "
        "FROM employees e JOIN departments d "
        "ON e.department_id = d.department_id "
        "ORDER BY e.employee_id"
    )
    return {"requested_by": current["full_name"], "employees": rows}



def execute_update(sql: str, params: tuple = ()) -> int:
    """Run one parameterized write and commit it. Returns rows changed."""
    conn = get_connection(ENTERPRISE_DB)
    try:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, params)
            conn.commit()
            return cursor.rowcount
        finally:
            cursor.close()
    finally:
        conn.close()


@app.get("/tasks/my")
def my_tasks(current: dict = Depends(get_current_employee)):
    """List the logged-in employee's tasks, marking tasks they can no longer do."""
    permissions = get_effective_permissions(current["employee_id"])
    rows = fetch_all(
        "SELECT t.task_code, t.title, t.status, t.priority, t.deadline, "
        "p.code AS required_permission "
        "FROM tasks t JOIN permissions p "
        "ON t.required_permission_id = p.permission_id "
        "WHERE t.owner_id = %s ORDER BY t.deadline",
        (current["employee_id"],),
    )
    for row in rows:
        row["is_blocked"] = (
            row["status"] != "completed"
            and row["required_permission"] not in permissions
        )
    return {"employee": current["full_name"], "tasks": rows}


@app.post("/tasks/{task_code}/complete")
def complete_task(
    task_code: str,
    dry_run: bool = True,
    current: dict = Depends(get_current_employee),
):
    """Complete a task. Dry run (default) checks authorization but changes nothing."""
    rows = fetch_all(
        "SELECT t.task_id, t.task_code, t.title, t.owner_id, t.status, "
        "p.code AS required_permission "
        "FROM tasks t JOIN permissions p "
        "ON t.required_permission_id = p.permission_id "
        "WHERE t.task_code = %s",
        (task_code,),
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Task not found")
    task = rows[0]

    if task["owner_id"] != current["employee_id"]:
        raise HTTPException(status_code=403, detail="You are not the owner of this task")
    if task["status"] == "completed":
        raise HTTPException(status_code=409, detail="Task is already completed")
    if not has_permission(current["employee_id"], task["required_permission"]):
        raise HTTPException(
            status_code=403,
            detail=f"Missing required permission: {task['required_permission']}",
        )

    if dry_run:
        return {
            "task_code": task["task_code"],
            "dry_run": True,
            "authorized": True,
            "message": "Authorized. No changes were made (dry run).",
        }

    changed = execute_update(
        "UPDATE tasks SET status = 'completed' "
        "WHERE task_id = %s AND owner_id = %s AND status <> 'completed'",
        (task["task_id"], current["employee_id"]),
    )
    if changed != 1:
        raise HTTPException(status_code=409, detail="Task could not be completed")
    return {"task_code": task["task_code"], "dry_run": False, "status": "completed"}