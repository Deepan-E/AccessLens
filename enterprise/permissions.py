
from shared.config import ENTERPRISE_DB
from shared.db import get_connection


def get_effective_permissions(employee_id: int) -> set[str]:
    """Return all currently valid permissions of an active employee."""

    query = """
        SELECT p.code
        FROM employees e
        JOIN employee_roles er
            ON e.employee_id = er.employee_id
        JOIN role_permissions rp
            ON er.role_id = rp.role_id
        JOIN permissions p
            ON rp.permission_id = p.permission_id
        WHERE e.employee_id = %s
          AND e.status = 'active'
          AND (
              er.expires_at IS NULL
              OR er.expires_at > CURRENT_TIMESTAMP
          )

        UNION

        SELECT p.code
        FROM employees e
        JOIN employee_permissions ep
            ON e.employee_id = ep.employee_id
        JOIN permissions p
            ON ep.permission_id = p.permission_id
        WHERE e.employee_id = %s
          AND e.status = 'active'
          AND (
              ep.expires_at IS NULL
              OR ep.expires_at > CURRENT_TIMESTAMP
          )
    """

    conn = get_connection(ENTERPRISE_DB)

    try:
        cursor = conn.cursor()

        try:
            cursor.execute(
                query,
                (employee_id, employee_id)
            )

            return {row[0] for row in cursor.fetchall()}

        finally:
            cursor.close()

    finally:
        conn.close()


def has_permission(employee_id: int, permission: str) -> bool:
    """Check whether an employee currently holds a permission."""

    return permission in get_effective_permissions(employee_id)
