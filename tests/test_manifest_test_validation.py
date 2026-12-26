from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock


REPO = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = next(
    (candidate for candidate in (REPO.parent, *REPO.parents)
     if (candidate / "mncs-language").is_dir()),
    REPO.parent,
)
MNCS = Path(os.environ.get(
    "MNCS", WORKSPACE_ROOT / "mncs-language" / "target" / "release" / "mncs"
))
STDLIB_ROOT = Path(os.environ.get("MNCS_STDLIB_ROOT", WORKSPACE_ROOT / "mncs-stdlib"))
sys.path.insert(0, str(REPO / "tools"))
import mncs_test  # noqa: E402


LIVE = MNCS.is_file() and os.access(MNCS, os.X_OK)


def native_environment() -> dict[str, str]:
    environment = dict(os.environ)
    roots = [str(STDLIB_ROOT / "library"), str(REPO / "native")]
    inherited = environment.get("MNCS_LIBRARY_PATH", "").split(os.pathsep)
    environment["MNCS_LIBRARY_PATH"] = os.pathsep.join(
        dict.fromkeys(path for path in [*roots, *inherited] if path)
    )
    return environment


def manifest_document(
    source: Path, tests: list[object], host_grant_sets: list[object] | None = None,
) -> dict[str, object]:
    document: dict[str, object] = {
        "schema_version": "mncs.test-manifest/1",
        "name": "native-manifest-validation",
        "source": str(source),
        "module": "fixture.native_manifest_validation",
        "tests": tests,
    }
    if host_grant_sets is not None:
        document["host_grant_sets"] = host_grant_sets
    return document


class NativeManifestTestValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory(prefix="mncs-manifest-native-")
        self.root = Path(self.directory.name)
        self.source = self.root / "source.mncs"
        self.source.write_text("module fixture.native_manifest_validation;\n", encoding="utf-8")
        self.path = self.root / "mncs-test.toml"
        self.environment = native_environment()

    def tearDown(self) -> None:
        self.directory.cleanup()

    def native_validate(self, tests: list[object]) -> dict[str, object]:
        return mncs_test.validate_manifest(
            manifest_document(self.source, tests), self.path,
            mncs=str(MNCS), cwd=REPO, environment=self.environment,
        )

    def native_validate_document(self, document: dict[str, object]) -> dict[str, object]:
        return mncs_test.validate_manifest(
            document, self.path, mncs=str(MNCS), cwd=REPO,
            environment=self.environment,
        )

    @unittest.skipUnless(LIVE, "a built sibling mncs compiler is required")
    def test_manifest_error_transport(self) -> None:
        # The native suite checks the full response. Also pin each CLI diagnostic.
        index = json.loads((REPO / "tests/fixtures/manifest-input/index.json").read_text())
        for case in index["cases"]:
            if "error" not in case:
                continue
            with self.subTest(path=case["path"]):
                raw = json.loads((REPO / case["path"]).read_text())
                document = raw.get("manifest") or manifest_document(self.source, raw["tests"])
                with self.assertRaises(mncs_test.ManifestError) as error:
                    self.native_validate_document(document)
                self.assertEqual(str(error.exception), case["error"])

    @unittest.skipUnless(LIVE, "a built sibling mncs compiler is required")
    def test_native_header_projection_supplies_defaults_and_explicit_values(self) -> None:
        defaults_document = manifest_document(self.source, [])
        host_defaults = mncs_test.validate_manifest(defaults_document, self.path)
        with mock.patch.object(
            mncs_test, "_validate_manifest_header_host",
            side_effect=AssertionError("bounded native header policy should not use the host oracle"),
        ):
            native_defaults = self.native_validate_document(defaults_document)
        for field in ("profile", "step_budget", "timeout_seconds", "library_paths"):
            self.assertEqual(native_defaults[field], host_defaults[field])
        self.assertEqual(native_defaults["profile"], "0.17")
        self.assertEqual(native_defaults["step_budget"], 100000)
        self.assertEqual(native_defaults["timeout_seconds"], 60)

        explicit_document = manifest_document(self.source, [])
        explicit_document.update({
            "profile": "0.18", "step_budget": 12345,
            "timeout_seconds": 9, "libraries": ["."],
        })
        host_explicit = mncs_test.validate_manifest(explicit_document, self.path)
        with mock.patch.object(
            mncs_test, "_validate_manifest_header_host",
            side_effect=AssertionError("bounded native header policy should not use the host oracle"),
        ):
            native_explicit = self.native_validate_document(explicit_document)
        for field in ("profile", "step_budget", "timeout_seconds", "library_paths"):
            self.assertEqual(native_explicit[field], host_explicit[field])

    @unittest.skipUnless(LIVE, "a built sibling mncs compiler is required")
    def test_native_policy_accepts_and_normalizes_supported_rows(self) -> None:
        declarations = json.loads(
            (REPO / "tests/fixtures/manifest-input/declarations.json").read_text()
        )["tests"]
        host = mncs_test.validate_manifest(manifest_document(self.source, declarations), self.path)
        with (
            mock.patch.object(mncs_test, "run_native_app", wraps=mncs_test.run_native_app) as native_app,
            mock.patch.object(
                mncs_test, "_validate_manifest_tests_host",
                side_effect=AssertionError("bounded declaration defaults should come from MNCS"),
            ),
        ):
            native = self.native_validate(declarations)
        self.assertEqual(native["tests"], host["tests"])
        self.assertEqual(native["tests"][1]["tags"], [])
        self.assertEqual(native["tests"][1]["arguments"], [])
        self.assertEqual(native["tests"][2]["kind"], "unit")
        self.assertEqual(native["tests"][2]["diagnostic_codes"], [])
        self.assertEqual(native["tests"][2]["arguments"], declarations[2]["arguments"])
        self.assertTrue(any(call.args[0] == "test-manifest-declarations.json" for call in native_app.call_args_list))

    @unittest.skipUnless(LIVE, "a built sibling mncs compiler is required")
    def test_over_bound_manifest_uses_compatibility_validator(self) -> None:
        declarations = [
            {"id": f"case-{index}", "entry": "run"}
            for index in range(mncs_test.MANIFEST_TEST_VALIDATION_MAX_TESTS + 1)
        ]
        with mock.patch.object(
            mncs_test, "run_native_app", wraps=mncs_test.run_native_app,
        ) as native_app:
            native = self.native_validate(declarations)
        self.assertEqual(len(native["tests"]), len(declarations))
        self.assertTrue(any(
            call.args[0] == "test-manifest-header.json"
            for call in native_app.call_args_list
        ))
        self.assertFalse(any(
            call.args[0] == "test-manifest-declarations.json"
            for call in native_app.call_args_list
        ))

    @unittest.skipUnless(LIVE, "a built sibling mncs compiler is required")
    def test_run_command_uses_native_manifest_policy_before_execution(self) -> None:
        source = self.root / "source.mncs"
        source.write_text("module fixture.native_manifest_validation;\n", encoding="utf-8")
        manifest = self.root / "mncs-test.toml"
        manifest.write_text(
            "schema_version = 'mncs.test-manifest/1'\n"
            "name = 'invalid-native-declaration'\n"
            "source = 'source.mncs'\n"
            "module = 'fixture.native_manifest_validation'\n"
            "[[tests]]\n"
            "id = 'case'\n"
            "entry = 'run'\n"
            "kind = 'invalid-kind'\n",
            encoding="utf-8",
        )
        arguments = mncs_test.parser().parse_args([
            "run", "--manifest", str(manifest), "--mncs", str(MNCS),
            "--result", str(self.root / "result.json"),
            "--artifacts", str(self.root / "artifacts"), "--format", "json",
        ])
        output = StringIO()
        with (
            mock.patch.dict(os.environ, self.environment),
            mock.patch.object(mncs_test, "run_native_app", wraps=mncs_test.run_native_app) as native_app,
            redirect_stdout(output),
        ):
            exit_code = mncs_test.run_manifest(arguments)
        self.assertEqual(exit_code, mncs_test.EXIT_INVALID_INVOCATION)
        self.assertIn("tests[0].kind is unsupported: 'invalid-kind'", output.getvalue())
        self.assertTrue(any(call.args[0] == "test-manifest-declarations.json" for call in native_app.call_args_list))

    @unittest.skipUnless(LIVE, "a built sibling mncs compiler is required")
    def test_native_host_grant_policy_accepts_and_preserves_valid_grants(self) -> None:
        grants = json.loads(
            (REPO / "tests/fixtures/manifest-input/grant-1024.json").read_text()
        )["manifest"]["host_grant_sets"]
        document = manifest_document(self.source, [], grants)
        host = mncs_test.validate_manifest(document, self.path)
        with mock.patch.object(mncs_test, "run_native_app", wraps=mncs_test.run_native_app) as native_app:
            with mock.patch.object(
                mncs_test, "_validate_host_grant_sets_host",
                side_effect=AssertionError("native result should supply normalized grant sets"),
            ):
                native = self.native_validate_document(document)
        self.assertEqual(native["host_grant_sets"], host["host_grant_sets"])
        self.assertTrue(any(call.args[0] == "test-manifest-header.json" for call in native_app.call_args_list))

    @unittest.skipUnless(LIVE, "a built sibling mncs compiler is required")
    def test_over_bound_host_grants_use_compatibility_validator(self) -> None:
        grants = [
            {"test_case_identity": f"case-{index}", "grants": [{"capability": "x"}]}
            for index in range(mncs_test.MANIFEST_HOST_GRANT_VALIDATION_MAX_SETS + 1)
        ]
        document = manifest_document(self.source, [], grants)
        with mock.patch.object(mncs_test, "run_native_app", wraps=mncs_test.run_native_app) as native_app:
            native = self.native_validate_document(document)
        self.assertEqual(len(native["host_grant_sets"]), len(grants))
        self.assertFalse(any(
            call.args[0] == "test-manifest-header.json"
            for call in native_app.call_args_list
        ))

    @unittest.skipUnless(LIVE, "a built sibling mncs compiler is required")
    def test_full_grant_range_uses_native_header(self) -> None:
        grants = [{
            "test_case_identity": "case",
            "grants": [{"capability": "x", "bytes": [255] * 4096},
                       {"capability": "y", "bytes": [1]}],
        }]
        with mock.patch.object(
            mncs_test, "_validate_host_grant_sets_host",
            side_effect=AssertionError("valid byte arrays must stay native"),
        ):
            native = self.native_validate_document(manifest_document(self.source, [], grants))
        self.assertEqual(native["host_grant_sets"][0]["grants"][0]["bytes"], [255] * 4096)


if __name__ == "__main__":
    unittest.main()
