"""Versioned schema-artifact consumer for family verification/obligation contracts.

Phase V-D: eliminates sibling Python `importlib.util.spec_from_file_location`
loading of `MNCS-Commons/src/mncs_commons/*.py`. Instead consumes versioned JSON
Schema artifacts (from `MNCS_COMMONS_ROOT/schemas` when present, or the
digest-pinned local bundle under `schemas/family/`) and enforces the exact
schema vocabularies, canonical SHA-256 identities, and cross-field invariants
locally without executing sibling repository Python code.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping, Sequence

REPO_ROOT = Path(__file__).resolve().parents[1]
BUNDLED_SCHEMAS_DIR = REPO_ROOT / "schemas" / "family"

PLAN_SCHEMA = "mncs.verification-plan/1"
IMPACT_CLASSIFICATION_SCHEMA = "mncs.semantic-impact-classification/1"
OBLIGATION_PLAN_SCHEMA = "mncs.verification-obligation-plan/1"
OBLIGATION_INVENTORY_SCHEMA = "mncs-family.verification-obligation-inventory/v1"
NON_IDENTITY_PLAN_FIELDS = frozenset({"presentation_extension", "diagnostic_annotations"})
_SHA256 = re.compile(r"^[a-f0-9]{64}$")
_IDENTITY_LENGTH = 4096

# Obligation-inventory vocabularies (pinned to mncs-family.verification-obligation-inventory/v1)
LIFECYCLES = ("permanent", "transitional", "scheduled", "reference_only", "retired")
EVIDENCE_ROLES = (
    "canonical_regression",
    "conformance",
    "differential_oracle",
    "migration_parity",
    "pressure_reproducer",
    "historical_reference",
)
EXECUTOR_KINDS = (
    "native_first_class_test",
    "compile_experiment",
    "diagnostic_test",
    "backend_check",
    "differential_oracle",
    "migration_parity",
    "external_integration",
)
OBLIGATION_SCOPES = ("local", "consumer", "family", "repository_canonical")
REPOSITORY_PLAN_SCOPES = ("source_module", "repository_canonical")


class FamilyContractError(ValueError):
    """Deterministic contract validation failure with stable diagnostic code."""

    def __init__(self, code: str, path: str, message: str) -> None:
        self.code = code
        self.path = path
        self.message = message
        super().__init__(f"{code} at {path}: {message}")


def _schema_search_dirs() -> list[Path]:
    dirs: list[Path] = []
    configured = os.environ.get("MNCS_COMMONS_ROOT")
    if configured:
        cand = Path(configured).expanduser().resolve() / "schemas"
        if cand.is_dir():
            dirs.append(cand)
    if BUNDLED_SCHEMAS_DIR.is_dir():
        dirs.append(BUNDLED_SCHEMAS_DIR)
    return dirs


@lru_cache(maxsize=8)
def load_schema_artifact(filename: str) -> dict[str, Any]:
    """Load and digest-verify a versioned JSON Schema contract artifact."""
    pinned_manifest: dict[str, Any] = {}
    manifest_path = BUNDLED_SCHEMAS_DIR / "manifest.json"
    if manifest_path.is_file():
        pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pinned_entry = (pinned_manifest.get("schemas") or {}).get(filename)

    for directory in _schema_search_dirs():
        candidate = directory / filename
        if not candidate.is_file():
            continue
        raw = candidate.read_bytes()
        if directory == BUNDLED_SCHEMAS_DIR and isinstance(pinned_entry, dict):
            expected_sha = pinned_entry.get("sha256")
            if isinstance(expected_sha, str) and hashlib.sha256(raw).hexdigest() != expected_sha:
                raise RuntimeError(
                    f"bundled family schema artifact {filename} failed SHA-256 verification"
                )
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict):
            raise RuntimeError(f"invalid JSON schema artifact: {candidate}")
        return doc
    raise RuntimeError(
        f"versioned family schema artifact {filename!r} is unavailable; "
        "ensure schemas/family/ or MNCS_COMMONS_ROOT/schemas is present"
    )


def _schema_enum(schema: Mapping[str, Any], path: Sequence[str], fallback: Sequence[str]) -> tuple[str, ...]:
    cur: Any = schema
    for step in path:
        if isinstance(cur, Mapping) and step in cur:
            cur = cur[step]
        else:
            return tuple(fallback)
    if isinstance(cur, list) and all(isinstance(x, str) for x in cur):
        return tuple(cur)
    return tuple(fallback)


@lru_cache(maxsize=1)
def _plan_vocab() -> dict[str, tuple[str, ...]]:
    schema = load_schema_artifact("mncs-verification-plan-1.schema.json")
    props = schema.get("properties", {})
    impact_props = (props.get("impact") or {}).get("properties", {})
    sel_props = (props.get("selection") or {}).get("properties", {})
    proof_props = (props.get("proof") or {}).get("properties", {})
    boundary_props = (proof_props.get("boundary") or {}).get("properties", {})
    return {
        "levels": _schema_enum(
            sel_props,
            ("level", "enum"),
            ("changed_item", "direct_dependents", "affected_subsystem", "repository_canonical", "family"),
        ),
        "escalation_reasons": _schema_enum(
            sel_props,
            ("escalation_reasons", "items", "enum"),
            (
                "abi_boundary_changed", "canonical_fixture_changed",
                "cross_repository_contract_changed", "cross_repository_graph_incomplete",
                "direct_dependents_affected", "dependent_targeted_test_failed",
                "effect_semantics_changed", "family_registry_coverage_incomplete",
                "high_connectivity_definition_changed", "impact_evidence_truncated",
                "language_profile_changed", "migration_broad_semantic_surface",
                "parser_semantics_changed", "public_contract_changed",
                "serialization_format_changed", "shared_type_changed",
                "test_selection_unresolved", "unknown_changed_identity",
            ),
        ),
        "risk_flags": _schema_enum(
            impact_props,
            ("risk_flags", "items", "enum"),
            ("abi_boundary", "effect_semantics", "high_connectivity", "public_contract", "shared_type", "truncated", "unknown_root"),
        ),
        "guarantee_domains": _schema_enum(
            impact_props,
            ("guarantee_domains", "items", "enum"),
            ("semantic", "parser_front_end", "type_system", "compiler", "runtime", "backend_portability", "integration", "family_contract"),
        ),
        "change_kinds": _schema_enum(
            impact_props,
            ("change_kinds", "items", "enum"),
            (
                "private_implementation", "public_contract", "shared_type",
                "parser_semantics", "type_system", "effect_capability", "abi",
                "runtime_semantics", "backend_lowering", "language_profile",
                "canonical_fixture", "cross_repository_contract", "unknown",
            ),
        ),
        "required_evidence": _schema_enum(
            proof_props,
            ("required_evidence", "items", "enum"),
            ("selected_test_cases_pass", "repository_canonical_suite_pass", "selected_consumer_proofs_pass", "family_verification_pass"),
        ),
        "proof_boundaries": _schema_enum(
            boundary_props,
            ("claimed_scope", "enum"),
            ("changed_item", "direct_dependents", "affected_subsystem", "repository", "selected_repositories", "family"),
        ),
        "routing_scopes": _schema_enum(
            sel_props,
            ("routing_scope", "enum"),
            ("local", "selected_repositories", "family"),
        ),
    }


@lru_cache(maxsize=1)
def _obligation_vocab() -> dict[str, tuple[str, ...]]:
    schema = load_schema_artifact("mncs-verification-obligation-plan-1.schema.json")
    defs = schema.get("$defs", {})
    props = schema.get("properties", {})
    ob_props = (props.get("obligations") or {}).get("items", {}).get("properties", {})
    return {
        "statuses": _schema_enum(
            ob_props,
            ("status", "enum"),
            ("required", "current", "new_execution_required", "stale", "contradictory", "selection_unresolved", "escalation_required", "not_selected"),
        ),
        "guarantee_domains": _schema_enum(
            defs,
            ("guaranteeDomain", "enum"),
            _plan_vocab()["guarantee_domains"],
        ),
        "lifecycles": _schema_enum(defs, ("lifecycle", "enum"), LIFECYCLES),
        "evidence_roles": _schema_enum(defs, ("evidenceRole", "enum"), EVIDENCE_ROLES),
    }


def canonical_plan_bytes(value: Mapping[str, Any]) -> bytes:
    projection = {
        key: item
        for key, item in deepcopy(dict(value)).items()
        if not str(key).startswith("_") and key not in NON_IDENTITY_PLAN_FIELDS
    }
    projection.pop("plan_id", None)
    return json.dumps(
        projection,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def plan_identity(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_plan_bytes(value)).hexdigest()


def obligation_plan_identity(value: Mapping[str, Any]) -> str:
    projection = deepcopy(dict(value))
    projection.pop("obligation_plan_id", None)
    return hashlib.sha256(
        json.dumps(projection, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def _object(value: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise FamilyContractError("TYPE_OBJECT", path, "must be an object")
    return value


def _string(value: Any, path: str, *, sha256: bool = False, check_bound: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FamilyContractError("TYPE_STRING", path, "must be a non-empty string")
    if check_bound and len(value) > _IDENTITY_LENGTH:
        raise FamilyContractError("BOUND_EXCEEDED", path, "string exceeds the contract bound")
    if sha256 and not _SHA256.fullmatch(value):
        raise FamilyContractError("IDENTITY_INVALID", path, "must be a lower-case SHA-256 hex identity")
    return value


def _strings(value: Any, path: str, *, allowed: Sequence[str] | None = None) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise FamilyContractError("TYPE_STRING_ARRAY", path, "must be an array of non-empty strings")
    result = list(value)
    if len(result) != len(set(result)):
        raise FamilyContractError("DUPLICATE_IDENTITY", path, "must not contain duplicates")
    if allowed is not None:
        unknown = sorted(set(result) - set(allowed))
        if unknown:
            raise FamilyContractError("VOCABULARY_UNKNOWN", path, ", ".join(unknown))
    return result


def _non_negative_int(value: Any, path: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise FamilyContractError("INTEGER_INVALID", path, "must be a non-negative integer")
    return value


def _positive_int(value: Any, path: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise FamilyContractError("INTEGER_INVALID", path, "must be a positive integer")
    return value


def _validate_cross_repository(value: Any) -> dict[str, Any]:
    cross = _object(value, "impact.cross_repository")
    _string(cross.get("graph_identity"), "impact.cross_repository.graph_identity", sha256=True)
    edges = cross.get("edges")
    if not isinstance(edges, list):
        raise FamilyContractError("TYPE_ARRAY", "impact.cross_repository.edges", "must be an array")
    for index, edge_value in enumerate(edges):
        edge = _object(edge_value, f"impact.cross_repository.edges[{index}]")
        for field in ("producer_repository", "consumer_repository", "contract_identity", "contract_revision", "provenance", "fingerprint"):
            _string(edge.get(field), f"impact.cross_repository.edges[{index}].{field}", sha256=field == "fingerprint")
        _string(edge.get("consuming_identity"), f"impact.cross_repository.edges[{index}].consuming_identity")
    _strings(cross.get("selected_repositories"), "impact.cross_repository.selected_repositories")
    if not isinstance(cross.get("complete"), bool):
        raise FamilyContractError("TYPE_BOOLEAN", "impact.cross_repository.complete", "must be boolean")
    _strings(cross.get("limitations"), "impact.cross_repository.limitations")
    edge_repositories = sorted(
        {
            edge["consumer_repository"]
            for edge_value in edges
            for edge in [_object(edge_value, "impact.cross_repository.edges")]
        }
    )
    if edge_repositories != sorted(cross["selected_repositories"]):
        raise FamilyContractError(
            "INVENTORY_MISMATCH",
            "impact.cross_repository.selected_repositories",
            "must equal the consumer repositories represented by edges",
        )
    coverage = _object(cross.get("coverage"), "impact.cross_repository.coverage")
    _string(coverage.get("registry_identity"), "impact.cross_repository.coverage.registry_identity", sha256=True)
    for field in (
        "registered_family_project_count",
        "classified_project_count",
        "semantic_graph_participant_count",
        "explicit_nonparticipant_count",
        "unclassified_project_count",
    ):
        _non_negative_int(coverage.get(field), f"impact.cross_repository.coverage.{field}")
    _strings(coverage.get("unclassified_repositories"), "impact.cross_repository.coverage.unclassified_repositories")
    for field, allowed in (
        ("coverage_status", ("complete", "incomplete", "not_requested")),
        ("topology_status", ("complete", "complete_among_declared_participants", "incomplete", "unavailable", "not_requested")),
    ):
        status = coverage.get(field)
        if status not in allowed:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"impact.cross_repository.coverage.{field}", f"unsupported coverage status {status!r}")
    return dict(cross)


def validate_plan(
    value: Any,
    *,
    source_path: Path | None = None,
    plan_path: Path | None = None,
    inventory_test_identities: Sequence[str] | None = None,
) -> dict[str, Any]:
    vocab = _plan_vocab()
    plan = _object(value, "<root>")
    if plan.get("schema_version") != PLAN_SCHEMA:
        raise FamilyContractError("SCHEMA_UNSUPPORTED", "schema_version", f"must be {PLAN_SCHEMA}")
    plan_id = _string(plan.get("plan_id"), "plan_id", sha256=True)
    if plan_id != plan_identity(plan):
        raise FamilyContractError("IDENTITY_MISMATCH", "plan_id", "does not match the canonical plan identity")

    source = _object(plan.get("source"), "source")
    _string(source.get("path"), "source.path")
    _string(source.get("sha256"), "source.sha256", sha256=True)
    for field in ("subject_identity", "subject_fingerprint"):
        if field in source:
            _string(source[field], f"source.{field}", sha256=field == "subject_fingerprint")

    impact = _object(plan.get("impact"), "impact")
    _string(impact.get("graph_identity"), "impact.graph_identity", sha256=True)
    _strings(impact.get("roots"), "impact.roots")
    _non_negative_int(impact.get("affected_count"), "impact.affected_count")
    _strings(impact.get("direct_dependents"), "impact.direct_dependents")
    _strings(impact.get("test_identities"), "impact.test_identities")
    _strings(impact.get("risk_flags"), "impact.risk_flags", allowed=vocab["risk_flags"])
    if "guarantee_domains" in impact:
        _strings(impact.get("guarantee_domains"), "impact.guarantee_domains", allowed=vocab["guarantee_domains"])
    if "change_kinds" in impact:
        _strings(impact.get("change_kinds"), "impact.change_kinds", allowed=vocab["change_kinds"])
    if "classification_schema_version" in impact and impact.get("classification_schema_version") != IMPACT_CLASSIFICATION_SCHEMA:
        raise FamilyContractError("SCHEMA_UNSUPPORTED", "impact.classification_schema_version", f"must be {IMPACT_CLASSIFICATION_SCHEMA}")
    if not isinstance(impact.get("complete"), bool):
        raise FamilyContractError("TYPE_BOOLEAN", "impact.complete", "must be boolean")
    _strings(impact.get("limitations"), "impact.limitations")
    cross = _validate_cross_repository(impact.get("cross_repository"))

    selection = _object(plan.get("selection"), "selection")
    level = selection.get("level")
    if level not in vocab["levels"]:
        raise FamilyContractError("VOCABULARY_UNKNOWN", "selection.level", "unsupported verification level")
    selected = _strings(selection.get("selected_test_identities"), "selection.selected_test_identities")
    available = _non_negative_int(selection.get("available_test_count"), "selection.available_test_count")
    if len(selected) > available:
        raise FamilyContractError("INVENTORY_MISMATCH", "selection.selected_test_identities", "selected count exceeds available test count")
    _strings(selection.get("escalation_reasons"), "selection.escalation_reasons", allowed=vocab["escalation_reasons"])
    selected_repositories = _strings(selection.get("selected_repositories"), "selection.selected_repositories")
    repository_count = _non_negative_int(selection.get("available_repository_count"), "selection.available_repository_count")
    if len(selected_repositories) > repository_count:
        raise FamilyContractError("INVENTORY_MISMATCH", "selection.selected_repositories", "selected count exceeds available repository count")
    routing_scope = selection.get("routing_scope")
    if routing_scope is None:
        routing_scope = (
            "selected_repositories"
            if level == "family" and selected_repositories
            else ("family" if level == "family" else "local")
        )
    elif routing_scope not in vocab["routing_scopes"]:
        raise FamilyContractError("VOCABULARY_UNKNOWN", "selection.routing_scope", "unsupported routing scope")
    if routing_scope == "local" and selected_repositories:
        raise FamilyContractError("ROUTING_SCOPE_INVALID", "selection.routing_scope", "local routing cannot name selected repositories")
    if routing_scope == "selected_repositories" and not selected_repositories:
        raise FamilyContractError("ROUTING_SCOPE_INVALID", "selection.selected_repositories", "selected-repository routing requires at least one consumer")
    if routing_scope == "family" and level != "family":
        raise FamilyContractError("ROUTING_SCOPE_INVALID", "selection.routing_scope", "family routing requires family verification level")

    proof = _object(plan.get("proof"), "proof")
    if not isinstance(proof.get("sufficient_to_stop"), bool):
        raise FamilyContractError("TYPE_BOOLEAN", "proof.sufficient_to_stop", "must be boolean")
    evidence = _strings(proof.get("required_evidence"), "proof.required_evidence", allowed=vocab["required_evidence"])
    boundary = _object(proof.get("boundary"), "proof.boundary")
    claimed_scope = boundary.get("claimed_scope")
    if claimed_scope not in vocab["proof_boundaries"]:
        raise FamilyContractError("VOCABULARY_UNKNOWN", "proof.boundary.claimed_scope", "unsupported proof boundary")
    if not isinstance(boundary.get("established"), bool):
        raise FamilyContractError("TYPE_BOOLEAN", "proof.boundary.established", "must be boolean")
    _string(boundary.get("executor"), "proof.boundary.executor")
    stop_condition = _string(boundary.get("stop_condition"), "proof.boundary.stop_condition")
    if stop_condition not in evidence:
        raise FamilyContractError("PROOF_BOUNDARY_INVALID", "proof.boundary.stop_condition", "must name one of proof.required_evidence")
    expected_scope = "repository" if level == "repository_canonical" else level
    if routing_scope == "selected_repositories":
        expected_scope = "selected_repositories"
    if claimed_scope != expected_scope:
        raise FamilyContractError("PROOF_BOUNDARY_INVALID", "proof.boundary.claimed_scope", f"must be {expected_scope} for selection level {level}")
    if boundary["established"] != proof["sufficient_to_stop"]:
        raise FamilyContractError("PROOF_BOUNDARY_INVALID", "proof.boundary.established", "must match proof.sufficient_to_stop")
    if level == "family" and proof["sufficient_to_stop"]:
        raise FamilyContractError("PROOF_BOUNDARY_INVALID", "proof.sufficient_to_stop", "family routing evidence is not family proof")
    if level == "family" and routing_scope == "family" and "family_verification_pass" not in evidence:
        raise FamilyContractError("PROOF_BOUNDARY_INVALID", "proof.required_evidence", "family plans require family_verification_pass")
    if routing_scope == "selected_repositories" and "selected_consumer_proofs_pass" not in evidence:
        raise FamilyContractError("PROOF_BOUNDARY_INVALID", "proof.required_evidence", "selected-repository plans require selected_consumer_proofs_pass")

    provenance = _object(plan.get("provenance"), "provenance")
    _string(provenance.get("provider"), "provenance.provider")
    _string(provenance.get("policy"), "provenance.policy")

    reasons = selection["escalation_reasons"]
    if not impact["complete"] and not ({"impact_evidence_truncated", "unknown_changed_identity"} & set(reasons)):
        raise FamilyContractError("COMPLETENESS_REASON_MISSING", "selection.escalation_reasons", "incomplete impact requires an explicit uncertainty reason")
    if not cross["complete"] and "cross_repository_contract_changed" in reasons and "cross_repository_graph_incomplete" not in reasons:
        raise FamilyContractError("COMPLETENESS_REASON_MISSING", "selection.escalation_reasons", "incomplete cross-repository graph requires cross_repository_graph_incomplete")

    if source_path is not None:
        try:
            current_sha256 = hashlib.sha256(source_path.read_bytes()).hexdigest()
        except OSError as error:
            raise FamilyContractError("SOURCE_UNAVAILABLE", "source.path", str(error)) from error
        if source["sha256"] != current_sha256:
            raise FamilyContractError("SOURCE_STALE", "source.sha256", "does not match the current source")
        declared = Path(source["path"])
        if not declared.is_absolute() and plan_path is not None:
            declared = plan_path.parent / declared
        try:
            if declared.resolve() != source_path.resolve():
                raise FamilyContractError("SOURCE_BINDING_MISMATCH", "source.path", "does not match the current source")
        except OSError as error:
            raise FamilyContractError("SOURCE_UNAVAILABLE", "source.path", str(error)) from error

    if inventory_test_identities is not None:
        inventory = set(inventory_test_identities)
        missing = sorted(set(selected) - inventory)
        if missing:
            raise FamilyContractError("INVENTORY_MISMATCH", "selection.selected_test_identities", ", ".join(missing))
        if available != len(inventory):
            raise FamilyContractError("INVENTORY_MISMATCH", "selection.available_test_count", "does not match the current inventory")

    return deepcopy(dict(plan))


def validate_inventory(value: Any, identities: Sequence[str]) -> dict[str, Any]:
    return validate_plan(value, inventory_test_identities=identities)


def _validate_executor(value: Any, path: str) -> dict[str, Any]:
    executor = _object(value, path)
    provider = _string(executor.get("provider"), f"{path}.provider", check_bound=True)
    kind = executor.get("kind")
    if kind not in EXECUTOR_KINDS:
        raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.kind", f"unsupported executor kind {kind!r}")
    entrypoint = _string(executor.get("entrypoint"), f"{path}.entrypoint", check_bound=True)
    result: dict[str, Any] = {"provider": provider, "kind": kind, "entrypoint": entrypoint}
    for field in ("declaration_identities", "test_case_identities", "source_paths", "library_paths"):
        if field in executor:
            result[field] = _strings(executor[field], f"{path}.{field}")
    for field in ("verifier_identity", "target_identity", "working_directory"):
        if field in executor:
            result[field] = _string(executor[field], f"{path}.{field}", check_bound=True)
    if "argv" in executor:
        raw_argv = executor["argv"]
        if not isinstance(raw_argv, list) or not raw_argv or not all(isinstance(x, str) and x for x in raw_argv):
            raise FamilyContractError("TYPE_ARRAY", f"{path}.argv", "must be a non-empty array of non-empty strings")
        if len(raw_argv) > 16:
            raise FamilyContractError("BOUND_EXCEEDED", f"{path}.argv", "must contain at most 16 arguments")
        result["argv"] = list(raw_argv)
    if "timeout_seconds" in executor:
        timeout = executor["timeout_seconds"]
        if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 3600:
            raise FamilyContractError("INTEGER_INVALID", f"{path}.timeout_seconds", "must be between 1 and 3600")
        result["timeout_seconds"] = timeout
    if "host_grants" in executor:
        raw_grant_sets = executor["host_grants"]
        if not isinstance(raw_grant_sets, list):
            raise FamilyContractError("TYPE_ARRAY", f"{path}.host_grants", "must be an array")
        grant_sets: list[dict[str, Any]] = []
        seen_test_ids: set[str] = set()
        for idx, raw_set in enumerate(raw_grant_sets):
            gpath = f"{path}.host_grants[{idx}]"
            gset = _object(raw_set, gpath)
            if set(gset) != {"test_case_identity", "grants"}:
                raise FamilyContractError("FIELD_INVALID", gpath, "must contain only test_case_identity and grants")
            tid = _string(gset.get("test_case_identity"), f"{gpath}.test_case_identity", check_bound=True)
            if tid in seen_test_ids:
                raise FamilyContractError("DUPLICATE_IDENTITY", f"{gpath}.test_case_identity", "must be unique")
            seen_test_ids.add(tid)
            raw_grants = gset.get("grants")
            if not isinstance(raw_grants, list) or not raw_grants:
                raise FamilyContractError("TYPE_ARRAY", f"{gpath}.grants", "must be a non-empty array")
            grants: list[dict[str, Any]] = []
            seen_grants: set[tuple[str, str]] = set()
            for gidx, raw_grant in enumerate(raw_grants):
                ipath = f"{gpath}.grants[{gidx}]"
                item = _object(raw_grant, ipath)
                if set(item) - {"capability", "locator", "bytes"}:
                    raise FamilyContractError("FIELD_INVALID", ipath, "contains an unsupported grant field")
                cap = _string(item.get("capability"), f"{ipath}.capability", check_bound=True)
                loc = item.get("locator", "")
                if not isinstance(loc, str) or len(loc) > _IDENTITY_LENGTH:
                    raise FamilyContractError("TYPE_STRING", f"{ipath}.locator", "must be a bounded string")
                raw_bytes = item.get("bytes", [])
                if not isinstance(raw_bytes, list) or len(raw_bytes) > 4096:
                    raise FamilyContractError("TYPE_ARRAY", f"{ipath}.bytes", "must be a bounded byte array")
                bvals = []
                for bidx, b in enumerate(raw_bytes):
                    if not isinstance(b, int) or isinstance(b, bool) or not 0 <= b <= 255:
                        raise FamilyContractError("INTEGER_INVALID", f"{ipath}.bytes[{bidx}]", "must be between 0 and 255")
                    bvals.append(b)
                key = (cap, loc)
                if key in seen_grants:
                    raise FamilyContractError("DUPLICATE_IDENTITY", ipath, "duplicate capability and locator")
                seen_grants.add(key)
                grants.append({"capability": cap, "locator": loc, "bytes": bvals})
            grant_sets.append({"test_case_identity": tid, "grants": grants})
        result["host_grants"] = grant_sets
    return result


def validate_obligation_inventory(value: Any, *, repository: str | None = None) -> dict[str, Any]:
    ov = _obligation_vocab()
    root = _object(value, "<root>")
    if root.get("schema_version") != OBLIGATION_INVENTORY_SCHEMA:
        raise FamilyContractError("SCHEMA_UNSUPPORTED", "schema_version", f"must be {OBLIGATION_INVENTORY_SCHEMA}")
    inv_repo = _string(root.get("repository"), "repository", check_bound=True)
    if repository is not None and inv_repo != repository:
        raise FamilyContractError("REPOSITORY_MISMATCH", "repository", f"must be {repository}")
    revision = _positive_int(root.get("revision"), "revision")
    raw_obs = root.get("obligations")
    if not isinstance(raw_obs, list):
        raise FamilyContractError("TYPE_ARRAY", "obligations", "must be an array")
    obligations: list[dict[str, Any]] = []
    for idx, raw_item in enumerate(raw_obs):
        path = f"obligations[{idx}]"
        item = _object(raw_item, path)
        ident = _string(item.get("identity"), f"{path}.identity", check_bound=True)
        domain = item.get("guarantee_domain")
        if domain not in ov["guarantee_domains"]:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.guarantee_domain", f"unsupported domain {domain!r}")
        role = item.get("evidence_role")
        if role not in ov["evidence_roles"]:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.evidence_role", f"unsupported evidence role {role!r}")
        lifecycle = item.get("lifecycle")
        if lifecycle not in ov["lifecycles"]:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.lifecycle", f"unsupported lifecycle {lifecycle!r}")
        scope = item.get("scope")
        if scope not in OBLIGATION_SCOPES:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.scope", f"unsupported scope {scope!r}")
        ev_id_obj = _object(item.get("evidence_identity"), f"{path}.evidence_identity")
        ev_identity = {
            f: _strings(ev_id_obj.get(f), f"{path}.evidence_identity.{f}")
            for f in ("subject_fields", "definition_fields", "execution_fields")
        }
        entry: dict[str, Any] = {
            "identity": ident,
            "title": _string(item.get("title", ident), f"{path}.title", check_bound=True),
            "guarantee_domain": domain,
            "evidence_role": role,
            "lifecycle": lifecycle,
            "scope": scope,
            "subjects": _strings(item.get("subjects"), f"{path}.subjects"),
            "invalidation_dependencies": _strings(item.get("invalidation_dependencies"), f"{path}.invalidation_dependencies"),
            "executor": _validate_executor(item.get("executor"), f"{path}.executor"),
            "evidence_identity": ev_identity,
        }
        if "backend_requirements" in item:
            backend = _object(item["backend_requirements"], f"{path}.backend_requirements")
            entry["backend_requirements"] = {
                f: ([] if backend.get(f) is None else _strings(backend.get(f), f"{path}.backend_requirements.{f}"))
                for f in ("profiles", "runtimes", "backends")
                if f in backend
            }
        if "retirement" in item:
            ret = _object(item["retirement"], f"{path}.retirement")
            keep = ret.get("retain_as")
            if keep not in {"delete", "reference_only", "scheduled"}:
                raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.retirement.retain_as", f"unsupported disposition {keep!r}")
            entry["retirement"] = {
                "trigger": _string(ret.get("trigger"), f"{path}.retirement.trigger", check_bound=True),
                "retain_as": keep,
            }
            if ret.get("replacement") is not None:
                entry["retirement"]["replacement"] = _string(ret["replacement"], f"{path}.retirement.replacement", check_bound=True)
        if item.get("notes") is not None:
            entry["notes"] = _string(item["notes"], f"{path}.notes", check_bound=True)
        obligations.append(entry)
    ids = [o["identity"] for o in obligations]
    if len(ids) != len(set(ids)):
        raise FamilyContractError("DUPLICATE_IDENTITY", "obligations", "obligation identities must be unique")
    return {
        "schema_version": OBLIGATION_INVENTORY_SCHEMA,
        "repository": inv_repo,
        "revision": revision,
        "obligations": obligations,
    }


def validate_obligation_plan(value: Any) -> dict[str, Any]:
    ov = _obligation_vocab()
    root = _object(value, "<root>")
    if root.get("schema_version") != OBLIGATION_PLAN_SCHEMA:
        raise FamilyContractError("SCHEMA_UNSUPPORTED", "schema_version", f"must be {OBLIGATION_PLAN_SCHEMA}")
    pid = _string(root.get("obligation_plan_id"), "obligation_plan_id", check_bound=True)
    if pid != obligation_plan_identity(root):
        raise FamilyContractError("IDENTITY_MISMATCH", "obligation_plan_id", "does not match canonical identity")
    _string(root.get("verification_plan_id"), "verification_plan_id", check_bound=True)
    source = _object(root.get("source"), "source")
    _string(source.get("path"), "source.path", check_bound=True)
    _string(source.get("sha256"), "source.sha256", check_bound=True)
    _string(root.get("impact_identity"), "impact_identity", check_bound=True)
    if root.get("impact") is not None:
        impact = _object(root["impact"], "impact")
        _strings(impact.get("guarantee_domains", []), "impact.guarantee_domains", allowed=ov["guarantee_domains"])
        _strings(impact.get("change_kinds", []), "impact.change_kinds")
        _strings(impact.get("roots", []), "impact.roots")
    inventory = _object(root.get("inventory"), "inventory")
    _string(inventory.get("repository"), "inventory.repository", check_bound=True)
    _string(inventory.get("identity"), "inventory.identity", check_bound=True)
    _positive_int(inventory.get("revision"), "inventory.revision")

    repository = root.get("repository")
    repository_scope: str | None = None
    required_repository: list[str] = []
    selected_repository: list[str] = []
    missing_repository: list[str] = []
    if repository is not None:
        repository = _object(repository, "repository")
        _string(repository.get("identity"), "repository.identity", check_bound=True)
        _string(repository.get("revision"), "repository.revision", check_bound=True)
        _string(repository.get("fingerprint"), "repository.fingerprint", check_bound=True)
        _string(repository.get("inventory_identity"), "repository.inventory_identity", check_bound=True)
        repository_scope = repository.get("scope")
        if repository_scope not in REPOSITORY_PLAN_SCOPES:
            raise FamilyContractError("VOCABULARY_UNKNOWN", "repository.scope", "unsupported repository proof scope")
        if not isinstance(repository.get("complete"), bool):
            raise FamilyContractError("TYPE_BOOLEAN", "repository.complete", "must be boolean")
        required_repository = _strings(repository.get("required_obligation_identities"), "repository.required_obligation_identities")
        selected_repository = _strings(repository.get("selected_obligation_identities"), "repository.selected_obligation_identities")
        missing_repository = _strings(repository.get("missing_obligation_identities"), "repository.missing_obligation_identities")
        src_invs = repository.get("compiler_test_inventories", [])
        if not isinstance(src_invs, list):
            raise FamilyContractError("TYPE_ARRAY", "repository.compiler_test_inventories", "must be an array")
        for idx, sinv_val in enumerate(src_invs):
            sinv = _object(sinv_val, f"repository.compiler_test_inventories[{idx}]")
            _string(sinv.get("path"), f"repository.compiler_test_inventories[{idx}].path", check_bound=True)
            if sinv.get("scope") != "source_module":
                raise FamilyContractError("PROOF_BOUNDARY_INVALID", f"repository.compiler_test_inventories[{idx}].scope", "compiler test inventories remain source_module scoped")
            _string(sinv.get("identity"), f"repository.compiler_test_inventories[{idx}].identity", check_bound=True)
            _strings(sinv.get("test_case_identities"), f"repository.compiler_test_inventories[{idx}].test_case_identities")
        if sorted(set(required_repository) - set(selected_repository)) != sorted(missing_repository):
            raise FamilyContractError("INVENTORY_MISMATCH", "repository.missing_obligation_identities", "must equal the declared required identities absent from the selected set")
        if repository.get("complete") and (missing_repository or required_repository != selected_repository):
            raise FamilyContractError("PROOF_BOUNDARY_INVALID", "repository.complete", "complete closure must select every declared repository obligation")

    raw_obligations = root.get("obligations")
    if not isinstance(raw_obligations, list):
        raise FamilyContractError("TYPE_ARRAY", "obligations", "must be an array")
    normalized_obligations: list[dict[str, Any]] = []
    for idx, raw_item in enumerate(raw_obligations):
        path = f"obligations[{idx}]"
        item = _object(raw_item, path)
        status = item.get("status")
        if status not in ov["statuses"]:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.status", f"unsupported status {status!r}")
        lifecycle = item.get("lifecycle")
        if lifecycle not in ov["lifecycles"]:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.lifecycle", f"unsupported lifecycle {lifecycle!r}")
        domain = item.get("guarantee_domain")
        if domain not in ov["guarantee_domains"]:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.guarantee_domain", f"unsupported domain {domain!r}")
        role = item.get("evidence_role")
        if role not in ov["evidence_roles"]:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.evidence_role", f"unsupported evidence role {role!r}")
        entry: dict[str, Any] = {
            "identity": _string(item.get("identity"), f"{path}.identity", check_bound=True),
            "scope": item.get("scope", "local"),
            "status": status,
            "lifecycle": lifecycle,
            "guarantee_domain": domain,
            "evidence_role": role,
            "reason": _string(item.get("reason"), f"{path}.reason", check_bound=True),
            "evidence_identities": _strings(item.get("evidence_identities", []), f"{path}.evidence_identities"),
            "test_case_identities": _strings(item.get("test_case_identities", []), f"{path}.test_case_identities"),
        }
        if entry["scope"] not in OBLIGATION_SCOPES:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{path}.scope", "unsupported scope")
        for f in ("definition_identity", "subject_identity", "subject_fingerprint", "executor_identity", "verifier_identity", "invalidation_identity"):
            if item.get(f) is not None:
                entry[f] = _string(item[f], f"{path}.{f}", check_bound=True)
        if item.get("executor") is not None:
            entry["executor"] = _validate_executor(item["executor"], f"{path}.executor")
        normalized_obligations.append(entry)
    if len({o["identity"] for o in normalized_obligations}) != len(normalized_obligations):
        raise FamilyContractError("DUPLICATE_IDENTITY", "obligations", "selected identities must be unique")

    if root.get("excluded") is not None:
        excluded = root["excluded"]
        if not isinstance(excluded, list):
            raise FamilyContractError("TYPE_ARRAY", "excluded", "must be an array")
        for idx, item in enumerate(excluded):
            e = _object(item, f"excluded[{idx}]")
            _string(e.get("identity"), f"excluded[{idx}].identity", check_bound=True)
            if e.get("lifecycle") not in ov["lifecycles"]:
                raise FamilyContractError("VOCABULARY_UNKNOWN", f"excluded[{idx}].lifecycle", "unsupported lifecycle")
            _string(e.get("reason"), f"excluded[{idx}].reason", check_bound=True)

    raw_evidence = root.get("evidence", [])
    if not isinstance(raw_evidence, list):
        raise FamilyContractError("TYPE_ARRAY", "evidence", "must be an array")
    normalized_evidence: list[dict[str, Any]] = []
    for idx, raw_ev in enumerate(raw_evidence):
        epath = f"evidence[{idx}]"
        ev = _object(raw_ev, epath)
        st = ev.get("status")
        if st not in {"PASS", "FAIL", "UNKNOWN"}:
            raise FamilyContractError("VOCABULARY_UNKNOWN", f"{epath}.status", f"unsupported evidence status {st!r}")
        rec: dict[str, Any] = {
            "status": st,
            "evidence_identity": _string(ev.get("evidence_identity"), f"{epath}.evidence_identity", check_bound=True),
        }
        for f in ("obligation_identity", "repository_identity", "repository_revision", "repository_fingerprint", "subject_identity", "subject_fingerprint", "definition_identity", "executor_identity", "verifier_identity", "invalidation_identity", "reason"):
            if ev.get(f) is not None:
                rec[f] = _string(ev[f], f"{epath}.{f}", check_bound=True)
        normalized_evidence.append(rec)

    stop = _object(root.get("stop"), "stop")
    if not isinstance(stop.get("sufficient_to_stop"), bool):
        raise FamilyContractError("TYPE_BOOLEAN", "stop.sufficient_to_stop", "must be boolean")
    required_stop = _strings(stop.get("required_obligation_identities"), "stop.required_obligation_identities")
    _strings(stop.get("new_execution_required"), "stop.new_execution_required")
    _strings(stop.get("escalation_reasons"), "stop.escalation_reasons")
    _string(stop.get("boundary"), "stop.boundary", check_bound=True)

    if repository_scope == "repository_canonical":
        assert repository is not None
        if not repository.get("complete") and stop.get("sufficient_to_stop"):
            raise FamilyContractError("PROOF_BOUNDARY_INVALID", "stop.sufficient_to_stop", "incomplete repository closure cannot establish a proof")
        if set(required_repository) != set(required_stop):
            raise FamilyContractError("INVENTORY_MISMATCH", "stop.required_obligation_identities", "must equal the repository-canonical obligation set")
        if set(selected_repository) != set(required_stop) and stop.get("sufficient_to_stop"):
            raise FamilyContractError("PROOF_BOUNDARY_INVALID", "stop.sufficient_to_stop", "repository closure requires every declared obligation")
        by_id = {o["identity"]: o for o in normalized_obligations}
        actual_sel = [o["identity"] for o in normalized_obligations if o["scope"] == "repository_canonical"]
        if set(actual_sel) != set(repository.get("selected_obligation_identities", [])):
            raise FamilyContractError("INVENTORY_MISMATCH", "repository.selected_obligation_identities", "must match the selected repository-canonical obligations")
        ev_by_id: dict[str, list[dict[str, Any]]] = {}
        for ev in normalized_evidence:
            oid = ev.get("obligation_identity")
            if oid:
                ev_by_id.setdefault(oid, []).append(ev)
        for ident in stop["required_obligation_identities"]:
            sel = by_id.get(ident)
            if sel is None and ident in missing_repository and not repository.get("complete"):
                continue
            if sel is None or sel["scope"] != "repository_canonical":
                raise FamilyContractError("INVENTORY_MISMATCH", "obligations", f"repository obligation {ident!r} is absent or has source-local scope")
            if sel.get("status") == "current":
                exact = [
                    item for item in ev_by_id.get(ident, [])
                    if item.get("repository_identity") == repository.get("identity")
                    and item.get("repository_fingerprint") == repository.get("fingerprint")
                    and item.get("subject_identity") == sel.get("subject_identity")
                    and item.get("subject_fingerprint") == sel.get("subject_fingerprint")
                    and item.get("definition_identity") == sel.get("definition_identity")
                    and item.get("executor_identity") == sel.get("executor_identity")
                    and item.get("verifier_identity") == sel.get("verifier_identity")
                    and item.get("invalidation_identity") == sel.get("invalidation_identity")
                ]
                if not exact or any(item.get("status") != "PASS" for item in exact):
                    raise FamilyContractError("EVIDENCE_STALE", f"obligations.{ident}", "current status lacks complete, current identity-bound PASS evidence")
        if stop.get("sufficient_to_stop") and any(by_id[ident]["status"] != "current" for ident in stop["required_obligation_identities"]):
            raise FamilyContractError("PROOF_BOUNDARY_INVALID", "stop.sufficient_to_stop", "all required repository obligations must be current PASS")
    elif repository_scope == "source_module" and stop.get("sufficient_to_stop"):
        raise FamilyContractError("PROOF_BOUNDARY_INVALID", "stop.sufficient_to_stop", "source-module inventory cannot establish repository closure")
    elif stop.get("sufficient_to_stop") and any(o["scope"] == "repository_canonical" for o in normalized_obligations):
        raise FamilyContractError("PROOF_BOUNDARY_INVALID", "stop.sufficient_to_stop", "repository-canonical obligations require an explicit repository closure object")
    return deepcopy(dict(root))


def contract_vocab() -> tuple[tuple[str, ...], set[str]]:
    vocab = _plan_vocab()
    return tuple(vocab["levels"]), set(vocab["escalation_reasons"])


def verification_plan_contract() -> SimpleNamespace:
    """Compatibility namespace backed by versioned JSON Schema artifacts (no sibling importlib)."""
    vocab = _plan_vocab()
    return SimpleNamespace(
        PLAN_SCHEMA=PLAN_SCHEMA,
        VERIFICATION_LEVELS=vocab["levels"],
        ESCALATION_REASONS=vocab["escalation_reasons"],
        plan_identity=plan_identity,
        validate_plan=validate_plan,
        VerificationPlanError=FamilyContractError,
    )


def obligation_plan_contract() -> SimpleNamespace:
    """Compatibility namespace backed by versioned JSON Schema artifacts (no sibling importlib)."""
    ov = _obligation_vocab()
    return SimpleNamespace(
        OBLIGATION_PLAN_SCHEMA=OBLIGATION_PLAN_SCHEMA,
        OBLIGATION_INVENTORY_SCHEMA=OBLIGATION_INVENTORY_SCHEMA,
        OBLIGATION_STATUSES=ov["statuses"],
        obligation_plan_identity=obligation_plan_identity,
        validate_obligation_plan=validate_obligation_plan,
        validate_inventory=validate_obligation_inventory,
        ObligationPlanError=FamilyContractError,
    )
