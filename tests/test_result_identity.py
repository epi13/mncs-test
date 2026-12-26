from __future__ import annotations

import hashlib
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


def _native_environment() -> dict[str, str]:
    environment = dict(os.environ)
    explicit = environment.get("MNCS_STDLIB_ROOT")
    stdlib = Path(explicit) / "library" if explicit else WORKSPACE_ROOT / "mncs-stdlib/library"
    if not stdlib.is_dir():
        stdlib = LANGUAGE_ROOT / "library"
    environment["MNCS_LIBRARY_PATH"] = os.pathsep.join(
        (str(stdlib), str(ROOT / "native"))
    )
    return environment


def _batch(tmp_path: Path, payloads: list[bytes]) -> list[str]:
    paths = []
    for index, payload in enumerate(payloads):
        path = tmp_path / f"payload-{index}"
        path.write_bytes(payload)
        paths.append(path)
    return mncs_test._artifact_digests(
        paths, mncs=str(MNCS), cwd=tmp_path, environment=_native_environment()
    )


def test_native_result_identity_hash_matches_independent_sha256(tmp_path: Path) -> None:
    payloads = [
        b"",
        b"a",
        b"a" * 55,
        b"a" * 56,
        b"a" * 63,
        b"a" * 64,
        b"a" * 65,
        b"a" * 119,
        b"a" * 120,
        b"a" * 127,
        b"a" * 128,
        bytes(range(256)) * 4,
        mncs_test.compact_json(
            {
                "control": "\b\t\n\f\r\u0000",
                "unicode": "Lúna 東京",
                "quote": '" and backslash \\',
            }
        ).encode("utf-8"),
        bytes((index * 37 + 11) % 256 for index in range(4097)),
    ]
    actual = _batch(tmp_path, payloads)
    assert actual == [hashlib.sha256(payload).hexdigest() for payload in payloads]


def test_many_native_result_identity_hashes_split_by_payload_and_step_bounds(
    tmp_path: Path,
) -> None:
    payloads = [f"lineage-{index}".encode() for index in range(17)]
    payloads.extend(bytes((index + 1,)) * 1600 for index in range(9))
    payloads.extend(bytes([index]) for index in range(231))
    actual = _batch(tmp_path, payloads)
    assert len(actual) == 257
    assert actual == [hashlib.sha256(payload).hexdigest() for payload in payloads]


def test_many_result_identity_hashes_preserve_order_across_large_file(tmp_path: Path) -> None:
    payloads = [b"before", b"x" * 65537, b"after"]
    assert _batch(tmp_path, payloads) == [hashlib.sha256(payload).hexdigest() for payload in payloads]


@pytest.mark.parametrize("size", [65537, 20_000], ids=["former-byte-limit", "former-step-limit"])
def test_over_bound_result_identity_matches_independent_hash(tmp_path: Path, size: int) -> None:
    payload = b"x" * size
    with mncs_test.ArtifactStore(
        tmp_path / "artifacts", mncs=str(MNCS), cwd=tmp_path, environment=_native_environment()
    ) as store:
        assert store.digest_payload(payload) == hashlib.sha256(payload).hexdigest()
