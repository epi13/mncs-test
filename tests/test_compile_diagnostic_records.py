from __future__ import annotations

import json
import os
import subprocess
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

import sys

sys.path.insert(0, str(ROOT / "tools"))
import mncs_test  # noqa: E402


pytestmark = pytest.mark.skipif(
    not MNCS.is_file() or not os.access(MNCS, os.X_OK),
    reason="a built sibling MNCS executable is required",
)


def _environment() -> dict[str, str]:
    environment = dict(os.environ)
    explicit = environment.get("MNCS_STDLIB_ROOT")
    stdlib = Path(explicit) / "library" if explicit else WORKSPACE_ROOT / "mncs-stdlib/library"
    if not stdlib.is_dir():
        stdlib = LANGUAGE_ROOT / "library"
    environment["MNCS_LIBRARY_PATH"] = os.pathsep.join((str(stdlib), str(ROOT / "native")))
    return environment


def test_compile_entry_carries_native_diagnostic_span_opaquely(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = ROOT / "tests/fixtures/compile_fail.mncs"
    environment = _environment()
    reference = subprocess.run(
        [str(MNCS), "validate", str(source)],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        check=False,
        timeout=30,
    )
    expected = json.loads(reference.stdout)
    assert isinstance(expected, list)

    def reject_host_tree(_stdout: bytes):
        raise AssertionError("raw compiler stdout reached the Python JSON tree parser")

    monkeypatch.setattr(mncs_test, "parse_json_output", reject_host_tree)
    test = {
        "id": "native-projection-compile-fail",
        "entry": "invalid_return",
        "kind": "compile-fail",
        "diagnostic_codes": ["MNE"],
        "timeout_seconds": 30,
    }
    with mncs_test.ArtifactStore(
        tmp_path / "artifacts",
        mncs=str(MNCS),
        cwd=ROOT,
        environment=environment,
    ) as artifacts:
        result = mncs_test.compile_entry(
            test=test,
            source_path=source,
            source_text=source.read_text(encoding="utf-8"),
            mncs=str(MNCS),
            cwd=ROOT,
            environment=environment,
            default_timeout=30,
            artifacts=artifacts,
            artifact_key="native-diagnostic-projection",
        )

    assert result["status"] == "expected_failure"
    assert result["compile_verdict"] == "expected_failure"
    marker = result["diagnostics"]
    fragments = result["_mncs_raw_json_fragments"]
    assert isinstance(marker, str)
    fragment = next(raw for selected_marker, raw in fragments if selected_marker == marker)
    assert json.loads(fragment) == expected


def test_compile_entry_carries_native_observed_codes_as_json_fragment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = b'{"valid":false,"errors":[{"code":"MNE\\u0031"}]}'
    process = {
        "stdout": document,
        "stderr": b"",
        "returncode": 2,
        "timed_out": False,
        "transport_error": None,
        "stdout_artifact": {"name": "stdout"},
        "stderr_artifact": {"name": "stderr"},
        "command_artifact": {"name": "command"},
    }
    monkeypatch.setattr(mncs_test, "run_process", lambda *args, **kwargs: process)

    result = mncs_test.compile_entry(
        test={
            "id": "native-diagnostic-code-json",
            "entry": "invalid_return",
            "kind": "diagnostic",
            "diagnostic_codes": ["MNE9"],
        },
        source_path=ROOT / "tests/fixtures/compile_fail.mncs",
        source_text="",
        mncs=str(MNCS),
        cwd=ROOT,
        environment=_environment(),
        default_timeout=30,
        artifacts=object(),
        artifact_key="native-diagnostic-code-json",
    )

    assert result["compile_verdict"] == "diagnostic_mismatch"
    observed_marker = result["failure"]["observed_codes"]
    fragments = result["_mncs_raw_json_fragments"]
    observed_fragment = next(
        raw for marker, raw in fragments if marker == observed_marker
    )
    assert observed_fragment == b'["MNE1"]'
    payload, digest = mncs_test._public_result_json_payload_with_raw_fragments(
        {"failure": result["failure"]},
        [(observed_marker, observed_fragment)],
        mncs=str(MNCS),
        cwd=ROOT,
        environment=_environment(),
    )
    expected_value = {
        "failure": {
            "class": "diagnostic_mismatch",
            "expected_codes": ["MNE9"],
            "message": "compiler diagnostics did not match the manifest",
            "observed_codes": ["MNE1"],
        },
    }
    expected = mncs_test.json_bytes(expected_value)
    assert payload == expected
    assert digest == mncs_test.sha256_bytes(expected)


def test_raw_native_diagnostic_fragment_keeps_canonical_public_json_bytes() -> None:
    fragment = b'[{"z":{"b":2,"a":1},"message":"\xce\xbb","a":-0.0}]'
    marker = mncs_test._native_json_fragment_marker(fragment, 0)
    value = {
        "diagnostics": marker,
        "metadata": {"z": 1, "a": 2},
        "status": "failed",
    }

    payload, digest = mncs_test._public_result_json_payload_with_raw_fragments(
        value,
        [(marker, fragment)],
        mncs=str(MNCS),
        cwd=ROOT,
        environment=_environment(),
    )

    expected_value = {
        "diagnostics": json.loads(fragment),
        "metadata": {"a": 2, "z": 1},
        "status": "failed",
    }
    expected = mncs_test.json_bytes(expected_value)
    assert payload == expected
    assert digest == mncs_test.sha256_bytes(expected)


def test_compile_entry_falls_back_atomically_when_native_span_declines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    diagnostic = {
        "message": "bounded compatibility value",
        "span": {"start": 2},
        "expected": ["integer", "float"],
    }
    document = json.dumps([diagnostic], separators=(",", ":")).encode()
    process = {
        "stdout": document,
        "stderr": b"",
        "returncode": 2,
        "timed_out": False,
        "transport_error": None,
        "stdout_artifact": {"name": "stdout"},
        "stderr_artifact": {"name": "stderr"},
        "command_artifact": {"name": "command"},
    }
    projection = {
        "supported": True,
        "projection_supported": False,
        "root_is_object": False,
        "valid_field_present": False,
        "valid_field_is_true": False,
        "diagnostics_json_present": False,
        "diagnostics_json_start": 0,
        "diagnostics_json_length": 0,
        "diagnostic_count": 0,
        "verdict": "expected_failure",
        "outcome": {"status": "expected_failure", "verdict": "PASS",
                    "message": "", "expected_failure": True,
                    "include_codes": False, "include_diagnostics": False},
    }
    monkeypatch.setattr(mncs_test, "run_process", lambda *args, **kwargs: process)
    monkeypatch.setattr(
        mncs_test,
        "native_compile_diagnostic_document_result",
        lambda *args, **kwargs: projection,
    )

    result = mncs_test.compile_entry(
        test={
            "id": "native-token-bound-compatibility",
            "entry": "invalid_return",
            "kind": "compile-fail",
            "diagnostic_codes": ["MNE"],
        },
        source_path=ROOT / "tests/fixtures/compile_fail.mncs",
        source_text="",
        mncs=str(MNCS),
        cwd=ROOT,
        environment=_environment(),
        default_timeout=30,
        artifacts=object(),
        artifact_key="native-token-bound-compatibility",
    )

    assert result["status"] == "expected_failure"
    assert result["diagnostics"] == [diagnostic]


def test_compile_entry_fallback_preserves_unsupported_diagnostic_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    diagnostic = {
        "code": "MNE045",
        "stage": "elaboration",
        "severity": "error",
        "message": "extended diagnostic",
        "span": {"start": 1, "end": 4, "line": 2, "column": 1},
        "expected": ["integer", "float"],
        "found": {"kind": "record", "value": 3.5},
        "related": [{"message": "see declaration", "span": {"start": 8}}],
    }
    document = json.dumps([diagnostic], ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    process = {
        "stdout": document,
        "stderr": b"",
        "returncode": 2,
        "timed_out": False,
        "transport_error": None,
        "stdout_artifact": {"name": "stdout"},
        "stderr_artifact": {"name": "stderr"},
        "command_artifact": {"name": "command"},
    }
    declined = {
        "supported": True,
        "projection_supported": False,
        "verdict": "expected_failure",
        "outcome": {"status": "expected_failure", "verdict": "PASS",
                    "message": "", "expected_failure": True,
                    "include_codes": False, "include_diagnostics": False},
    }
    monkeypatch.setattr(mncs_test, "run_process", lambda *args, **kwargs: process)
    monkeypatch.setattr(
        mncs_test,
        "native_compile_diagnostic_document_result",
        lambda *args, **kwargs: declined,
    )

    result = mncs_test.compile_entry(
        test={
            "id": "native-projection-compatibility",
            "entry": "invalid_return",
            "kind": "compile-fail",
            "diagnostic_codes": ["MNE"],
        },
        source_path=ROOT / "tests/fixtures/compile_fail.mncs",
        source_text="",
        mncs=str(MNCS),
        cwd=ROOT,
        environment=_environment(),
        default_timeout=30,
        artifacts=object(),
        artifact_key="native-diagnostic-compatibility",
    )

    assert result["status"] == "expected_failure"
    assert result["compile_verdict"] == "expected_failure"
    assert result["diagnostics"] == json.loads(document)
