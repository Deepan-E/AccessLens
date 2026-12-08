"""Ties the pipeline together: load -> simulate -> analyze -> impact -> handover -> store."""
from accesslens import repository
from accesslens.analyzer import analyze
from accesslens.enterprise_reader import load_snapshot
from accesslens.handover import recommend_handovers
from accesslens.impact import analyze_impact
from accesslens.simulator import apply_operations, build_comparison
from accesslens.workflow_reader import load_workflow


def simulate_change(operations: list) -> dict:
    """Dry run. Reads enterprise data, changes nothing, stores nothing."""
    before = load_snapshot()
    after, warnings = apply_operations(before, operations)
    workflow = load_workflow()
    impact = analyze_impact(before, after, workflow)
    return {
        "comparison": build_comparison(before, after),
        "findings": analyze(before, after),
        "warnings": warnings,
        "impacts": impact["impacts"],
        "graph": impact["graph"],
        "handovers": recommend_handovers(after, workflow, impact["impacts"]),
    }


def run_analysis(change_id: int, actor_id: int) -> dict:
    """Analyze a stored change request and save all results (status -> analyzed)."""
    operations = repository.get_operations(change_id)
    if not operations:
        raise ValueError(f"Change request {change_id} has no operations")
    result = simulate_change(operations)
    repository.save_analysis(change_id, result["findings"], actor_id,
                             result["impacts"], result["handovers"])
    return result
