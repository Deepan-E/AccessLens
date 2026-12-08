"""Authentication dependencies for protected enterprise APIs."""
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from enterprise.permissions import has_permission
from enterprise.tokens import decode_access_token
from shared.config import ENTERPRISE_DB
from shared.db import get_connection

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def find_employee_by_id(employee_id: int) -> dict | None:
    """Fetch one employee (with department name) using a parameterized query."""
    conn = get_connection(ENTERPRISE_DB)
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT e.employee_id, e.full_name, e.email, e.status, "
                "d.name AS department "
                "FROM employees e "
                "JOIN departments d ON e.department_id = d.department_id "
                "WHERE e.employee_id = %s",
                (employee_id,),
            )
            return cursor.fetchone()
        finally:
            cursor.close()
    finally:
        conn.close()


def get_current_employee(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """Return the logged-in employee, or raise 401/403."""
    if credentials is None:
        raise _unauthorized("Missing authentication token")

    try:
        employee_id = decode_access_token(credentials.credentials)
    except (jwt.PyJWTError, ValueError):
        raise _unauthorized("Invalid or expired token")

    employee = find_employee_by_id(employee_id)
    if employee is None:
        raise _unauthorized("Invalid or expired token")

    if employee["status"] != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    return employee



def require_permission(permission: str):
    """Build a dependency that allows only employees who hold `permission`."""

    def checker(current: dict = Depends(get_current_employee)) -> dict:
        # Permissions are recalculated from the database on every request.
        if not has_permission(current["employee_id"], permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission}",
            )
        return current

    return checker