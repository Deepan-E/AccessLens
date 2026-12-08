"""Tests for permission simulation and security analysis (read-only on enterprise_db)."""
from accesslens.analyzer import analyze
from accesslens.enterprise_reader import load_snapshot
from accesslens.service import simulate_change
from accesslens.simulator import apply_operations, effective_permissions


def ids():
    snap = load_snapshot()
    return (
        snap,
        {n: i for i, n in snap.roles.items()},
        {n: i for i, n in snap.departments.items()},
        {n: i for i, n in snap.permissions.items()},
    )


def arun_transfer_ops(role, dept, forget_report_viewer=True):
    ops = [
        {"op_type": "remove_role", "employee_id": 2, "role_id": role["Invoice Approver"]},
        {"op_type": "remove_role", "employee_id": 2, "role_id": role["Payment Approver"]},
        {"op_type": "change_department", "employee_id": 2, "department_id": dept["HR"]},
        {"op_type": "add_role", "employee_id": 2, "role_id": role["HR Officer"]},
    ]
    if not forget_report_viewer:
        ops.append({"op_type": "remove_role", "employee_id": 2,
                    "role_id": role["Finance Report Viewer"]})
    return ops


def categories(findings, emp=None):
    return [f["category"] for f in findings if emp is None or f["employee_id"] == emp]


def test_simulation_does_not_modify_snapshot():
    snap, role, dept, _ = ids()
    before = effective_permissions(snap, 2)
    apply_operations(snap, arun_transfer_ops(role, dept))
    assert effective_permissions(snap, 2) == before


def test_comparison_shows_removed_added_retained():
    _, role, dept, _ = ids()
    result = simulate_change(arun_transfer_ops(role, dept))
    row = next(r for r in result["comparison"] if r["employee_id"] == 2)
    assert row["removed"] == ["invoice.approve", "payment.approve"]
    assert row["added"] == ["hr.records.edit", "hr.records.view"]
    assert row["retained"] == ["email.access", "finance.report.view"]


def test_arun_scenario_detects_retained_finance_report_permission():
    _, role, dept, _ = ids()
    findings = simulate_change(arun_transfer_ops(role, dept))["findings"]
    retained = [f for f in findings if f["category"] == "retained_permission"]
    assert len(retained) == 1
    assert "finance.report.view" in retained[0]["explanation"]


def test_arun_scenario_flags_four_missing_permission_tasks():
    _, role, dept, _ = ids()
    findings = simulate_change(arun_transfer_ops(role, dept))["findings"]
    missing = [f for f in findings if f["category"] == "missing_permission"]
    assert len(missing) == 4
    text = " ".join(f["explanation"] for f in missing)
    for code in ("T-1041", "T-1042", "T-1043", "T-2209"):
        assert code in text


def test_corrected_transfer_has_no_security_findings_except_missing_tasks():
    _, role, dept, _ = ids()
    findings = simulate_change(arun_transfer_ops(role, dept, forget_report_viewer=False))["findings"]
    assert set(categories(findings)) == {"missing_permission"}


def test_new_unauthorized_grant_detected():
    snap, _, _, perm = ids()
    ops = [{"op_type": "add_permission", "employee_id": 8, "permission_id": perm["payment.approve"]}]
    findings = simulate_change(ops)["findings"]
    assert "unauthorized_access" in categories(findings, 8)


def test_iam_admin_grant_outside_it_is_critical():
    snap, _, _, perm = ids()
    ops = [{"op_type": "add_permission", "employee_id": 8, "permission_id": perm["iam.admin"]}]
    findings = simulate_change(ops)["findings"]
    assert any(f["severity"] == "critical" for f in findings)


def test_separation_of_duties_violation_detected():
    snap, role, _, _ = ids()
    # Ravi (id 5) holds Payment Clerk (payment.create); adding Payment Approver conflicts.
    ops = [{"op_type": "add_role", "employee_id": 5, "role_id": role["Payment Approver"]}]
    findings = simulate_change(ops)["findings"]
    assert "sod_violation" in categories(findings, 5)


def test_excessive_privilege_when_multiple_out_of_policy():
    snap, _, _, perm = ids()
    ops = [
        {"op_type": "add_permission", "employee_id": 8, "permission_id": perm["payment.approve"]},
        {"op_type": "add_permission", "employee_id": 8, "permission_id": perm["invoice.approve"]},
    ]
    findings = simulate_change(ops)["findings"]
    assert "excessive_privilege" in categories(findings, 8)


def test_disable_account_removes_all_permissions():
    snap, _, _, _ = ids()
    after, _ = apply_operations(snap, [{"op_type": "disable_account", "employee_id": 2}])
    assert effective_permissions(after, 2) == set()


def test_already_blocked_task_not_reported_as_new_missing_permission():
    snap, role, dept, _ = ids()
    # Divya (id 6) owns T-2301 but never had payment.approve; she is not otherwise changed.
    ops = [{"op_type": "disable_account", "employee_id": 6}]
    findings = simulate_change(ops)["findings"]
    text = " ".join(f["explanation"] for f in findings)
    assert "T-2301" not in text
    assert "T-5001" in text


def test_remove_permission_without_direct_grant_gives_warning():
    snap, _, _, perm = ids()
    ops = [{"op_type": "remove_permission", "employee_id": 2, "permission_id": perm["invoice.approve"]}]
    assert simulate_change(ops)["warnings"]


def test_unknown_employee_rejected():
    snap, _, _, _ = ids()
    try:
        apply_operations(snap, [{"op_type": "disable_account", "employee_id": 999}])
    except ValueError:
        return
    raise AssertionError("expected ValueError")
