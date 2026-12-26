from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = next(
    (path for path in (ROOT.parent, *ROOT.parents) if (path / "mncs-language").is_dir()),
    ROOT.parent,
)
LANGUAGE_ROOT = WORKSPACE_ROOT / "mncs-language"
_default_mncs = LANGUAGE_ROOT / "target/release/mncs"
if not _default_mncs.is_file():
    _default_mncs = LANGUAGE_ROOT / "target/debug/mncs"
MNCS = Path(os.environ.get("MNCS_BINARY", os.environ.get("MNCS", str(_default_mncs))))

sys.path.insert(0, str(ROOT / "tools"))
import mncs_test  # noqa: E402


def _environment() -> dict[str, str]:
    environment = dict(os.environ)
    explicit = environment.get("MNCS_STDLIB_ROOT")
    stdlib = Path(explicit) / "library" if explicit else WORKSPACE_ROOT / "mncs-stdlib/library"
    if not stdlib.is_dir():
        stdlib = LANGUAGE_ROOT / "library"
    environment["MNCS_LIBRARY_PATH"] = os.pathsep.join((str(stdlib), str(ROOT / "native")))
    return environment


def _identity_set_digest(identities: list[str]) -> str:
    canonical = json.dumps(sorted(identities), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(b"mncs.test.identity-set.v1\x00" + canonical.encode("utf-8")).hexdigest()


pytestmark = pytest.mark.skipif(
    not MNCS.is_file() or not os.access(MNCS, os.X_OK),
    reason="a built sibling MNCS executable is required",
)


def test_check_result_family_selection_uses_shared_merge_sort(
    tmp_path: Path,
) -> None:
    expected = [f"test-{index:03d}" for index in range(64)]
    result = {
        "schema_version": mncs_test.RESULT_SCHEMA,
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {},
        "tests": [],
        "selection": {"selected_test_identities": list(reversed(expected))},
        "test_inventory": {"inventory_identity": "b" * 64},
    }

    response = mncs_test._native_check_result_json_response(
        mncs_test.json_bytes(result),
        expected_test_identities=expected,
        expected_inventory_identity="b" * 64,
        result_digest="d" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:shared-identity-sort",
        claim="Verify native family selection comparison through the shared identity sorter",
    )

    assert response is not None
    family = response["family_metadata"]
    assert family["supported"] is True
    assert family["selection_comparison_supported"] is True
    assert family["selection_matches_expected"] is True


def test_check_result_family_selection_list_comparison_supports_256_items_natively(
    tmp_path: Path,
) -> None:
    expected = [f"test-{index:03d}" for index in range(256)]
    result = {
        "schema_version": mncs_test.RESULT_SCHEMA,
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {},
        "tests": [],
        "selection": {"selected_test_identities": expected},
        "test_inventory": {"inventory_identity": "b" * 64},
    }

    response = mncs_test._native_check_result_json_response(
        mncs_test.json_bytes(result),
        expected_test_identities=expected,
        expected_inventory_identity="b" * 64,
        result_digest="d" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:sorted-identity-bound",
        claim="Verify native family selection comparison at the 256-identity bound",
    )

    assert response is not None
    assert response["supported"] is True
    family = response["family_metadata"]
    assert family["supported"] is True
    assert family["selection_comparison_supported"] is True
    assert family["selection_matches_expected"] is True
    assert len(family["selected_test_identities"]) == 256


def test_check_result_family_selection_uses_compact_digest_at_128_item_bound(
    tmp_path: Path,
) -> None:
    expected = [f"test-{index:03d}" for index in range(124)] + [
        'identity-quote-"-backslash-\\',
        "identity-line\nbreak",
        "identity-unicode-🛰️",
        "identity-controls-\x01\x08\x09\x0b\x0c\r",
    ]
    expected.sort()
    result = {
        "schema_version": mncs_test.RESULT_SCHEMA,
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {},
        "tests": [],
        "selection": {"selected_test_identities": expected},
        "test_inventory": {"inventory_identity": "b" * 64},
    }

    response = mncs_test._native_check_result_json_response(
        mncs_test.json_bytes(result),
        expected_test_identities_digest=_identity_set_digest(expected),
        expected_inventory_identity="b" * 64,
        result_digest="d" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:digest-identity-bound",
        claim="Verify compact native family identity comparison at the 128-identity bound",
    )

    assert response is not None
    family = response["family_metadata"]
    assert family["supported"] is True
    assert family["selection_comparison_supported"] is True
    assert family["selection_matches_expected"] is True


def test_check_result_family_digest_preserves_unsorted_selection_rejection(
    tmp_path: Path,
) -> None:
    expected = ["mncs:test-case:a", "mncs:test-case:z"]
    result = {
        "schema_version": mncs_test.RESULT_SCHEMA,
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {},
        "tests": [],
        "selection": {"selected_test_identities": list(reversed(expected))},
        "test_inventory": {"inventory_identity": "b" * 64},
    }

    response = mncs_test._native_check_result_json_response(
        mncs_test.json_bytes(result),
        expected_test_identities_digest=_identity_set_digest(expected),
        expected_inventory_identity="b" * 64,
        result_digest="d" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:digest-unsorted-identity-rejection",
        claim="Verify native digest mode preserves strict identity ordering",
    )

    assert response is not None
    family = response["family_metadata"]
    assert family["supported"] is False
    assert family["selection_comparison_supported"] is False
    assert family["selection_matches_expected"] is False


def test_check_result_family_selection_digest_supports_256_items_natively(
    tmp_path: Path,
) -> None:
    expected = [f"test-{index:03d}" for index in range(252)] + [
        'identity-quote-"-backslash-\\',
        "identity-line\nbreak",
        "identity-unicode-🛰️",
        "identity-controls-\x01\x08\x09\x0b\x0c\r",
    ]
    expected.sort()
    result = {
        "schema_version": mncs_test.RESULT_SCHEMA,
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {},
        "tests": [],
        "selection": {"selected_test_identities": expected},
        "test_inventory": {"inventory_identity": "b" * 64},
    }

    document = mncs_test.json_bytes(result)
    response = mncs_test._native_check_result_json_response(
        document,
        expected_test_identities_digest=_identity_set_digest(expected),
        expected_inventory_identity="b" * 64,
        result_digest="d" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:digest-identity-bound",
        claim="Verify native family selection digest at the complete 256-identity bound",
    )

    assert response is not None
    assert response["supported"] is True
    family = response["family_metadata"]
    assert family["supported"] is True
    assert family["selection_comparison_supported"] is True
    assert family["selection_matches_expected"] is True
    assert family["selected_test_identities"] == []
    projected = mncs_test._family_check_metadata_from_native(response, document)
    assert projected is not None
    assert projected["selection_comparison_supported"] is True
    assert projected["selection_matches_expected"] is True
    assert projected["selected_test_identities"] == []
    assert projected["selection_json"] is not None


def test_native_check_result_projection_matches_family_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    long_identity = "mncs:test-case:" + ("long-identity-" * 23)
    assert 256 < len(long_identity.encode("utf-8")) <= 512
    result_digest = "d" * 64
    source_digest = "a" * 64
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "scope": {"manifest": "mncs-test.toml"},
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": "the native test application is unavailable"},
        "summary": {"passed": 12, "failed": 2, "skipped": 3},
        "tests": [
            {"id": long_identity, "verdict": "FAIL"},
            {"id": "mncs:test-case:later", "verdict": "FAIL"},
        ],
        "provenance": {"runner": {"source_sha256": source_digest}},
        "run_id": "run-native-17",
        "selection": {
            "selected_test_identities": ["mncs:test-case:execution"],
            "future": {"label": "opaque value 🛰️", "flags": [True, None]},
        },
        "test_inventory": {"inventory_identity": "b" * 64},
        "experiment": {"run_identity": "run-family-17"},
    }
    test_result_document = mncs_test.json.dumps(result, ensure_ascii=False).encode("utf-8")
    test_result_document = test_result_document.replace(
        b"mncs:test-case:execution",
        b"mncs:test-case:\\u0065xecution",
    )

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:exact:check",
        claim="The exact repository-owned behavioral family check was executed by mncs-test",
        test_result_document=test_result_document,
    )

    digest = f"sha256:{result_digest}"
    uri = "urn:mncs-test:run-native-17"
    expected_summary = (
        f"unsupported: 12 passed, 2 failed, 3 skipped; failing_identity={long_identity}"
    )
    assert projected == {
        "schema_version": "mncs.check-result/1",
        "id": "family:exact:check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "scope": "mncs-test.toml",
        "claim": "The exact repository-owned behavioral family check was executed by mncs-test",
        "summary": expected_summary,
        "contract_revision": "mncs.test-result/1",
        "producer_revision": f"sha256:{source_digest}",
        "digest": digest,
        "unresolved": ["the native test application is unavailable"],
        "references": [
            {"kind": "mncs-test-result", "uri": uri, "digest": digest}
        ],
        "result_ref": {
            "kind": "mncs-test-result",
            "uri": uri,
            "digest": digest,
            "detail": "retrieve the retained result artifact when per-test detail is required",
        },
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "selection": result["selection"],
    }
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True
    family_native = native_responses[0]["family_metadata"]
    assert family_native["supported"] is True
    assert family_native["test_result_schema_valid"] is True
    assert family_native["verdict"] == "UNKNOWN"
    assert family_native["selected_test_identities"] == ["mncs:test-case:execution"]
    assert family_native["inventory_identity_present"] is True
    assert family_native["inventory_identity"] == "b" * 64
    assert family_native["run_identity_present"] is True
    assert family_native["run_identity"] == "run-family-17"
    selection_bytes = test_result_document[
        family_native["selection_start"] :
        family_native["selection_start"] + family_native["selection_length"]
    ]
    assert b"\\u0065" in selection_bytes

    decoded_inputs: list[object] = []
    original_loads = mncs_test.json.loads

    def observe_loads(payload, *args, **kwargs):
        decoded_inputs.append(payload)
        return original_loads(payload, *args, **kwargs)

    monkeypatch.setattr(mncs_test.json, "loads", observe_loads)
    family = mncs_test._family_check_metadata_from_native(
        native_responses[0], test_result_document
    )
    assert family is not None
    assert family["selected_test_identities"] == ["mncs:test-case:execution"]
    assert family["selection_json"] == selection_bytes
    assert decoded_inputs == []


def test_native_check_result_app_reports_invalid_family_check_schema(
    tmp_path: Path,
) -> None:
    test_result_document = mncs_test.json_bytes(
        {
            "schema_version": mncs_test.RESULT_SCHEMA,
            "provider": "mncs-test",
            "verdict": "PASS",
            "classification": "pass",
            "failure_class": "none",
            "summary": {},
            "tests": [],
            "selection": {
                "selected_test_identities": [
                    "mncs:test-case:z",
                    "mncs:test-case:a",
                ]
            },
            "test_inventory": {"inventory_identity": "b" * 64},
        }
    )
    check_document = b'{"schema_version":"mncs.check-result/2","verdict":"PASS"}'

    response = mncs_test._native_check_result_json_response(
        test_result_document,
        check_document=check_document,
        expected_test_identities=["mncs:test-case:a", "mncs:test-case:z"],
        expected_inventory_identity="a" * 64,
        result_digest="d" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:invalid-check-schema",
        claim="Exercise native CheckResult schema validation",
    )

    assert response is not None
    assert response["check_artifact"] == {
        "supported": True,
        "schema_valid": False,
        "verdict_valid": True,
        "verdict": "PASS",
        "verdict_comparison_supported": True,
        "verdict_matches_test_result": True,
    }
    assert response["family_metadata"]["selection_comparison_supported"] is True
    assert response["family_metadata"]["selection_matches_expected"] is True
    assert response["family_metadata"]["inventory_comparison_supported"] is True
    assert response["family_metadata"]["inventory_matches_expected"] is False

    disagreeing_check_response = mncs_test._native_check_result_json_response(
        test_result_document,
        check_document=b'{"schema_version":"mncs.check-result/1","verdict":"FAIL"}',
        expected_test_identities=["mncs:test-case:a", "mncs:test-case:z"],
        expected_inventory_identity="a" * 64,
        result_digest="d" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:verdict-mismatch",
        claim="Exercise native CheckResult verdict agreement",
    )

    assert disagreeing_check_response is not None
    assert disagreeing_check_response["check_artifact"] == {
        "supported": True,
        "schema_valid": True,
        "verdict_valid": True,
        "verdict": "FAIL",
        "verdict_comparison_supported": True,
        "verdict_matches_test_result": False,
    }


def test_native_check_result_public_document_matches_independent_golden(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source_digest = "a" * 64
    result_digest = "d" * 64
    claim = "The declared family was executed by mncs-test"
    result = {
        "schema_version": mncs_test.RESULT_SCHEMA,
        "id": "source-check-id",
        "provider": "mncs-test",
        "verdict": "PASS",
        "scope": {"manifest": "mncs-test-family.toml"},
        "classification": "pass",
        "failure_class": "none",
        "summary": {"passed": 1, "failed": 0, "skipped": 0},
        "tests": [{"id": "mncs:test-case:public-doc", "verdict": "PASS"}],
        "provenance": {"runner": {"source_sha256": source_digest}},
        "run_id": "run-native-public-document",
        "selection": {"selected_test_identities": ["mncs:test-case:public-doc"]},
        "test_inventory": {"inventory_identity": "b" * 64},
        "experiment": {"run_identity": "run-native-public-document"},
    }
    app_calls: list[tuple[dict, dict]] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            app_calls.append((request, kwargs))
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    response = mncs_test._native_check_result_json_response(
        mncs_test.json_bytes(result),
        result_digest=result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:public-document",
        claim=claim,
        preserve_public_projection_document=True,
    )

    assert response is not None
    assert response["supported"] is True
    assert response["projection_document_supported"] is True
    assert response["projection"]["provider"] == ""
    assert response["projection"]["unresolved_chunks"] == []
    assert len(app_calls) == 1
    request, kwargs = app_calls[0]
    assert request["projection_document_only"] is True
    assert kwargs["extra_result_filenames"] == ("check-result-public.json",)
    public_document = response["_public_check_result_document"]
    assert isinstance(public_document, bytes)
    assert mncs_test.json.loads(public_document) == {
        "schema_version": "mncs.check-result/1",
        "id": "family:public-document",
        "provider": "mncs-test",
        "verdict": "PASS",
        "scope": "mncs-test-family.toml",
        "claim": claim,
        "summary": "pass: 1 passed, 0 failed, 0 skipped",
        "contract_revision": "mncs.test-result/1",
        "producer_revision": f"sha256:{source_digest}",
        "digest": f"sha256:{result_digest}",
        "unresolved": [],
        "references": [
            {
                "kind": "mncs-test-result",
                "uri": "urn:mncs-test:run-native-public-document",
                "digest": f"sha256:{result_digest}",
            }
        ],
        "result_ref": {
            "kind": "mncs-test-result",
            "uri": "urn:mncs-test:run-native-public-document",
            "digest": f"sha256:{result_digest}",
            "detail": "retrieve the retained result artifact when per-test detail is required",
        },
        "classification": "pass",
        "failure_class": "none",
    }


def test_native_run_check_result_payload_skips_python_result_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = {
        "schema_version": mncs_test.RESULT_SCHEMA,
        "id": "run-native-check-result",
        "provider": "mncs-test",
        "verdict": "PASS",
        "scope": {"manifest": "mncs-test.toml"},
        "classification": "success",
        "failure_class": "none",
        "summary": {"passed": 1, "failed": 0, "skipped": 0},
        "tests": [{"id": "mncs:test-case:run-result", "verdict": "PASS"}],
        "run_id": "run-native-check-result",
        "selection": {
            "selected_test_identities": ["mncs:test-case:run-result"],
            "future": {"label": "opaque 🛰️", "flags": [True, None]},
        },
    }
    document = mncs_test.json_bytes(result)
    result_digest = mncs_test.sha256_bytes(document)
    forbidden_documents = {document}
    original_response = mncs_test._native_check_result_json_response

    def observe_native_response(*args: object, **kwargs: object) -> dict | None:
        response = original_response(*args, **kwargs)
        if isinstance(response, dict):
            native_document = response.get("_public_check_result_document")
            if isinstance(native_document, bytes):
                forbidden_documents.add(native_document)
        return response

    original_loads = mncs_test.json.loads

    def reject_native_documents(value: object, *args: object, **kwargs: object) -> object:
        encoded = value if isinstance(value, bytes) else (
            value.encode("utf-8") if isinstance(value, str) else None
        )
        if encoded in forbidden_documents:
            raise AssertionError("native TestResult and CheckResult documents must stay tokenized")
        return original_loads(value, *args, **kwargs)

    with monkeypatch.context() as local_patch:
        local_patch.setattr(
            mncs_test, "_native_check_result_json_response", observe_native_response
        )
        local_patch.setattr(mncs_test.json, "loads", reject_native_documents)
        response, payload = mncs_test._native_check_result_public_payload(
            document,
            result_digest=result_digest,
            mncs=str(MNCS),
            cwd=tmp_path,
            environment=_environment(),
        )

    assert response is not None
    assert response["supported"] is True
    assert response["projection_document_supported"] is True
    assert payload is not None
    compatibility = mncs_test.check_result(
        result,
        result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    )
    expected_payload = mncs_test._public_result_json_payload(
        compatibility,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    )
    assert payload == expected_payload
    assert original_loads(payload[0])["selection"] == result["selection"]


def test_raw_native_public_document_fallback_materializes_only_after_native_rejection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    native_document = mncs_test.json_bytes(
        {
            "schema_version": "mncs.check-result/1",
            "id": "family:raw-fallback",
            "verdict": "PASS",
            "summary": "pass: 1 passed, 0 failed, 0 skipped",
            "unresolved": [],
        }
    )
    selection_json = b'{"selected_test_identities":["mncs:test-case:one"]}'
    native_order_sources: list[bytes] = []
    native_payload_sources: list[bytes] = []

    def reject_native_order(source: bytes, **kwargs: object) -> None:
        native_order_sources.append(source)
        return None

    def reject_native_payload(source: bytes, **kwargs: object) -> None:
        native_payload_sources.append(source)
        return None

    monkeypatch.setattr(
        mncs_test, "_native_public_result_key_order", reject_native_order
    )
    monkeypatch.setattr(
        mncs_test, "_native_public_result_document_payload", reject_native_payload
    )
    payload, digest = mncs_test._public_result_json_payload_with_raw_selection(
        None,
        selection_json,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        native_document=native_document,
    )

    assert len(native_order_sources) == 1
    assert selection_json in native_order_sources[0]
    assert native_payload_sources == []
    assert payload == mncs_test.json_bytes(
        {
            "schema_version": "mncs.check-result/1",
            "id": "family:raw-fallback",
            "verdict": "PASS",
            "summary": "pass: 1 passed, 0 failed, 0 skipped",
            "unresolved": [],
            "selection": {"selected_test_identities": ["mncs:test-case:one"]},
        }
    )
    assert digest == mncs_test.sha256_bytes(payload)


def test_native_raw_public_document_key_order_does_not_scan_field_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claim = 'claim text includes the literal "summary": without changing the member boundary'
    native_document = mncs_test.json_bytes(
        {
            "schema_version": "mncs.check-result/1",
            "id": "family:key-order-span",
            "claim": claim,
            "summary": "pass: 1 passed, 0 failed, 0 skipped",
            "verdict": "PASS",
            "unresolved": [],
        }
    )
    selection_json = b'{"selected_test_identities":["mncs:test-case:one"]}'
    raw_source = (
        native_document.rstrip()[:-1]
        + b',"selection":'
        + selection_json
        + b"}"
    )
    forbidden_documents = {native_document, raw_source, selection_json}
    original_loads = mncs_test.json.loads

    def reject_projection_tree(value, *args, **kwargs):
        observed = value if isinstance(value, bytes) else (
            value.encode("utf-8") if isinstance(value, str) else b""
        )
        if observed in forbidden_documents:
            raise AssertionError("native public CheckResult bytes must not be decoded in Python")
        return original_loads(value, *args, **kwargs)

    monkeypatch.setattr(mncs_test.json, "loads", reject_projection_tree)
    payload, digest = mncs_test._public_result_json_payload_with_raw_selection(
        None,
        selection_json,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        native_document=native_document,
    )

    expected = {
        "schema_version": "mncs.check-result/1",
        "id": "family:key-order-span",
        "claim": claim,
        "summary": "pass: 1 passed, 0 failed, 0 skipped",
        "verdict": "PASS",
        "unresolved": [],
        "selection": {"selected_test_identities": ["mncs:test-case:one"]},
    }
    assert original_loads(payload) == expected
    assert payload == mncs_test.json_bytes(expected)
    assert digest == mncs_test.sha256_bytes(payload)

    null_payload, null_digest = mncs_test._public_result_json_payload_with_raw_selection(
        None,
        b"null",
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        native_document=native_document,
    )
    expected_null_selection = {**expected, "selection": None}
    assert original_loads(null_payload) == expected_null_selection
    assert null_payload == mncs_test.json_bytes(expected_null_selection)
    assert null_digest == mncs_test.sha256_bytes(null_payload)


def test_raw_selection_mapping_falls_back_when_native_key_order_declines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    value = {
        "verdict": "PASS",
        "schema_version": "mncs.check-result/1",
        "id": "family:key-order-fallback",
        "nested": {"z": 1, "a": 2},
        "selection": {"ignored": True},
    }
    selection_json = b'{"future":{"z":1,"a":2}}'
    order_sources: list[bytes] = []

    def decline_key_order(document: bytes, **kwargs: object) -> None:
        order_sources.append(document)
        return None

    def unexpected_formatter(*args: object, **kwargs: object) -> None:
        raise AssertionError("formatter must not run after key-order decline")

    monkeypatch.setattr(
        mncs_test, "_native_public_result_key_order", decline_key_order
    )
    monkeypatch.setattr(
        mncs_test,
        "_native_public_result_document_payload",
        unexpected_formatter,
    )

    payload, digest = mncs_test._public_result_json_payload_with_raw_selection(
        value,
        selection_json,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    )

    expected = {
        **value,
        "selection": mncs_test.json.loads(selection_json),
    }
    assert len(order_sources) == 1
    assert order_sources[0].startswith(
        b'{"verdict":"PASS","schema_version":"mncs.check-result/1"'
    )
    assert b'"nested":{"z":1,"a":2}' in order_sources[0]
    assert order_sources[0].endswith(b',"selection":' + selection_json + b"}")
    assert payload == mncs_test.json_bytes(expected)
    assert digest == mncs_test.sha256_bytes(payload)


def test_native_public_document_bound_keeps_full_multichunk_projection(
    tmp_path: Path,
) -> None:
    message = "x🛰️" * 512
    result = {
        "schema_version": mncs_test.RESULT_SCHEMA,
        "id": "source-multichunk",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "scope": {"manifest": "mncs-test-family.toml"},
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "failure": {"message": message},
        "tests": [],
        "run_id": "run-multichunk-public-document",
        "selection": {"selected_test_identities": ["mncs:test-case:multichunk"]},
        "test_inventory": {"inventory_identity": "b" * 64},
        "experiment": {"run_identity": "run-multichunk-public-document"},
    }
    result_document = mncs_test.json_bytes(result)
    result_digest = "e" * 64
    response = mncs_test._native_check_result_json_response(
        result_document,
        result_digest=result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:multichunk-public-document",
        claim="Exercise the bounded native public CheckResult document",
        preserve_public_projection_document=True,
    )

    assert response is not None
    assert response["supported"] is True
    assert response["projection_document_supported"] is True
    public_document = response["_public_check_result_document"]
    assert isinstance(public_document, bytes)
    assert response["projection"]["unresolved_chunks"] == []
    assert mncs_test.json.loads(public_document)["unresolved"] == [message]

    family = mncs_test._family_check_metadata_from_native(
        response, result_document
    )
    assert family is not None
    family_metadata = response["family_metadata"]
    assert family["selection_json"] == result_document[
        family_metadata["selection_start"] :
        family_metadata["selection_start"] + family_metadata["selection_length"]
    ]
    payload, digest = mncs_test._public_result_json_payload_with_raw_selection(
        None,
        family["selection_json"],
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        native_document=public_document,
    )
    compatibility = mncs_test.check_result(
        result,
        result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:multichunk-public-document",
        claim="Exercise the bounded native public CheckResult document",
    )
    assert payload == mncs_test.json_bytes(compatibility)
    assert digest == mncs_test.sha256_bytes(payload)

    overflow_message = "x🛰️" * 513
    overflow_result = dict(result, failure={"message": overflow_message})
    overflow_document = mncs_test.json_bytes(overflow_result)
    overflow_response = mncs_test._native_check_result_json_response(
        overflow_document,
        result_digest=result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:multichunk-public-document",
        claim="Exercise the bounded native public CheckResult document",
        preserve_public_projection_document=True,
    )
    assert overflow_response is not None
    assert overflow_response["supported"] is True
    assert overflow_response["projection_document_supported"] is False
    assert overflow_response["_public_check_result_document"] is None
    overflow_native = mncs_test.check_result(
        None,
        result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:multichunk-public-document",
        claim="Exercise the bounded native public CheckResult document",
        test_result_document=overflow_document,
        native_json_response=overflow_response,
        native_json_response_prepared=True,
        preserve_selection=False,
    )
    overflow_compatibility = mncs_test.check_result(
        overflow_result,
        result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:multichunk-public-document",
        claim="Exercise the bounded native public CheckResult document",
        preserve_selection=False,
    )
    assert overflow_native == overflow_compatibility
    assert overflow_native["unresolved"] == [overflow_message]


def test_raw_selection_public_result_uses_compatible_host_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selection_json = (
        '{"future":{"label":"opaque value 🛰️","flags":[true,null]},'
        '"selected_test_identities":["mncs:test-case:one"]}'
    ).encode("utf-8")
    check_result = {
        "schema_version": "mncs.check-result/1",
        "verdict": "PASS",
        "selection": None,
    }
    expected = {
        **check_result,
        "selection": {
            "future": {"label": "opaque value 🛰️", "flags": [True, None]},
            "selected_test_identities": ["mncs:test-case:one"],
        },
    }
    native_sources: list[bytes] = []
    order_sources: list[bytes] = []
    original_order = mncs_test._native_public_result_key_order

    def observe_order(source: bytes, **kwargs: object) -> bytes | None:
        order_sources.append(source)
        return original_order(source, **kwargs)

    def reject_native(source: bytes, **kwargs: object) -> None:
        native_sources.append(source)
        return None

    monkeypatch.setattr(
        mncs_test, "_native_public_result_document_payload", reject_native
    )
    monkeypatch.setattr(mncs_test, "_native_public_result_key_order", observe_order)
    payload, digest = mncs_test._public_result_json_payload_with_raw_selection(
        check_result,
        selection_json,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    )

    assert len(native_sources) == 1
    assert len(order_sources) == 1
    assert selection_json in order_sources[0]
    assert mncs_test.json.loads(native_sources[0])["selection"] == expected["selection"]
    assert payload == mncs_test.json_bytes(expected)
    assert digest == mncs_test.sha256_bytes(payload)


def test_native_projection_uses_external_check_id_when_source_id_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = {
        "schema_version": "mncs.test-result/1",
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {},
        "tests": [],
    }
    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "8" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:external-id",
        test_result_document=mncs_test.json.dumps(result, separators=(",", ":")).encode(),
    )

    assert projected["id"] == "family:external-id"
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True


def test_native_projection_rejects_duplicate_unrecognized_json_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = {
        "schema_version": "mncs.test-result/1",
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {},
        "tests": [],
    }
    document = (
        b'{"schema_version":"mncs.test-result/1","provider":"mncs-test",'
        b'"verdict":"PASS","classification":"pass","failure_class":"none",'
        b'"summary":{},"tests":[],"extra":1,"\\u0065xtra":2}'
    )
    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    mncs_test.check_result(
        result,
        "7" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:duplicate-key",
        test_result_document=document,
    )

    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is False


def test_native_projection_rejects_duplicate_key_at_object_member_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = {
        "schema_version": "mncs.test-result/1",
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {},
        "tests": [],
    }
    result.update({f"extra-{index:02d}": index for index in range(56)})
    assert len(result) == 63
    fields = [
        f"{mncs_test.json.dumps(key)}:{mncs_test.json.dumps(value)}"
        for key, value in result.items()
    ]
    fields.append('"extra-00":999')
    document = ("{" + ",".join(fields) + "}").encode("utf-8")

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append({"supported": response.get("supported")})
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    mncs_test.check_result(
        result,
        "7" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        check_id="family:duplicate-key-at-member-bound",
        test_result_document=document,
    )

    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is False


def test_native_source_projection_decodes_escaped_values_and_utf8_failure_chunks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity = 'mncs:test-case:quoted-"-duck-🦆-é'
    message_prefix = ('line one\nquoted "failure" 🦆 café ' * 10) + "end"
    message = message_prefix + "x" * (1024 - len(message_prefix.encode("utf-8")))
    assert len(message.encode("utf-8")) == 1024
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "scope": {"manifest": "mncs-test.toml"},
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": message},
        "summary": {"passed": 12, "failed": 2, "skipped": 3},
        "tests": [{"id": identity, "verdict": "FAIL"}],
        "provenance": {"runner": {"source_sha256": "f" * 64}},
        "run_id": "run-native-escaped-19",
        "selection": {"selected_test_identities": [identity]},
    }

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "9" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=mncs_test.json.dumps(
            result, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8"),
    )

    assert projected["summary"] == (
        f"unsupported: 12 passed, 2 failed, 3 skipped; failing_identity={identity}"
    )
    assert projected["unresolved"] == [message]
    assert projected["producer_revision"] == f"sha256:{'f' * 64}"
    assert projected["selection"] == result["selection"]
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True


def test_native_message_decoder_carries_surrogate_escape_across_block_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = ("x" * 1020) + "🦆"
    assert len(message.encode("utf-8")) == 1024
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": message},
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "tests": [],
        "run_id": "run-surrogate-boundary",
    }
    document = mncs_test.json.dumps(result, ensure_ascii=True, separators=(",", ":"))
    assert "\\ud83e\\udd86" in document

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append({
                "supported": response.get("supported"),
                "chunks": list(response.get("projection", {}).get("unresolved_chunks", [])),
            })
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document.encode("utf-8"),
    )

    assert projected["unresolved"] == [message]
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True
    assert "".join(native_responses[0]["chunks"]) == message


def test_native_check_result_projection_preserves_defaults_and_verdict_policy(
    tmp_path: Path,
) -> None:
    result_digest = "b" * 64
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "summary": {},
        "tests": [{"id": "not-a-failure", "verdict": "PASS"}],
        "run_id": "",
    }

    projected = mncs_test.check_result(
        result,
        result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    )

    digest = f"sha256:{result_digest}"
    uri = "urn:mncs-test:"
    assert projected == {
        "schema_version": "mncs.check-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "scope": "mncs-test",
        "claim": "MNCS-native tests were executed under the compiler-owned inventory or declared compatibility fixture",
        "summary": "unsupported: 0 passed, 0 failed, 0 skipped",
        "contract_revision": "mncs.test-result/1",
        "producer_revision": "sha256:",
        "digest": digest,
        "unresolved": ["unsupported capability"],
        "references": [
            {"kind": "mncs-test-result", "uri": uri, "digest": digest}
        ],
        "result_ref": {
            "kind": "mncs-test-result",
            "uri": uri,
            "digest": digest,
            "detail": "retrieve the retained result artifact when per-test detail is required",
        },
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "selection": None,
    }


def test_native_check_result_projection_reassembles_long_utf8_failure_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = ("failure-🦆é" * 438) + ("x" * 12)
    assert len(message.encode("utf-8")) == 6144
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": message},
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "tests": [],
        "run_id": "run-utf8",
    }

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append({
                "supported": response.get("supported"),
                "projection": {
                    "unresolved_chunks": list(
                        response.get("projection", {}).get("unresolved_chunks", [])
                    )
                },
            })
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=mncs_test.json.dumps(
            result, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8"),
    )

    assert projected["unresolved"] == [message]
    assert projected["result_ref"]["uri"] == "urn:mncs-test:run-utf8"
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True
    chunks = native_responses[0]["projection"]["unresolved_chunks"]
    assert len(chunks) > 1
    assert "".join(chunks) == message
    assert all(0 < len(chunk.encode("utf-8")) <= 1024 for chunk in chunks)


def test_native_check_result_projection_streams_failure_message_at_native_span_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pattern = "failure-🦆é"
    message_bytes = 10240
    message = pattern * (message_bytes // len(pattern.encode("utf-8")))
    message += "x" * (message_bytes - len(message.encode("utf-8")))
    assert len(message.encode("utf-8")) == message_bytes
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": message},
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "tests": [],
        "run_id": "run-message-span-bound",
    }
    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert len(document) < 65536

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append({
                "supported": response.get("supported"),
                "chunks": list(response.get("projection", {}).get("unresolved_chunks", [])),
            })
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert projected["unresolved"] == [message]
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True
    chunks = native_responses[0]["chunks"]
    assert len(chunks) > 8
    assert "".join(chunks) == message
    assert all(0 < len(chunk.encode("utf-8")) <= 1024 for chunk in chunks)


def test_native_check_result_projection_falls_back_above_native_message_span_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = "x" * 10241
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": message},
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "tests": [],
        "run_id": "run-message-over-bound",
    }
    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert len(document) <= mncs_test.CHECK_RESULT_JSON_NATIVE_MAX_DOCUMENT_BYTES

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append({"supported": response.get("supported")})
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert projected["unresolved"] == [message]
    assert native_responses == [{"supported": False}]


def test_native_check_result_projection_uses_native_execution_size_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": "native bounded message"},
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "tests": [],
        "run_id": "run-document-bound",
        "padding": "",
    }
    base_document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    padding_bytes = mncs_test.CHECK_RESULT_JSON_NATIVE_MAX_DOCUMENT_BYTES - len(base_document)
    pattern = "failure-🦆é"
    pattern_bytes = len(pattern.encode("utf-8"))
    padding = pattern * (padding_bytes // pattern_bytes)
    padding += "x" * (padding_bytes - len(padding.encode("utf-8")))
    result["padding"] = padding
    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert len(document) == mncs_test.CHECK_RESULT_JSON_NATIVE_MAX_DOCUMENT_BYTES
    assert len(mncs_test._public_result_input_chunks(document)) <= 64

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append({"supported": response.get("supported")})
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert projected["unresolved"] == ["native bounded message"]
    assert native_responses == [{"supported": True}]


def test_native_check_result_projection_scans_32_test_rows_natively(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {"passed": 32, "failed": 0, "skipped": 0},
        "tests": [
            {"id": f"native-case-{index:03d}", "verdict": "PASS"}
            for index in range(32)
        ],
        "run_id": "run-native-32-test-rows",
    }
    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert len(document) <= mncs_test.CHECK_RESULT_JSON_NATIVE_MAX_DOCUMENT_BYTES

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert projected["unresolved"] == []
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True
    family = native_responses[0]["family_metadata"]
    assert family["supported"] is True
    assert family["test_result_schema_valid"] is True
    assert family["verdict"] == "PASS"


def test_native_check_result_projection_scans_128_test_rows_within_step_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "PASS",
        "classification": "pass",
        "failure_class": "none",
        "summary": {"passed": 128, "failed": 0, "skipped": 0},
        "tests": [
            {"id": f"row-{index:03d}", "verdict": "PASS"}
            for index in range(128)
        ],
        "run_id": "run-native-128-test-rows",
    }
    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert len(document) <= mncs_test.CHECK_RESULT_JSON_NATIVE_MAX_DOCUMENT_BYTES

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert projected["unresolved"] == []
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True
    family = native_responses[0]["family_metadata"]
    assert family["supported"] is True
    assert family["test_result_schema_valid"] is True
    assert family["verdict"] == "PASS"


def test_native_check_result_projection_keeps_first_failure_for_128_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    failed_rows = {17, 99}
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "FAIL",
        "classification": "fail",
        "failure_class": "assertion_failure",
        "summary": {"passed": 126, "failed": 2, "skipped": 0},
        "tests": [
            {
                "id": f"row-{index:03d}",
                "verdict": "FAIL" if index in failed_rows else "PASS",
            }
            for index in range(128)
        ],
        "run_id": "run-native-128-first-failure",
    }
    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert len(document) <= mncs_test.CHECK_RESULT_JSON_NATIVE_MAX_DOCUMENT_BYTES
    result_digest = "c" * 64

    compatibility = mncs_test.check_result(
        result,
        result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    )
    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    native = mncs_test.check_result(
        result,
        result_digest,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert native == compatibility
    assert native["unresolved"] == []
    assert "failing_identity=row-017" in native["summary"]
    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is True
    family = native_responses[0]["family_metadata"]
    assert family["supported"] is True
    assert family["test_result_schema_valid"] is True
    assert family["verdict"] == "FAIL"


def test_native_check_result_projection_falls_back_above_native_document_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": "above-bound compatibility"},
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "tests": [],
        "run_id": "run-above-native-document-bound",
        "padding": "",
    }
    base_document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    target_bytes = mncs_test.CHECK_RESULT_JSON_NATIVE_MAX_DOCUMENT_BYTES + 1
    result["padding"] = "x" * (target_bytes - len(base_document))
    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert len(document) == target_bytes

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert native_responses == []
    assert projected["unresolved"] == ["above-bound compatibility"]


def test_native_check_result_projection_preserves_full_document_compatibility(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = ("failure-🦆é" * 5000) + "end"
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": message},
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "tests": [],
        "run_id": "run-utf8-over-bound",
    }

    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    assert len(document) > 65536

    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def observe_native_app(name: str, request: dict, **kwargs: object) -> dict:
        response = original_run_native_app(name, request, **kwargs)
        if name == "test-check-result-json-native.json":
            native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", observe_native_app)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert projected["unresolved"] == [message]
    assert native_responses == []


def test_native_check_result_projection_uses_string_scope_for_minimal_result(
    tmp_path: Path,
) -> None:
    result = mncs_test.minimal_result(
        classification="unsupported", exit_code=mncs_test.EXIT_UNSUPPORTED,
        message="native capability is unavailable",
        cwd=tmp_path,
    )

    projected = mncs_test.check_result(
        result,
        "e" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    )

    assert projected["scope"] == "mncs-test"


def test_native_check_result_projection_rejects_a_tampered_source_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = {
        "schema_version": "mncs.test-result/1",
        "id": "runner-check",
        "provider": "mncs-test",
        "verdict": "UNKNOWN",
        "classification": "unsupported",
        "failure_class": "unsupported_capability",
        "failure": {"message": "digest mismatch fallback"},
        "summary": {"passed": 0, "failed": 0, "skipped": 0},
        "tests": [],
        "run_id": "run-tampered-source-digest",
    }
    document = mncs_test.json.dumps(
        result, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    native_responses: list[dict] = []
    original_run_native_app = mncs_test.run_native_app

    def tamper_source_digest(name: str, request: dict, **kwargs: object) -> dict:
        if name != "test-check-result-json-native.json":
            return original_run_native_app(name, request, **kwargs)
        changed_request = {**request, "input_sha256": "0" * 64}
        response = original_run_native_app(name, changed_request, **kwargs)
        native_responses.append(response)
        return response

    monkeypatch.setattr(mncs_test, "run_native_app", tamper_source_digest)
    projected = mncs_test.check_result(
        result,
        "c" * 64,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
        test_result_document=document,
    )

    assert len(native_responses) == 1
    assert native_responses[0]["supported"] is False
    assert projected["unresolved"] == ["digest mismatch fallback"]
