"""Demo: Arun Kumar moves Finance -> HR, but the admin forgets Finance Report Viewer.

Stores one draft change request in accesslens_db and prints the analysis.
Never modifies enterprise_db. Run from the project root:
    python -m scripts.demo_arun_transfer
"""
from accesslens import repository
from accesslens.enterprise_reader import load_snapshot
from accesslens.service import run_analysis

ADMIN_ID = 1   # Anita Rao
ARUN_ID = 2


def main() -> None:
    snap = load_snapshot()
    role = {name: rid for rid, name in snap.roles.items()}
    dept = {name: did for did, name in snap.departments.items()}
    perm_code = snap.permissions

    operations = [
        {"op_type": "remove_role", "employee_id": ARUN_ID, "role_id": role["Invoice Approver"]},
        {"op_type": "remove_role", "employee_id": ARUN_ID, "role_id": role["Payment Approver"]},
        {"op_type": "change_department", "employee_id": ARUN_ID, "department_id": dept["HR"]},
        {"op_type": "add_role", "employee_id": ARUN_ID, "role_id": role["HR Officer"]},
        # NOTE: "Finance Report Viewer" is deliberately NOT removed (the admin's mistake).
    ]
    change_id = repository.create_change_request(
        "transfer", "Transfer Arun Kumar from Finance to HR",
        "Department transfer", ARUN_ID, ADMIN_ID, operations)
    result = run_analysis(change_id, ADMIN_ID)

    print(f"Change request #{change_id} analyzed\n")
    for row in result["comparison"]:
        print(f"{row['full_name']}: {row['department_before']} -> {row['department_after']}")
        print("  before  :", ", ".join(row["permissions_before"]))
        print("  after   :", ", ".join(row["permissions_after"]))
        print("  removed :", ", ".join(row["removed"]) or "-")
        print("  added   :", ", ".join(row["added"]) or "-")
        print("  retained:", ", ".join(row["retained"]) or "-")
    print(f"\nFindings ({len(result['findings'])}):")
    for f in result["findings"]:
        print(f"  [{f['severity'].upper():8}] {f['category']}: {f['explanation']}")
        print(f"             -> {f['recommendation']}")


if __name__ == "__main__":
    main()
