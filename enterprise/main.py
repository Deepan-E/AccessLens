"""Simulated enterprise API (runs on port 8001)."""
from fastapi import Depends, FastAPI, HTTPException, status 
from pydantic import BaseModel, Field

from enterprise.dependencies import get_current_employee      
from enterprise.permissions import get_effective_permissions 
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


def find_employee_by_email(email: str) -> dict | None:
    """Fetch one employee record by email using a parameterized query."""
    conn = get_connection(ENTERPRISE_DB)
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT employee_id, full_name, password_hash, status "
                "FROM employees WHERE email = %s",
                (email,),
            )
            return cursor.fetchone()
        finally:
            cursor.close()
    finally:
        conn.close()


@app.post("/auth/login", response_model=LoginResponse)
def login(data: LoginRequest):
    email = data.email.strip().lower()
    employee = find_employee_by_email(email)

    stored_hash = employee["password_hash"] if employee else _DUMMY_HASH
    password_ok = verify_password(data.password, stored_hash)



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