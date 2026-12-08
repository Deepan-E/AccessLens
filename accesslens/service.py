"""Ties the pipeline together: load -> simulate -> analyze -> store."""
from accesslens import repository
from accesslens.analyzer import analyze
from accesslens.enterprise_reader import load_snapshot
from accesslens.simulator import apply_operations, build_comparison


def simulate_change(operations: list) -> dict:
    """Dry run. Reads enterprise data, changes nothing, stores nothing."""
    before = load_snapshot()
    after, warnings = apply_operations(before, operations)
    return {
        "comparison": build_comparison(before, after),
        "findings": analyze(before, after),
        "warnings": warnings,
    }


def run_analysis(change_id: int, actor_id: int) -> dict:
    """Analyze a stored change request and save the findings (status -> analyzed)."""
    operations = repository.get_operations(change_id)
    if not operations:
        raise ValueError(f"Change request {change_id} has no operations")
    result = simulate_change(operations)
    repository.save_analysis(change_id, result["findings"], actor_id)
    return result
