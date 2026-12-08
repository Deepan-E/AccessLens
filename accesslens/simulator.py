"""Non-destructive permission change simulation (works on in-memory copies only)."""
import copy

from accesslens.enterprise_reader import Snapshot

OP_TYPES = {
    "add_permission", "remove_permission", "add_role", "remove_role",
    "change_department", "disable_account", "add_role_permission",
    "remove_role_permission",
}


def effective_permissions(snap: Snapshot, employee_id: int) -> set:
    """Permission IDs an employee holds. Disabled or unknown employees hold none."""
    emp = snap.employees.get(employee_id)
    if emp is None or emp["status"] != "active":
        return set()
    perms = set(snap.employee_permissions.get(employee_id, set()))
    for role_id in snap.employee_roles.get(employee_id, set()):
        perms |= snap.role_permissions.get(role_id, set())
    return perms


def apply_operations(snap: Snapshot, operations: list) -> tuple:
    """Return (proposed_snapshot, warnings). The original snapshot is never changed."""
    new = copy.deepcopy(snap)
    warnings = []

    for op in operations:
        kind = op["op_type"]
        if kind not in OP_TYPES:
            raise ValueError(f"Unknown operation type: {kind}")
        emp, role, perm, dept = (op.get("employee_id"), op.get("role_id"),
                                 op.get("permission_id"), op.get("department_id"))

        if kind in {"add_permission", "remove_permission", "add_role", "remove_role",
                    "change_department", "disable_account"} and emp not in new.employees:
            raise ValueError(f"Unknown employee id: {emp}")
        if kind in {"add_role", "remove_role", "add_role_permission",
                    "remove_role_permission"} and role not in new.roles:
            raise ValueError(f"Unknown role id: {role}")
        if kind in {"add_permission", "remove_permission", "add_role_permission",
                    "remove_role_permission"} and perm not in new.permissions:
            raise ValueError(f"Unknown permission id: {perm}")
        if kind == "change_department" and dept not in new.departments:
            raise ValueError(f"Unknown department id: {dept}")

        if kind == "add_permission":
            new.employee_permissions[emp].add(perm)
        elif kind == "remove_permission":
            if perm in new.employee_permissions[emp]:
                new.employee_permissions[emp].discard(perm)
            else:
                warnings.append(
                    f"{new.employees[emp]['full_name']} has no direct grant of "
                    f"{new.permissions[perm]}; if it comes from a role, removing the "
                    f"role or the role's permission is needed.")
        elif kind == "add_role":
            new.employee_roles[emp].add(role)
        elif kind == "remove_role":
            new.employee_roles[emp].discard(role)
        elif kind == "change_department":
            new.employees[emp]["department_id"] = dept
        elif kind == "disable_account":
            new.employees[emp]["status"] = "disabled"
        elif kind == "add_role_permission":
            new.role_permissions[role].add(perm)
        elif kind == "remove_role_permission":
            new.role_permissions[role].discard(perm)

    return new, warnings


def build_comparison(before: Snapshot, after: Snapshot) -> list:
    """Current vs proposed permissions for every employee the change affects."""
    rows = []
    for emp_id, emp in before.employees.items():
        b = effective_permissions(before, emp_id)
        a = effective_permissions(after, emp_id)
        dept_b = emp["department_id"]
        dept_a = after.employees[emp_id]["department_id"]
        status_b, status_a = emp["status"], after.employees[emp_id]["status"]
        if b == a and dept_b == dept_a and status_b == status_a:
            continue
        code = before.permissions
        rows.append({
            "employee_id": emp_id,
            "full_name": emp["full_name"],
            "department_before": before.departments[dept_b],
            "department_after": after.departments[dept_a],
            "status_before": status_b,
            "status_after": status_a,
            "permissions_before": sorted(code[p] for p in b),
            "permissions_after": sorted(code[p] for p in a),
            "added": sorted(code[p] for p in a - b),
            "removed": sorted(code[p] for p in b - a),
            "retained": sorted(code[p] for p in a & b),
        })
    return rows


def changed_employee_ids(before: Snapshot, after: Snapshot) -> list:
    """IDs of employees whose permissions, department or status differ after the change."""
    changed = []
    for emp_id, emp in before.employees.items():
        new = after.employees[emp_id]
        if (effective_permissions(before, emp_id) != effective_permissions(after, emp_id)
                or emp["department_id"] != new["department_id"]
                or emp["status"] != new["status"]):
            changed.append(emp_id)
    return changed
