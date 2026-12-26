"""Native comparison-work policy against independent integer expectations."""
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = next(path for path in ROOT.parents if (path / "mncs-language").is_dir())
sys.path.insert(0, str(ROOT / "tools"))
import mncs_test_verify as verify


def execution():
    environment = dict(os.environ)
    stdlib = Path(environment.get("MNCS_STDLIB_ROOT", WORKSPACE / "mncs-stdlib"))
    environment["MNCS_LIBRARY_PATH"] = os.pathsep.join((str(stdlib / "library"), str(ROOT / "native")))
    return {"mncs": environment.get("MNCS_BINARY", str(WORKSPACE / "mncs-language/target/release/mncs")),
            "cwd": ROOT, "environment": environment}


def record(values=(), present=True, valid=True):
    return {"present": present, "valid": valid, "identities": list(values)}


def test_verification_consumer_uses_native_costs_and_preserves_exact_admission():
    worlds = [
        {"obligation": {"executor": {"declaration_identities": ["*"]}},
         "inventory_identities": ["one", "two"], "inventory_truncated": False,
         "receipt": {"selected_test_identities": selected}}
        for selected in (["two", "one"], ["one"])
    ]
    stats = {"subprocesses": 0, "selection_runs": 0}
    result = verify.evaluate_selection_admissions(worlds, include_heads=[True, True],
                include_candidates=[False, False], stats=stats, **execution())
    assert [value["head_matches"] for value in result] == [True, False]
    assert all(value["provable"] for value in result)
    assert stats["selection_work_runs"] == 1
    assert stats["selection_runs"] == 1


def test_oversized_native_work_never_admits_a_receipt():
    inventory = ["x" * 1024] * 64
    world = {"obligation": {"executor": {"declaration_identities": ["x"] * 64}},
             "inventory_identities": inventory, "inventory_truncated": False,
             "receipt": {"selected_test_identities": inventory}}
    stats = {"subprocesses": 0, "selection_runs": 0}
    result = verify.evaluate_selection_admissions([world], include_heads=[True],
                include_candidates=[False], stats=stats, **execution())
    assert result[0]["provable"] is False
    assert result[0]["head_matches"] is False
    assert stats == {"subprocesses": 1, "selection_runs": 0, "selection_work_runs": 1}


def test_maximum_preflight_batch_executes_with_the_existing_fuel_limit():
    inventory = ["x" * 1024] * 64
    scan = {"patterns": [{"is_text": True, "identity": "*"}],
            "inventory": inventory, "head": record(inventory)}
    candidates = [record(inventory) for _ in range(64)]
    scan.update(pattern_count=1, inventory_sorted=inventory, inventory_count=64,
                patterns_bounded=True, inventory_complete=True, candidate_count=0, candidates=[])
    pages = verify._selection_pages([(i, scan, candidates) for i in range(8)], [True] * 8,
                                    stats=None, **execution())
    assert len(pages) == 8 * 65
    for i in range(8):
        group = pages[i * 65:(i + 1) * 65]
        assert group[0]["head_included"] and not group[0]["candidate_indexes"]
        assert [row["candidate_indexes"] for row in group[1:]] == [[j] for j in range(64)]
        assert all(row["world_index"] == i and row["estimated_identity_work"] == 63 * 1024 + 65536
                   for row in group)
