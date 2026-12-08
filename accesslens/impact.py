"""Business impact and cascading dependency analysis (NetworkX + BFS)."""
import networkx as nx

from accesslens.enterprise_reader import Snapshot
from accesslens.simulator import changed_employee_ids, effective_permissions

TYPE_ORDER = {"direct": 0, "already_blocked": 1, "indirect": 2}


def build_graph(workflow: dict) -> nx.DiGraph:
    """Directed graph: edge prerequisite_task -> dependent_task."""
    graph = nx.DiGraph()
    for task_id, task in workflow["tasks"].items():
        graph.add_node(task_id, code=task["task_code"])
    graph.add_edges_from(workflow["edges"])
    return graph


def bfs_paths(graph: nx.DiGraph, source: int) -> dict:
    """Breadth-first search from `source`: {reachable_task: [source, ..., task]}."""
    parents = {child: parent for parent, child in nx.bfs_edges(graph, source)}
    paths = {}
    for node in parents:
        path = [node]
        while path[-1] != source:
            path.append(parents[path[-1]])
        paths[node] = list(reversed(path))
    return paths


def _due(task: dict) -> str:
    return task["deadline"].strftime("%Y-%m-%d %H:%M") if task["deadline"] else "no deadline"


def analyze_impact(before: Snapshot, after: Snapshot, workflow: dict) -> dict:
    tasks = workflow["tasks"]
    code = lambda task_id: tasks[task_id]["task_code"]  # noqa: E731
    perm = before.permissions

    open_ids = {tid for tid, t in tasks.items() if t["status"] != "completed"}
    open_graph = build_graph(workflow).subgraph(open_ids)  # finished tasks pass nothing on
    changed = set(changed_employee_ids(before, after))

    direct, already = [], []
    for tid in sorted(open_ids):
        task = tasks[tid]
        owner = task["owner_id"]
        if owner is None or owner not in changed:
            continue
        req = task["required_permission_id"]
        had = req in effective_permissions(before, owner)
        has = req in effective_permissions(after, owner)
        if had and not has:
            direct.append(tid)
        elif not had and not has:
            already.append(tid)

    # Tasks that were ALREADY blocked before the change (for every owner), and what
    # sits downstream of them, so we never blame this change for old problems.
    at_risk_before = {}
    for tid in sorted(open_ids):
        owner = tasks[tid]["owner_id"]
        if owner is not None and tasks[tid]["required_permission_id"] not in \
                effective_permissions(before, owner):
            for node in bfs_paths(open_graph, tid):
                at_risk_before.setdefault(node, tid)

    impacts = []
    for tid in direct:
        t = tasks[tid]
        impacts.append({
            "task_id": tid, "task_code": t["task_code"], "title": t["title"],
            "impact_type": "direct", "depth": 0, "dependency_path": [t["task_code"]],
            "owner_id": t["owner_id"], "priority": t["priority"], "deadline": _due(t),
            "explanation": (
                f"{before.employees[t['owner_id']]['full_name']} would no longer hold "
                f"{perm[t['required_permission_id']]}, so this task would be blocked "
                f"({t['priority']} priority, due {_due(t)})."),
        })
    for tid in already:
        t = tasks[tid]
        impacts.append({
            "task_id": tid, "task_code": t["task_code"], "title": t["title"],
            "impact_type": "already_blocked", "depth": 0,
            "dependency_path": [t["task_code"]], "owner_id": t["owner_id"],
            "priority": t["priority"], "deadline": _due(t),
            "explanation": (
                f"Already blocked before this change: "
                f"{before.employees[t['owner_id']]['full_name']} does not hold "
                f"{perm[t['required_permission_id']]}."),
        })

    best = {}
    for source in direct:
        for node, path in bfs_paths(open_graph, source).items():
            if node in direct or node in already:
                continue
            if node not in best or len(path) < len(best[node]):
                best[node] = path
    for node, path in best.items():
        t = tasks[node]
        names = [code(p) for p in path]
        note = ""
        if node in at_risk_before:
            note = (f" Note: this task was already at risk before the change, because it "
                    f"is downstream of already-blocked task {code(at_risk_before[node])}.")
        impacts.append({
            "task_id": node, "task_code": t["task_code"], "title": t["title"],
            "impact_type": "indirect", "depth": len(path) - 1, "dependency_path": names,
            "owner_id": t["owner_id"], "priority": t["priority"], "deadline": _due(t),
            "explanation": (
                f"Cannot proceed until {names[0]} is completed (path: "
                f"{' -> '.join(names)}); {t['priority']} priority, due {_due(t)}.{note}"),
        })

    impacts.sort(key=lambda i: (TYPE_ORDER[i["impact_type"]], i["depth"], i["task_code"]))

    ids = {i["task_id"] for i in impacts}
    graph = {
        "nodes": [{"id": i["task_id"], "code": i["task_code"], "title": i["title"],
                   "type": i["impact_type"], "priority": i["priority"]} for i in impacts],
        "edges": [{"source": a, "target": b} for a, b in workflow["edges"]
                  if a in ids and b in ids],
    }
    return {"impacts": impacts, "graph": graph}
