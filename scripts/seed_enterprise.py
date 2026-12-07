"""Seeds enterprise_db with FICTIONAL data (no real people or companies).

Demo passwords:  admin -> Admin@123   |   everyone else -> Password@123
"""
from datetime import datetime, timedelta

from shared import config
from shared.db import get_connection
from shared.security import hash_password

DEPARTMENTS = ["Finance", "HR", "Procurement", "Manufacturing", "IT"]

PERMISSIONS = {
    "email.access": "Access company email",
    "finance.report.view": "View financial reports",
    "invoice.create": "Create supplier invoices",
    "invoice.approve": "Approve supplier invoices",
    "payment.create": "Create / release supplier payments",
    "payment.approve": "Approve supplier payments",
    "hr.records.view": "View HR records",
    "hr.records.edit": "Edit HR records",
    "procurement.order.create": "Create purchase orders",
    "delivery.confirm": "Confirm material deliveries",
    "production.schedule": "Schedule production runs",
    "production.start": "Start production runs",
    "iam.admin": "Administer access and permissions",
}

ROLES = {
    "Employee Base": ("Baseline access for all staff", ["email.access"]),
    "Finance Report Viewer": ("Read financial reports", ["finance.report.view"]),
    "Invoice Clerk": ("Creates invoices", ["invoice.create"]),
    "Invoice Approver": ("Approves invoices", ["invoice.approve"]),
    "Payment Clerk": ("Creates and releases payments", ["payment.create"]),
    "Payment Approver": ("Approves payments", ["payment.approve"]),
    "HR Officer": ("Manages HR records", ["hr.records.view", "hr.records.edit"]),
    "Procurement Officer": ("Raises purchase orders", ["procurement.order.create"]),
    "Delivery Coordinator": ("Confirms deliveries", ["delivery.confirm"]),
    "Production Planner": ("Plans and starts production",
                           ["production.schedule", "production.start"]),
    "IAM Administrator": ("Administers access", ["iam.admin", "email.access"]),
}

# POLICY: permissions each department's employees are allowed to hold
DEPT_ALLOWED = {
    "Finance": ["email.access", "finance.report.view", "invoice.create",
                "invoice.approve", "payment.create", "payment.approve"],
    "HR": ["email.access", "hr.records.view", "hr.records.edit"],
    "Procurement": ["email.access", "procurement.order.create", "delivery.confirm"],
    "Manufacturing": ["email.access", "production.schedule", "production.start"],
    "IT": ["email.access", "iam.admin"],
}

# POLICY: separation of duties (one person must not hold both)
SOD_RULES = [
    ("invoice.create", "invoice.approve", "Whoever creates invoices must not approve them"),
    ("payment.create", "payment.approve", "Whoever releases payments must not approve them"),
    ("procurement.order.create", "delivery.confirm",
     "Whoever raises purchase orders must not confirm their delivery"),
]

# code, name, email, dept, roles, status, max_open_tasks
EMPLOYEES = [
    ("E001", "Anita Rao", "anita.rao@example.test", "IT",
     ["IAM Administrator", "Employee Base"], "active", 6),
    ("E101", "Arun Kumar", "arun.kumar@example.test", "Finance",
     ["Employee Base", "Finance Report Viewer", "Invoice Approver", "Payment Approver"],
     "active", 8),
    ("E102", "Meera Nair", "meera.nair@example.test", "Finance",
     ["Employee Base", "Invoice Approver"], "active", 6),
    ("E103", "Karthik Iyer", "karthik.iyer@example.test", "Finance",
     ["Employee Base", "Invoice Approver", "Payment Approver"], "active", 6),
    ("E104", "Ravi Menon", "ravi.menon@example.test", "Finance",
     ["Employee Base", "Payment Clerk", "Invoice Approver"], "active", 6),
    ("E105", "Divya Shah", "divya.shah@example.test", "Finance",
     ["Employee Base", "Finance Report Viewer"], "active", 6),
    ("E106", "Latha Reddy", "latha.reddy@example.test", "Finance",
     ["Employee Base", "Invoice Approver", "Payment Approver"], "disabled", 6),
    ("E201", "Sunita Verma", "sunita.verma@example.test", "HR",
     ["Employee Base", "HR Officer"], "active", 6),
    ("E202", "Rohan Das", "rohan.das@example.test", "HR",
     ["Employee Base", "HR Officer"], "active", 6),
    ("E301", "Priya Singh", "priya.singh@example.test", "Procurement",
     ["Employee Base", "Delivery Coordinator"], "active", 6),
    ("E302", "Imran Khan", "imran.khan@example.test", "Procurement",
     ["Employee Base", "Procurement Officer"], "active", 6),
    ("E401", "Vikram Patel", "vikram.patel@example.test", "Manufacturing",
     ["Employee Base", "Production Planner"], "active", 6),
    ("E402", "Neha Joshi", "neha.joshi@example.test", "Manufacturing",
     ["Employee Base", "Production Planner"], "active", 6),
]

PROCESSES = [
    ("Procure-to-Pay", "Finance", "Invoice approval through supplier payment and delivery"),
    ("Month-End Close", "Finance", "Monthly financial reporting"),
    ("Production Planning", "Manufacturing", "Scheduling and running production"),
]

# code, process, title, required permission, owner emp_code, status, priority, deadline_days
TASKS = [
    ("T-1041", "Procure-to-Pay", "Approve invoice INV-1041", "invoice.approve", "E101", "pending", "high", 2),
    ("T-1042", "Procure-to-Pay", "Approve invoice INV-1042", "invoice.approve", "E101", "pending", "medium", 3),
    ("T-1043", "Procure-to-Pay", "Approve invoice INV-1043", "invoice.approve", "E101", "pending", "medium", 4),
    ("T-2209", "Procure-to-Pay", "Approve supplier payment SP-2209", "payment.approve", "E101", "pending", "critical", 3),
    ("T-2210", "Procure-to-Pay", "Release supplier payment SP-2209", "payment.create", "E104", "pending", "critical", 4),
    ("T-3001", "Procure-to-Pay", "Confirm material delivery MD-778", "delivery.confirm", "E301", "pending", "high", 6),
    ("T-4001", "Production Planning", "Schedule production run PR-310", "production.schedule", "E401", "pending", "high", 8),
    ("T-4002", "Production Planning", "Start production run PR-310", "production.start", "E401", "pending", "critical", 10),
    ("T-5001", "Month-End Close", "Prepare month-end financial report", "finance.report.view", "E105", "pending", "medium", 9),
    ("T-2301", "Month-End Close", "Approve vendor refund VR-55", "payment.approve", "E105", "pending", "medium", 5),  # owner lacks permission -> already blocked
    ("T-1039", "Procure-to-Pay", "Approve invoice INV-1039", "invoice.approve", "E102", "in_progress", "medium", 2),
    ("T-1044", "Procure-to-Pay", "Approve invoice INV-1044", "invoice.approve", "E103", "pending", "low", 5),
    ("T-1045", "Procure-to-Pay", "Approve invoice INV-1045", "invoice.approve", "E103", "pending", "low", 6),
    ("T-1046", "Procure-to-Pay", "Approve invoice INV-1046", "invoice.approve", "E103", "pending", "medium", 5),
    ("T-1047", "Procure-to-Pay", "Approve invoice INV-1047", "invoice.approve", "E103", "pending", "medium", 7),
]

# prerequisite -> dependent
DEPENDENCIES = [
    ("T-1041", "T-2209"), ("T-1042", "T-2209"), ("T-1043", "T-2209"),
    ("T-2209", "T-2210"), ("T-2210", "T-3001"), ("T-3001", "T-4001"),
    ("T-4001", "T-4002"),
    ("T-1041", "T-5001"), ("T-1042", "T-5001"), ("T-1043", "T-5001"),
    ("T-2301", "T-5001"),
]


def seed() -> None:
    conn = get_connection(config.ENTERPRISE_DB)
    cur = conn.cursor()
    try:
        dept = {}
        for name in DEPARTMENTS:
            cur.execute("INSERT INTO departments (name) VALUES (%s)", (name,))
            dept[name] = cur.lastrowid

        perm = {}
        for code, desc in PERMISSIONS.items():
            cur.execute("INSERT INTO permissions (code, description) VALUES (%s,%s)", (code, desc))
            perm[code] = cur.lastrowid

        role = {}
        for name, (desc, perms) in ROLES.items():
            cur.execute("INSERT INTO roles (name, description) VALUES (%s,%s)", (name, desc))
            role[name] = cur.lastrowid
            for p in perms:
                cur.execute("INSERT INTO role_permissions VALUES (%s,%s)", (role[name], perm[p]))

        for d, perms in DEPT_ALLOWED.items():
            for p in perms:
                cur.execute("INSERT INTO department_allowed_permissions VALUES (%s,%s)",
                            (dept[d], perm[p]))

        for a, b, desc in SOD_RULES:
            lo, hi = sorted((perm[a], perm[b]))
            cur.execute("INSERT INTO sod_rules (permission_a_id, permission_b_id, description) "
                        "VALUES (%s,%s,%s)", (lo, hi, desc))

        emp = {}
        for code, name, email, d, roles, status, cap in EMPLOYEES:
            pw = "Admin@123" if code == "E001" else "Password@123"
            cur.execute(
                "INSERT INTO employees (emp_code, full_name, email, department_id, "
                "password_hash, status, max_open_tasks) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (code, name, email, dept[d], hash_password(pw), status, cap))
            emp[code] = cur.lastrowid
            for r in roles:
                cur.execute("INSERT INTO employee_roles (employee_id, role_id) VALUES (%s,%s)",
                            (emp[code], role[r]))

        proc = {}
        for name, d, desc in PROCESSES:
            cur.execute("INSERT INTO business_processes (name, owner_department_id, description) "
                        "VALUES (%s,%s,%s)", (name, dept[d], desc))
            proc[name] = cur.lastrowid

        now = datetime.now().replace(minute=0, second=0, microsecond=0)
        task = {}
        for code, pr, title, rp, owner, status, prio, days in TASKS:
            cur.execute(
                "INSERT INTO tasks (task_code, process_id, title, required_permission_id, "
                "owner_id, status, priority, deadline) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (code, proc[pr], title, perm[rp], emp[owner], status, prio,
                 now + timedelta(days=days)))
            task[code] = cur.lastrowid

        for pre, dep in DEPENDENCIES:
            cur.execute("INSERT INTO task_dependencies VALUES (%s,%s)", (task[pre], task[dep]))

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()
