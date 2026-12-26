from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from unittest import mock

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


@pytest.mark.skipif(not MNCS.is_file(), reason="a built MNCS compiler is required")
def test_artifact_store_hashes_bounded_payloads_with_native_sha256(
    tmp_path: Path,
) -> None:
    artifact_root = tmp_path / "artifacts"
    store = mncs_test.ArtifactStore(
        artifact_root,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_native_environment(),
    )
    written_payload = b'{"kind":"execution-output","value":17}'
    existing_payload = b"compiler-created" * 127
    existing_path = artifact_root / "compiler" / "artifact.json"
    existing_path.parent.mkdir(parents=True)
    existing_path.write_bytes(existing_payload)

    with (
        mock.patch.object(
            mncs_test, "_artifact_digests", wraps=mncs_test._artifact_digests
        ) as native_app,
        mock.patch.object(
            mncs_test, "sha256_bytes", wraps=mncs_test.sha256_bytes
        ) as host_digest,
    ):
        written_path = store.write("stdout/result.json", written_payload, "stdout")
        existing_relative = store.record_existing(existing_path, "compiler-output")

    expected = [
        hashlib.sha256(written_payload).hexdigest(),
        hashlib.sha256(existing_payload).hexdigest(),
    ]
    assert written_path == "stdout/result.json"
    assert existing_relative == "compiler/artifact.json"
    assert (artifact_root / written_path).read_bytes() == written_payload
    assert [item["sha256"] for item in store.items] == expected
    assert native_app.call_count == 2
    assert native_app.call_args_list[0].kwargs["payload"] == written_payload
    assert native_app.call_args_list[1].args[0] == [existing_path]
    assert host_digest.call_count == 0


@pytest.mark.skipif(not MNCS.is_file(), reason="a built MNCS compiler is required")
def test_artifact_store_hashes_former_native_stream_limit(tmp_path: Path) -> None:
    with _store(tmp_path) as store:
        for factor, offset in [(19, 7), (23, 11)]:
            payload = bytes((i * factor + offset) % 256 for i in range(65536))
            _check_both(store, tmp_path, payload)


def _store(tmp_path: Path) -> mncs_test.ArtifactStore:
    return mncs_test.ArtifactStore(
        tmp_path / "artifacts", mncs=str(MNCS), cwd=tmp_path, environment=_native_environment()
    )


def _check_both(store, tmp_path, payload):
    path = tmp_path / "existing.bin"
    path.write_bytes(payload)
    expected = hashlib.sha256(payload).hexdigest()
    with (
        mock.patch.object(mncs_test, "sha256_bytes", side_effect=AssertionError("host payload hash")),
        mock.patch.object(mncs_test, "sha256_file", side_effect=AssertionError("host file hash")),
    ):
        assert store.digest_payload(payload) == expected
        assert store.digest_file_with_method(path) == (expected, {"implementation": "mncs-application"})
    assert path.read_bytes() == payload


def test_artifact_store_hashes_large_payloads_and_rejects_closed_store(tmp_path: Path) -> None:
    with _store(tmp_path) as store:
        for i, data in enumerate([b"first", b"second", b"third"]):
            store.write(f"stdout/{i}.bin", data, "stdout")
        payload = bytes((i * 37 + 5) % 256 for i in range(2 * 1024 * 1024))
        _check_both(store, tmp_path, payload)
        data = bytes((i * 41 + 13) % 256 for i in range(384 * 1024 + 17))
        path = store.root / "compiler.bin"
        path.write_bytes(data)
        store.record_existing(path, "compiler-output")
        assert store.items[-1]["sha256"] == hashlib.sha256(data).hexdigest()
        with pytest.raises(mncs_test.AdapterError):
            store.digest_file(tmp_path / "missing")
        with mock.patch.object(mncs_test.subprocess, "run", return_value=mock.Mock(
            returncode=0, stdout=b'{"schema_version":"mncs.test.artifact-identity/1","digests":[]}'
        )), pytest.raises(mncs_test.AdapterError, match="digest batch"):
            store.digest_payload(data)
    with pytest.raises(mncs_test.AdapterError, match="closed"):
        store.digest_file(path)


@pytest.mark.skipif(not MNCS.is_file(), reason="a built MNCS compiler is required")
def test_manifest_provenance_hashes_bounded_sources_with_mncs(
    tmp_path: Path,
) -> None:
    compiler = tmp_path / "mncs-fixture"
    compiler.write_text(
        "#!/bin/sh\nprintf 'mncs-test-fixture 1\\n'\n",
        encoding="utf-8",
    )
    compiler.chmod(0o755)
    source = tmp_path / "sample.mncs"
    source_bytes = b"module sample;\n"
    source_bytes += b" " * (1024 * 1024 + 17 - len(source_bytes))
    source.write_bytes(source_bytes)
    manifest_path = tmp_path / "sample.json"
    manifest_path.write_text('{"profile":"mncs 0.18"}\n', encoding="utf-8")
    library = tmp_path / "library"
    library.mkdir()
    nested_library = library / "a"
    nested_library.mkdir()
    root_library_source = library / "z-root.mncs"
    root_library_bytes = b"module root;\n"
    root_library_source.write_bytes(root_library_bytes)
    library_source = nested_library / "inside-東京.mncs"
    library_bytes = b"module shared;\n"
    library_source.write_bytes(library_bytes)

    store = mncs_test.ArtifactStore(
        tmp_path / "artifacts",
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_native_environment(),
    )
    with store:
        with (
            mock.patch.object(store, "_digests", wraps=store._digests) as native_file_hash,
            mock.patch.object(
                mncs_test, "sha256_file", wraps=mncs_test.sha256_file
            ) as host_file_digest,
            mock.patch.object(
                mncs_test, "sha256_bytes", wraps=mncs_test.sha256_bytes
            ) as host_payload_digest,
            mock.patch.object(
                mncs_test, "run_native_app", wraps=mncs_test.run_native_app
            ) as native_app,
            mock.patch.object(
                mncs_test, "native_runner_policy", return_value=("success", 0)
            ),
            mock.patch.object(
                mncs_test, "build_run_identity_sha256", return_value="a" * 64
            ),
        ):
            result = mncs_test.make_result(
                manifest={
                    "manifest_path": str(manifest_path),
                    "source_path": str(source),
                    "profile": "mncs 0.18",
                    "name": "native-provenance-fixture",
                    "module": "sample",
                    "suite": None,
                    "tests": [],
                    "timeout_seconds": 30,
                },
                source_text=source.read_text(encoding="utf-8"),
                mncs=str(compiler),
                cwd=tmp_path,
                environment=_native_environment(),
                library_paths=[library],
                artifacts=store,
                test_results=[],
                suite_result=None,
                suite_summary={
                    "total": 1,
                    "passed": 1,
                    "failed": 0,
                    "skipped": 0,
                    "unsupported": 0,
                    "assertion_failures": 0,
                    "setup_failures": 0,
                    "compile_failures": 0,
                    "runtime_failures": 0,
                    "timeout_failures": 0,
                    "infrastructure_failures": 0,
                    "assertion_count": 0,
                    "failure_count": 0,
                    "verdict": "PASS",
                },
                test_inventory=None,
                execution=None,
                classification="success",
                failure_class="none",
                message=None,
                failure_details=None,
                allow_unsupported=False,
            )
        provenance = result["provenance"]

        expected = {
            "compiler": hashlib.sha256(compiler.read_bytes()).hexdigest(),
            "runner": hashlib.sha256(Path(mncs_test.__file__).read_bytes()).hexdigest(),
            "source": hashlib.sha256(source.read_bytes()).hexdigest(),
            "manifest": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        }
        root_leaf_digest = hashlib.sha256(root_library_bytes).hexdigest()
        nested_leaf_digest = hashlib.sha256(library_bytes).hexdigest()
        expected_library_material = (
            f"z-root.mncs\0{root_leaf_digest}\n"
            f"a/inside-東京.mncs\0{nested_leaf_digest}\n"
        ).encode("utf-8")
        expected_library = hashlib.sha256(expected_library_material).hexdigest()

        assert provenance["compiler"]["sha256"] == expected["compiler"]
        assert provenance["runner"]["source_sha256"] == expected["runner"]
        assert provenance["source"]["sha256"] == expected["source"]
        assert provenance["manifest"]["sha256"] == expected["manifest"]
        assert provenance["libraries"][0]["sha256"] == expected_library
        assert provenance["libraries"][0]["hashing"] == {
            "algorithm": "sha256-library-tree-records/1",
            "implementation": "mncs.test.library_tree_identity_v1",
            "entries": 2,
            "leaf_hashing": {
                "algorithm": "sha256-file/1",
                "native_implementation": "mncs.test.artifact_identity",
                "native_entries": 2,
                "native_bytes": len(root_library_bytes) + len(library_bytes),
                "native_transport_counts": {"mncs-application": 2},
                "host_entries": 0,
                "host_bytes": 0,
                "host_fallback_reasons": {},
            },
        }
        tree_calls = [
            call for call in native_app.call_args_list
            if call.args[0] == "test-library-tree-identity.json"
        ]
        assert len(tree_calls) == 1
        assert native_file_hash.call_count == 1
        assert native_file_hash.call_args.args[0] == [Path(mncs_test.__file__), source, manifest_path, compiler]
        assert host_file_digest.call_count == 0
        assert host_payload_digest.call_count == 0


def test_library_tree_identity_refuses_overflow_before_hashing(tmp_path: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    for index in range(mncs_test.LIBRARY_TREE_IDENTITY_MAX_ENTRIES + 1):
        (library / str(index)).touch()
    with mock.patch.object(mncs_test, "_artifact_digests") as grants:
        with pytest.raises(mncs_test.NativeInputBoundError) as exc:
            mncs_test._hash_tree_with_method(library)
        assert exc.value.reason == "library_tree_entry_count"
        grants.assert_not_called()


@pytest.mark.skipif(not MNCS.is_file(), reason="a built MNCS compiler is required")
def test_library_tree_identity_sorts_exact_bound_unsorted_paths_in_mncs(
    tmp_path: Path,
) -> None:
    library = tmp_path / "library"
    library.mkdir()
    paths = [f"{index:03}" for index in range(
        mncs_test.LIBRARY_TREE_IDENTITY_MAX_ENTRIES
    )]
    paths[0] = "a"
    paths[1] = "a-child"
    paths[64] = "inside-東京"
    paths.reverse()
    contents = {
        path: f"module leaf_{index};\n".encode("utf-8")
        for index, path in enumerate(paths)
    }
    for path, payload in contents.items():
        (library / path).write_bytes(payload)

    expected_entries = [
        (path, hashlib.sha256(contents[path]).hexdigest())
        for path in sorted(paths)
    ]
    expected_material = "".join(
        f"{path}\0{leaf_digest}\n" for path, leaf_digest in expected_entries
    ).encode("utf-8")
    walk_rows = [(str(library), [], list(paths))]

    with mock.patch.object(
        mncs_test.os, "walk", return_value=iter(walk_rows)
    ), mock.patch.object(
        mncs_test, "run_native_app", wraps=mncs_test.run_native_app
    ) as native_app:
        digest, hashing = mncs_test._hash_tree_with_method(
            library,
            mncs=str(MNCS),
            cwd=tmp_path,
            environment=_native_environment(),
        )

    assert digest == hashlib.sha256(expected_material).hexdigest()
    assert hashing["implementation"] == "mncs.test.library_tree_identity_v1"
    assert hashing["entries"] == mncs_test.LIBRARY_TREE_IDENTITY_MAX_ENTRIES
    assert native_app.call_count == 1
    request = native_app.call_args.args[1]
    submitted_paths = [
        entry["path"]
        for entry in request["entries"]
    ]
    assert submitted_paths == paths
    assert submitted_paths != sorted(submitted_paths)
    submitted_digests = [
        b"".join(
            word.to_bytes(8, "little")
            for word in entry["leaf_sha256_words"]
        ).hex()
        for entry in request["entries"]
    ]
    assert submitted_digests == [
        hashlib.sha256(contents[path]).hexdigest() for path in paths
    ]
    legacy_request = {
        **request,
        "entries": [
            {
                "path": entry["path"],
                "leaf_sha256": list(
                    b"".join(
                        word.to_bytes(8, "little")
                        for word in entry["leaf_sha256_words"]
                    ).hex().encode("ascii")
                ),
            }
            for entry in request["entries"]
        ],
    }
    assert len(json.dumps(request).encode("utf-8")) * 2 < len(
        json.dumps(legacy_request).encode("utf-8")
    )


@pytest.mark.skipif(not MNCS.is_file(), reason="a built MNCS compiler is required")
def test_library_tree_identity_hashes_empty_tree_natively(tmp_path: Path) -> None:
    library = tmp_path / "empty-library"
    library.mkdir()

    digest, hashing = mncs_test._hash_tree_with_method(
        library,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_native_environment(),
    )

    assert digest == hashlib.sha256(b"").hexdigest()
    assert hashing["implementation"] == "mncs.test.library_tree_identity_v1"
    assert hashing["entries"] == 0


def test_artifact_store_needs_no_session_warmup(tmp_path: Path) -> None:
    with _store(tmp_path) as store:
        _check_both(store, tmp_path, b"x" * 65537)


def test_artifact_store_above_former_native_file_bound(tmp_path: Path) -> None:
    with _store(tmp_path) as store:
        _check_both(store, tmp_path, b"y" * (2 * 1024 * 1024 + 1))


def test_artifact_store_after_warmup_uses_the_same_grants(tmp_path: Path) -> None:
    with _store(tmp_path) as store:
        for word in (b"first", b"second", b"third"):
            store.digest_payload(word)
        _check_both(store, tmp_path, bytes(range(256)) * 8192)


@pytest.mark.skipif(not MNCS.is_file(), reason="a built MNCS compiler is required")
def test_library_tree_identity_hashes_real_test_and_stdlib_roots_natively(
    tmp_path: Path,
) -> None:
    library_roots = [
        ROOT / "native",
        WORKSPACE_ROOT / "mncs-stdlib/library",
    ]
    store = mncs_test.ArtifactStore(
        tmp_path / "artifacts",
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_native_environment(),
    )

    def host_tree_digest(path: Path) -> tuple[str, int, int]:
        material: list[str] = []
        total_bytes = 0
        for root, directories, files in os.walk(path, followlinks=False):
            directories.sort()
            files.sort()
            root_path = Path(root)
            for name in files:
                item = root_path / name
                relative = item.relative_to(path).as_posix()
                payload = item.read_bytes()
                total_bytes += len(payload)
                material.append(
                    f"{relative}\0{hashlib.sha256(payload).hexdigest()}\n"
                )
        return hashlib.sha256("".join(material).encode()).hexdigest(), len(material), total_bytes

    with store, mock.patch.object(mncs_test, "sha256_file", side_effect=AssertionError("host leaf")):
        for path in library_roots:
            expected, count, size = host_tree_digest(path)
            actual, method = mncs_test._hash_tree_with_method(
                path, mncs=str(MNCS), cwd=tmp_path, environment=_native_environment(), artifacts=store
            )
            assert actual == expected
            assert method["entries"] == count
            assert method["leaf_hashing"] == {
                "algorithm": "sha256-file/1",
                "native_implementation": "mncs.test.artifact_identity",
                "native_entries": count, "native_bytes": size,
                "native_transport_counts": {"mncs-application": count},
                "host_entries": 0, "host_bytes": 0, "host_fallback_reasons": {},
            }


def test_artifact_store_crosses_old_64_kib_boundary(tmp_path: Path) -> None:
    with _store(tmp_path) as store:
        for n in (65535, 65536, 65537):
            _check_both(store, tmp_path, b"z" * n)


def test_artifact_store_keeps_large_files_native_after_warmup(tmp_path: Path) -> None:
    with _store(tmp_path) as store:
        for n in range(3):
            store.digest_payload(bytes([n]))
        _check_both(store, tmp_path, b"large" * 500000)


def test_artifact_store_requires_a_complete_native_context(tmp_path: Path) -> None:
    with pytest.raises(mncs_test.AdapterError, match="requires MNCS, cwd, and environment"):
        mncs_test.ArtifactStore(tmp_path / "artifacts", mncs=str(MNCS))
