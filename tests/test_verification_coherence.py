from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = Path(os.environ.get("MNCS_WORKSPACE_ROOT", next(
    (candidate for candidate in (ROOT.parent, *ROOT.parents) if (candidate / "mncs-language").is_dir()),
    ROOT.parent,
)))
sys.path.insert(0, str(ROOT / "tools"))

from mncs_test import (
    ManifestError,
    evaluate_verification_coherence,
)

LANGUAGE_ROOT = Path(os.environ.get("MNCS_LANGUAGE_REPO", WORKSPACE_ROOT / "mncs-language"))
COMMONS_ROOT = Path(os.environ.get("MNCS_COMMONS_REPO", WORKSPACE_ROOT / "MNCS-Commons"))
MNCS = Path(os.environ.get("MNCS_BINARY", os.environ.get("MNCS", LANGUAGE_ROOT / "target/debug/mncs")))


def _stdlib_library() -> Path:
    """Standard-library tree: explicit root, else family sibling, else legacy."""
    explicit = os.environ.get("MNCS_STDLIB_ROOT")
    if explicit:
        return Path(explicit) / "library"
    sibling = ROOT.parent / "mncs-stdlib"
    if (sibling / "stdlib-manifest.json").is_file():
        return sibling / "library"
    return LANGUAGE_ROOT / "library"


STDLIB_LIBRARY = _stdlib_library()

def compiler_environment() -> dict[str, str]:
    environment = dict(os.environ)
    environment["MNCS_LIBRARY_PATH"] = ":".join(
        [
            str(STDLIB_LIBRARY),
            str(COMMONS_ROOT / "src/mncs_commons/mesh/mncs"),
            str(ROOT / "native"),
            str(ROOT),
        ]
    )
    return environment


def test_adapter_rejects_bad_schema() -> None:
    with pytest.raises(ManifestError):
        evaluate_verification_coherence(
            {"schema_version": "wrong", "obligations": []},
            mncs=str(MNCS),
            cwd=ROOT,
            environment=compiler_environment(),
        )
