from __future__ import annotations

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
from mncs_test_native import (  # noqa: E402
    EXECUTION_ADJUDICATION_REQUEST_SCHEMA,
    EXECUTION_ADJUDICATION_RESULT_SCHEMA,
    NativeTransportError,
    main as native_application_main,
    run_execution_adjudication,
    run_native_app,
)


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


def test_execution_transport_round_trip(tmp_path: Path) -> None:
    # The complete decision matrix lives in execution_contracts.mncs.
    observation = dict(execution_status="returned", expected_status="", suite=False,
                       native_result_present=True, native_verdict="PASS", native_failure_class="none")
    outcomes = run_execution_adjudication(
        [observation], mncs=str(MNCS), cwd=tmp_path, environment=_environment()
    )
    assert [result["decision"] for result in outcomes] == ["success"]


def test_empty_batch_is_a_real_native_result(tmp_path: Path) -> None:
    assert run_execution_adjudication(
        [],
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    ) == []


def test_adjudicator_rejects_inconsistent_case_count(tmp_path: Path) -> None:
    with pytest.raises(NativeTransportError, match="failed"):
        run_native_app(
            "test-execution-adjudication.json",
            {
                "schema_version": EXECUTION_ADJUDICATION_REQUEST_SCHEMA,
                "case_count": 1,
                "cases": [],
            },
            request_schema=EXECUTION_ADJUDICATION_REQUEST_SCHEMA,
            result_schema=EXECUTION_ADJUDICATION_RESULT_SCHEMA,
            mncs=str(MNCS),
            cwd=tmp_path,
            environment=_environment(),
        )


def test_adapter_bounds_batches_before_invoking_the_toolchain(tmp_path: Path) -> None:
    with pytest.raises(NativeTransportError, match="at most 256"):
        run_execution_adjudication(
            [{}] * 257,
            mncs=str(MNCS),
            cwd=tmp_path,
            environment=_environment(),
        )


@pytest.mark.parametrize("field", ["request", "result"])
def test_native_application_cli_rejects_symbolic_link_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    field: str,
) -> None:
    outside = tmp_path.parent / f"{field}-outside.json"
    outside.write_text("{}\n", encoding="utf-8")
    link = tmp_path / f"{field}.json"
    link.symlink_to(outside)
    request = tmp_path / "safe-request.json"
    request.write_text("{}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = native_application_main([
        "--descriptor", "obligation-selection.json",
        "--request", link.name if field == "request" else request.name,
        "--result", link.name if field == "result" else "safe-result.json",
        "--request-schema", "mncs.test-obligation-selection-request/1",
        "--result-schema", "mncs.test-obligation-selection/1",
    ])

    assert result == 3
    assert "symbolic link" in capsys.readouterr().err
