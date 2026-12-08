"""Tests for business impact, dependency analysis and handover recommendation."""
import json

from accesslens import repository
from accesslens.enterprise_reader import load_snapshot
from accesslens.service import run_analysis, simulate_change
from shared.config import ACCESSLENS_DB
from shared.db import get_connection


def lookup():
    snap = load_snapshot()
    return ({n: i for i, n in snap.roles.items()},
            {n: i for i, n in snap.departments.items()})


def arun_ops(role, dept):
    return [
        {"op_type": "remove_role", "employee_id": 2, "role_id": role["Invoice Approver"]},
        {"op_type": "remove_role", "employee_id": 2, "role_id": role["Payment Approver"]},
        {"op_type": "change_department", "employee_id": 2, "department_id": dept["HR"]},
        {"op_type": "add_role", "employee_id": 2, "role_id": role["HR Officer"]},
    ]


def by_code(items):
    return {i["task_code"]: i for i in items}


# ---------- impact analysis ----------
def test_arun_transfer_directly_affects_four_tasks():
    role, dept = lookup()
    impacts = simulate_change(arun_ops(role, dept))["impacts"]
    direct = {i["task_code"] for i in impacts if i["impact_type"] == "direct"}
    assert direct == {"T-1041", "T-1042", "T-1043", "T-2209"}


def test_cascade_reaches_downstream_tasks_with_correct_depth():
    role, dept = lookup()
    impacts = by_code(simulate_change(arun_ops(role, dept))["impacts"])
    expected_depth = {"T-2210": 1, "T-3001": 2, "T-4001": 3, "T-4002": 4, "T-5001": 1}
    for code, depth in expected_depth.items():
        assert impacts[code]["impact_type"] == "indirect"
        assert impacts[code]["depth"] == depth
    assert len(impacts) == 9


def test_dependency_path_explains_the_chain_to_manufacturing():
    role, dept = lookup()
    impacts = by_code(simulate_change(arun_ops(role, dept))["impacts"])
    assert impacts["T-4002"]["dependency_path"] == [
        "T-2209", "T-2210", "T-3001", "T-4001", "T-4002"]


def test_pre_existing_blocked_task_is_not_blamed_on_the_change():
    role, dept = lookup()
    impacts = by_code(simulate_change(arun_ops(role, dept))["impacts"])
    assert "T-2301" not in impacts            # owned by Divya, already blocked
    assert "T-2301" in impacts["T-5001"]["explanation"]   # but noted as extra risk


def test_already_blocked_task_of_affected_employee_is_separated_from_new_impact():
    # Disabling Divya (id 6): T-5001 is newly blocked, T-2301 was blocked before.
    impacts = simulate_change([{"op_type": "disable_account", "employee_id": 6}])["impacts"]
    assert {i["task_code"] for i in impacts if i["impact_type"] == "already_blocked"} == {"T-2301"}
    assert {i["task_code"] for i in impacts if i["impact_type"] == "direct"} == {"T-5001"}


def test_graph_export_contains_only_impacted_tasks():
    role, dept = lookup()
    graph = simulate_change(arun_ops(role, dept))["graph"]
    ids = {n["id"] for n in graph["nodes"]}
    assert len(ids) == 9
    assert all(e["source"] in ids and e["target"] in ids for e in graph["edges"])
    assert graph["edges"]


# ---------- handover recommendation ----------
def test_karthik_is_recommended_for_payment_approval():
    role, dept = lookup()
    handovers = by_code(simulate_change(arun_ops(role, dept))["handovers"])
    task = handovers["T-2209"]
    assert not task["needs_admin_intervention"]
    assert [c["full_name"] for c in task["candidates"]] == ["Karthik Iyer"]


def test_ravi_latha_and_divya_rejected_with_reasons():
    role, dept = lookup()
    task = by_code(simulate_change(arun_ops(role, dept))["handovers"])["T-2209"]
    reasons = {r["full_name"]: " ".join(r["reasons"]) for r in task["rejected"]}
    assert "payment.approve" in reasons["Ravi Menon"]
    assert "separation of duties" in reasons["Ravi Menon"]
    assert "disabled" in reasons["Latha Reddy"]
    assert "payment.approve" in reasons["Divya Shah"]


def test_every_invoice_task_gets_an_eligible_finance_candidate():
    role, dept = lookup()
    handovers = by_code(simulate_change(arun_ops(role, dept))["handovers"])
    snap = load_snapshot()
    for code in ("T-1041", "T-1042", "T-1043"):
        task = handovers[code]
        assert not task["needs_admin_intervention"]
        for c in task["candidates"]:
            assert c["employee_id"] not in (2, 6, 7)   # not Arun, Divya or disabled Latha
            assert snap.departments[snap.employees[c["employee_id"]]["department_id"]] == "Finance"


def test_workload_is_spread_and_capacity_respected():
    from accesslens.workflow_reader import load_workflow

    role, dept = lookup()
    handovers = simulate_change(arun_ops(role, dept))["handovers"]
    snap = load_snapshot()
    tasks = load_workflow()["tasks"]

    # Open tasks each employee holds today, minus Arun's four that move away.
    load = {}
    for t in tasks.values():
        if t["status"] != "completed" and t["owner_id"] is not None:
            load[t["owner_id"]] = load.get(t["owner_id"], 0) + 1
    load[2] -= 4
    for h in handovers:
        top = h["candidates"][0]["employee_id"]
        load[top] = load.get(top, 0) + 1

    receivers = {h["candidates"][0]["employee_id"] for h in handovers}
    assert len(receivers) > 1                      # not everything piled on one person
    for emp_id in receivers:
        assert load[emp_id] <= snap.employees[emp_id]["max_open_tasks"]


def test_no_eligible_replacement_flags_administrator_intervention():
    # Disable Arun AND Karthik: nobody active holds payment.approve.
    ops = [{"op_type": "disable_account", "employee_id": 2},
           {"op_type": "disable_account", "employee_id": 4}]
    handovers = by_code(simulate_change(ops)["handovers"])
    assert handovers["T-2209"]["needs_admin_intervention"] is True
    assert handovers["T-2209"]["candidates"] == []


# ---------- persistence (writes only to accesslens_db, then cleans up) ----------
def test_analysis_is_stored_in_accesslens_db():
    role, dept = lookup()
    change_id = repository.create_change_request(
        "transfer", "pytest: Arun transfer", "automated test", 2, 1, arun_ops(role, dept))
    try:
        run_analysis(change_id, 1)
        assert len(repository.get_findings(change_id)) == 5
        impacts = repository.get_impacts(change_id)
        assert len(impacts) == 9
        t4002 = [i for i in impacts if json.loads(i["dependency_path"])[-1] == "T-4002"]
        assert t4002 and t4002[0]["depth"] == 4
        handovers = repository.get_handovers(change_id)
        assert any(h["rank_no"] == 1 and h["candidate_employee_id"] == 4 for h in handovers)
    finally:
        conn = get_connection(ACCESSLENS_DB)
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM audit_log WHERE change_id = %s", (change_id,))
            cur.execute("DELETE FROM change_requests WHERE change_id = %s", (change_id,))
            conn.commit()
        finally:
            conn.close()
