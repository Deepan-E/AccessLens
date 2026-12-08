"""Read-only access to enterprise_db. The ONLY AccessLens module that reads it."""
from dataclasses import dataclass

from shared.config import ENTERPRISE_DB
from shared.db import get_connection


@dataclass
class Snapshot:
    """In-memory copy of the enterprise access model (plain dicts and sets)."""

    employees: dict   # employee_id -> {emp_code, full_name, department_id, status, max_open_tasks}
    departments: dict  # department_id -> name
    roles: dict  # role_id -> name
    permissions: dict  # permission_id -> code
    role_permissions: dict  # role_id -> {permission_id}
    employee_roles: dict  # employee_id -> {role_id}   (only currently valid)
    employee_permissions: dict  # employee_id -> {permission_id}   (only currently valid)
    dept_allowed: dict  # department_id -> {permission_id}
    sod_rules: list  # [(permission_a_id, permission_b_id, description)]
    open_tasks: list  # [{task_id, task_code, title, required_permission_id, owner_id, priority}]


def _rows(cursor, sql):
    cursor.execute(sql)
    return cursor.fetchall()


def load_snapshot() -> Snapshot:
    """Load the current enterprise access model. Reads only, never writes."""
    conn = get_connection(ENTERPRISE_DB)
    try:
        cur = conn.cursor(dictionary=True)
        try:
            employees = {
                r["employee_id"]: r
                for r in _rows(cur, "SELECT employee_id, emp_code, full_name, "
                                    "department_id, status, max_open_tasks FROM employees")
            }
            departments = {r["department_id"]: r["name"]
                           for r in _rows(cur, "SELECT department_id, name FROM departments")}
            roles = {r["role_id"]: r["name"]
                     for r in _rows(cur, "SELECT role_id, name FROM roles")}
            permissions = {r["permission_id"]: r["code"]
                           for r in _rows(cur, "SELECT permission_id, code FROM permissions")}

            role_permissions = {rid: set() for rid in roles}
            for r in _rows(cur, "SELECT role_id, permission_id FROM role_permissions"):
                role_permissions[r["role_id"]].add(r["permission_id"])

            employee_roles = {eid: set() for eid in employees}
            for r in _rows(cur, "SELECT employee_id, role_id FROM employee_roles "
                                "WHERE expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP"):
                employee_roles[r["employee_id"]].add(r["role_id"])

            employee_permissions = {eid: set() for eid in employees}
            for r in _rows(cur, "SELECT employee_id, permission_id FROM employee_permissions "
                                "WHERE expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP"):
                employee_permissions[r["employee_id"]].add(r["permission_id"])

            dept_allowed = {did: set() for did in departments}
            for r in _rows(cur, "SELECT department_id, permission_id "
                                "FROM department_allowed_permissions"):
                dept_allowed[r["department_id"]].add(r["permission_id"])

            sod_rules = [
                (r["permission_a_id"], r["permission_b_id"], r["description"])
                for r in _rows(cur, "SELECT permission_a_id, permission_b_id, "
                                    "description FROM sod_rules")
            ]
            open_tasks = _rows(
                cur,
                "SELECT task_id, task_code, title, required_permission_id, owner_id, "
                "priority FROM tasks WHERE status <> 'completed' AND owner_id IS NOT NULL",
            )
        finally:
            cur.close()
    finally:
        conn.close()

    return Snapshot(employees, departments, roles, permissions, role_permissions,
                    employee_roles, employee_permissions, dept_allowed, sod_rules,
                    open_tasks)
