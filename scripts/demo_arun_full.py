"""Full analysis demo for the Arun Kumar transfer (impact, dependencies, handovers).

Stores one draft change request in accesslens_db. Never modifies enterprise_db.
Run from the project root:   python -m scripts.demo_arun_full
"""
from accesslens import repository
from accesslens.enterprise_reader import load_snapshot
from accesslens.service import run_analysis

ADMIN_ID, ARUN_ID = 1, 2


def main() -> None:
    snap = load_snapshot()
    role = {n: i for i, n in snap.roles.items()}
    dept = {n: i for i, n in snap.departments.items()}
    operations = [
        {"op_type": "remove_role", "employee_id": ARUN_ID, "role_id": role["Invoice Approver"]},
        {"op_type": "remove_role", "employee_id": ARUN_ID, "role_id": role["Payment Approver"]},
        {"op_type": "change_department", "employee_id": ARUN_ID, "department_id": dept["HR"]},
        {"op_type": "add_role", "employee_id": ARUN_ID, "role_id": role["HR Officer"]},
    ]
    change_id = repository.create_change_request(
        "transfer", "Transfer Arun Kumar from Finance to HR",
        "Department transfer", ARUN_ID, ADMIN_ID, operations)
    result = run_analysis(change_id, ADMIN_ID)

    print(f"Change request #{change_id} analyzed")
    print(f"\nSecurity findings: {len(result['findings'])}")
    for f in result["findings"]:
        print(f"  [{f['severity'].upper():8}] {f['category']}")

    print(f"\nImpacted tasks: {len(result['impacts'])}")
    for i in result["impacts"]:
        print(f"  {i['impact_type']:15} depth {i['depth']}  {i['task_code']}  "
              f"{' -> '.join(i['dependency_path'])}")

    print("\nHandover recommendations:")
    for h in result["handovers"]:
        if h["needs_admin_intervention"]:
            print(f"  {h['task_code']}: ADMIN INTERVENTION REQUIRED")
        else:
            top = h["candidates"][0]
            print(f"  {h['task_code']}: {top['full_name']} (score {top['score']})")
        for r in h["rejected"]:
            print(f"      not eligible: {r['full_name']} - {'; '.join(r['reasons'])}")


if __name__ == "__main__":
    main()
