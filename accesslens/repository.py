"""Reads and writes accesslens_db (change requests, operations, findings, audit log)."""
import json

from shared.config import ACCESSLENS_DB
from shared.db import get_connection

CHANGE_TYPES = {"transfer", "offboarding", "temporary_expiry",
                "role_modification", "compromise"}


def create_change_request(change_type, title, justification, target_employee_id,
                          created_by, operations, is_emergency=False,
                          target_role_id=None) -> int:
    """Store a draft change request with its ordered operations. Returns change_id."""
    if change_type not in CHANGE_TYPES:
        raise ValueError(f"Unknown change type: {change_type}")
    conn = get_connection(ACCESSLENS_DB)
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO change_requests (change_type, title, justification, "
                "target_employee_id, target_role_id, is_emergency, created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (change_type, title, justification, target_employee_id,
                 target_role_id, is_emergency, created_by))
            change_id = cur.lastrowid
            for seq, op in enumerate(operations, start=1):
                cur.execute(
                    "INSERT INTO change_operations (change_id, sequence_no, op_type, "
                    "employee_id, role_id, permission_id, department_id) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (change_id, seq, op["op_type"], op.get("employee_id"),
                     op.get("role_id"), op.get("permission_id"), op.get("department_id")))
            cur.execute(
                "INSERT INTO audit_log (change_id, actor_employee_id, action, details) "
                "VALUES (%s,%s,%s,%s)",
                (change_id, created_by, "change_request_created",
                 json.dumps({"change_type": change_type, "operations": len(operations)})))
            conn.commit()
            return change_id
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
    finally:
        conn.close()


def get_operations(change_id: int) -> list:
    conn = get_connection(ACCESSLENS_DB)
    try:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                "SELECT op_type, employee_id, role_id, permission_id, department_id "
                "FROM change_operations WHERE change_id = %s ORDER BY sequence_no",
                (change_id,))
            return cur.fetchall()
        finally:
            cur.close()
    finally:
        conn.close()


def save_analysis(change_id: int, findings: list, actor_id: int) -> None:
    """Replace stored findings, mark the request 'analyzed', and write an audit entry."""
    conn = get_connection(ACCESSLENS_DB)
    try:
        cur = conn.cursor()
        try:
            cur.execute("DELETE FROM analysis_findings WHERE change_id = %s", (change_id,))
            for f in findings:
                cur.execute(
                    "INSERT INTO analysis_findings (change_id, category, severity, "
                    "employee_id, permission_id, explanation, recommendation) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (change_id, f["category"], f["severity"], f["employee_id"],
                     f["permission_id"], f["explanation"], f["recommendation"]))
            cur.execute("UPDATE change_requests SET status = 'analyzed' "
                        "WHERE change_id = %s", (change_id,))
            cur.execute(
                "INSERT INTO audit_log (change_id, actor_employee_id, action, details) "
                "VALUES (%s,%s,%s,%s)",
                (change_id, actor_id, "analysis_completed",
                 json.dumps({"findings": len(findings)})))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
    finally:
        conn.close()


def get_findings(change_id: int) -> list:
    conn = get_connection(ACCESSLENS_DB)
    try:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                "SELECT category, severity, employee_id, permission_id, explanation, "
                "recommendation FROM analysis_findings WHERE change_id = %s "
                "ORDER BY finding_id", (change_id,))
            return cur.fetchall()
        finally:
            cur.close()
    finally:
        conn.close()
