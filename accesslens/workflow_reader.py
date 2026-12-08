"""Read-only access to the enterprise workflow (tasks and task dependencies)."""
from shared.config import ENTERPRISE_DB
from shared.db import get_connection


def load_workflow() -> dict:
    """Return {"tasks": {task_id: {...}}, "edges": [(prerequisite_id, dependent_id)]}."""
    conn = get_connection(ENTERPRISE_DB)
    try:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                "SELECT t.task_id, t.task_code, t.title, t.status, t.priority, "
                "t.deadline, t.owner_id, t.required_permission_id, "
                "bp.name AS process_name, "
                "bp.owner_department_id AS process_owner_department_id "
                "FROM tasks t JOIN business_processes bp ON t.process_id = bp.process_id")
            tasks = {row["task_id"]: row for row in cur.fetchall()}
            cur.execute("SELECT prerequisite_task_id, dependent_task_id "
                        "FROM task_dependencies")
            edges = [(r["prerequisite_task_id"], r["dependent_task_id"])
                     for r in cur.fetchall()]
        finally:
            cur.close()
    finally:
        conn.close()
    return {"tasks": tasks, "edges": edges}
