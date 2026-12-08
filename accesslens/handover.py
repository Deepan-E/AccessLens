"""Rule-based task handover recommendation (eligibility filters, then ranking)."""
from accesslens.enterprise_reader import Snapshot
from accesslens.simulator import effective_permissions

PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
WORKLOAD_WEIGHT = 70    # points for spare capacity
DEPARTMENT_WEIGHT = 30  # points for belonging to the process-owning department
TOP_N = 3               # candidates stored per task


def _sod_conflicts(after: Snapshot, perms: set, required: int) -> list:
    """Permissions the candidate holds that conflict with `required` (SoD rules)."""
    found = []
    for a, b, description in after.sod_rules:
        other = b if a == required else a if b == required else None
        if other is not None and other in perms:
            found.append((other, description))
    return found


def recommend_handovers(after: Snapshot, workflow: dict, impacts: list) -> list:
    """For every directly affected task, rank eligible replacement employees."""
    tasks = workflow["tasks"]
    code = after.permissions
    direct = [i for i in impacts if i["impact_type"] == "direct"]

    # Open tasks per employee. Tasks about to be handed over leave their current owner.
    load = {}
    for t in tasks.values():
        if t["status"] != "completed" and t["owner_id"] is not None:
            load[t["owner_id"]] = load.get(t["owner_id"], 0) + 1
    for i in direct:
        load[i["owner_id"]] -= 1

    ordered = sorted(direct, key=lambda i: (PRIORITY_ORDER[i["priority"]],
                                            i["deadline"], i["task_code"]))
    results = []
    for impact in ordered:
        task = tasks[impact["task_id"]]
        req = task["required_permission_id"]
        process_dept = task["process_owner_department_id"]
        candidates, rejected = [], []

        for emp_id, emp in after.employees.items():
            if emp_id == task["owner_id"]:
                continue
            reasons = []
            perms = effective_permissions(after, emp_id)
            dept = emp["department_id"]
            if emp["status"] != "active":
                reasons.append("account is disabled")
            else:
                if req not in perms:
                    reasons.append(f"does not hold {code[req]}")
                    for other, rule in _sod_conflicts(after, perms, req):
                        reasons.append(
                            f"holds {code[other]}, so receiving {code[req]} would "
                            f"violate separation of duties ({rule})")
                else:
                    for other, rule in _sod_conflicts(after, perms, req):
                        reasons.append(f"holds both {code[req]} and {code[other]} ({rule})")
                    if req not in after.dept_allowed.get(dept, set()):
                        reasons.append("department policy does not allow this permission")
                used, cap = load.get(emp_id, 0), emp["max_open_tasks"]
                if used >= cap:
                    reasons.append(f"at workload capacity ({used}/{cap} open tasks)")

            if reasons:
                if dept == process_dept:  # only explain rejections in the relevant pool
                    rejected.append({"employee_id": emp_id, "full_name": emp["full_name"],
                                     "reasons": reasons})
                continue

            used, cap = load.get(emp_id, 0), emp["max_open_tasks"]
            same_dept = dept == process_dept
            score = round(WORKLOAD_WEIGHT * (cap - used) / cap
                          + (DEPARTMENT_WEIGHT if same_dept else 0), 2)
            candidates.append({
                "employee_id": emp_id, "full_name": emp["full_name"], "score": score,
                "used": used, "cap": cap,
                "explanation": (
                    f"{emp['full_name']} ({after.departments[dept]}) holds {code[req]}, "
                    f"has an active account, department policy allows it, has no "
                    f"separation-of-duties conflict, and currently has {used} of {cap} "
                    f"open tasks. Score {score}."),
            })

        candidates.sort(key=lambda c: (-c["score"], c["used"], c["employee_id"]))
        for rank, c in enumerate(candidates, start=1):
            c["rank"] = rank
        if candidates:
            load[candidates[0]["employee_id"]] = load.get(candidates[0]["employee_id"], 0) + 1

        results.append({
            "task_id": impact["task_id"], "task_code": impact["task_code"],
            "title": impact["title"], "priority": impact["priority"],
            "former_owner_id": task["owner_id"],
            "needs_admin_intervention": not candidates,
            "candidates": candidates,
            "rejected": rejected,
            "message": (candidates[0]["explanation"] if candidates else
                        f"No eligible replacement for {impact['task_code']}. "
                        f"Administrator intervention is required."),
        })
    return results
