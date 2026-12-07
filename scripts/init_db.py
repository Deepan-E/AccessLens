"""Creates both databases and seeds the fictional enterprise data.

Run from the project root:   python -m scripts.init_db
WARNING: this DROPS and recreates enterprise_db and accesslens_db.
"""
import re
from pathlib import Path

from shared import config
from shared.db import get_connection
from scripts.seed_enterprise import seed

DB_DIR = Path(__file__).resolve().parent.parent / "database"


def run_sql_file(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"--.*", "", text)  # strip comments
    conn = get_connection()
    cur = conn.cursor()
    try:
        for stmt in (s.strip() for s in text.split(";")):
            if stmt:
                cur.execute(stmt)
        conn.commit()
    finally:
        cur.close()
        conn.close()


def summary() -> None:
    conn = get_connection(config.ENTERPRISE_DB)
    cur = conn.cursor()
    print("\nRow counts in enterprise_db:")
    for t in ["departments", "employees", "roles", "permissions", "role_permissions",
              "employee_roles", "department_allowed_permissions", "sod_rules",
              "business_processes", "tasks", "task_dependencies"]:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        print(f"  {t:<32}{cur.fetchone()[0]}")

    cur.execute("""
        SELECT DISTINCT p.code FROM employees e
        JOIN employee_roles er ON er.employee_id = e.employee_id
             AND (er.expires_at IS NULL OR er.expires_at > NOW())
        JOIN role_permissions rp ON rp.role_id = er.role_id
        JOIN permissions p ON p.permission_id = rp.permission_id
        WHERE e.full_name = 'Arun Kumar' ORDER BY p.code""")
    print("\nArun Kumar's effective permissions (via roles):")
    for (code,) in cur.fetchall():
        print("  -", code)
    cur.close()
    conn.close()


if __name__ == "__main__":
    print("Creating enterprise_db ...")
    run_sql_file(DB_DIR / "enterprise_schema.sql")
    print("Creating accesslens_db ...")
    run_sql_file(DB_DIR / "accesslens_schema.sql")
    print("Seeding fictional enterprise data ...")
    seed()
    summary()
    print("\nDone.")
