"""Rule-based security risk analysis of a simulated permission change."""
from accesslens.enterprise_reader import Snapshot
from accesslens.simulator import effective_permissions

# An employee holding this many out-of-policy permissions is flagged as over-privileged.
EXCESSIVE_THRESHOLD = 2
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _finding(category, severity, employee_id, permission_id, explanation, recommendation):
    return {
        "category": category, "severity": severity, "employee_id": employee_id,
        "permission_id": permission_id, "explanation": explanation,
        "recommendation": recommendation,
    }


def analyze(before: Snapshot, after: Snapshot) -> list:
    """Compare current and proposed state; return security findings."""
    findings = []
    code = before.permissions

    for emp_id, emp_before in before.employees.items():
        emp_after = after.employees[emp_id]
        perms_before = effective_permissions(before, emp_id)
        perms_after = effective_permissions(after, emp_id)
        dept_before = emp_before["department_id"]
        dept_after = emp_after["department_id"]

        unchanged = (perms_before == perms_after and dept_before == dept_after
                     and emp_before["status"] == emp_after["status"])
        if unchanged:
            continue

        name = emp_after["full_name"]
        dept_name = after.departments[dept_after]
        allowed = after.dept_allowed.get(dept_after, set())
        out_of_policy = perms_after - allowed

        # 1. Unauthorized access / retained permissions (department policy)
        for perm_id in sorted(out_of_policy):
            if perm_id in perms_before:
                moved = dept_before != dept_after
                reason = (f"{name} is moving to {dept_name} but would keep "
                          f"{code[perm_id]}, which {dept_name} policy does not allow."
                          if moved else
                          f"{name} already holds {code[perm_id]}, which {dept_name} "
                          f"policy does not allow, and this change does not remove it.")
                findings.append(_finding(
                    "retained_permission", "high", emp_id, perm_id, reason,
                    f"Remove {code[perm_id]} (or the role that grants it) from {name} "
                    f"as part of this change."))
            else:
                severity = "critical" if code[perm_id] == "iam.admin" else "high"
                findings.append(_finding(
                    "unauthorized_access", severity, emp_id, perm_id,
                    f"This change would newly give {name} {code[perm_id]}, which "
                    f"{dept_name} policy does not allow.",
                    f"Do not grant {code[perm_id]}, or move the employee to a "
                    f"department where it is permitted."))

        # 2. Excessive privilege (accumulated out-of-policy permissions)
        if len(out_of_policy) >= EXCESSIVE_THRESHOLD:
            names = ", ".join(sorted(code[p] for p in out_of_policy))
            findings.append(_finding(
                "excessive_privilege", "high", emp_id, None,
                f"{name} would hold {len(out_of_policy)} permissions outside "
                f"{dept_name} policy ({names}).",
                "Review and remove all out-of-policy permissions listed."))

        # 3. Separation-of-duties violations
        for a_id, b_id, description in after.sod_rules:
            if a_id in perms_after and b_id in perms_after:
                already = a_id in perms_before and b_id in perms_before
                state = "already present before this change" if already else \
                    "newly introduced by this change"
                findings.append(_finding(
                    "sod_violation", "high", emp_id, None,
                    f"{name} would hold both {code[a_id]} and {code[b_id]} "
                    f"({state}). Rule: {description}.",
                    f"Remove either {code[a_id]} or {code[b_id]} from {name}."))

        # 4. Missing required permissions for tasks the employee owns
        for task in after.open_tasks:
            if task["owner_id"] != emp_id:
                continue
            req = task["required_permission_id"]
            if req in perms_after:
                continue
            if req not in perms_before:
                continue  # was already blocked before this change
            findings.append(_finding(
                "missing_permission", task["priority"], emp_id, req,
                f"After this change {name} would no longer hold {code[req]}, which "
                f"is required for task {task['task_code']} ({task['title']}).",
                f"Hand task {task['task_code']} over to an eligible employee "
                f"before or together with this change."))

    findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["employee_id"]))
    return findings
