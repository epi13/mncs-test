from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
LANGUAGE = Path(os.environ.get("MNCS_LANGUAGE_REPO", REPO.parent / "mncs-language"))
STDLIB = Path(os.environ.get("MNCS_STDLIB_ROOT", REPO.parent / "mncs-stdlib"))
COMMONS = Path(os.environ.get("MNCS_COMMONS_REPO", REPO.parent / "MNCS-Commons"))
MNCS = os.environ.get("MNCS", str(LANGUAGE / "target" / "release" / "mncs"))

sys.path.insert(0, str(REPO / "tools"))
from mncs_test import minimal_result  # noqa: E402
from mncs_test_native import run_runner_policy  # noqa: E402


def runner_environment() -> dict[str, str]:
    environment = dict(os.environ)
    roots = [
        REPO / "native",
        STDLIB / "library",
        COMMONS / "src" / "mncs_commons" / "mesh" / "mncs",
    ]
    environment["MNCS_LIBRARY_PATH"] = os.pathsep.join(
        str(path.resolve()) for path in roots if path.is_dir()
    )
    return environment


class NativeRunnerPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not Path(MNCS).is_file():
            raise unittest.SkipTest(f"selected MNCS toolchain is unavailable: {MNCS}")
        cls.environment = runner_environment()

    def test_policy_transport(self) -> None:
        # Only the adapter round-trip belongs here. The full matrix runs
        # directly against the native policy in tests/runner_policy.mncs.
        self.assertEqual(run_runner_policy(
            mncs=MNCS, cwd=REPO, environment=self.environment,
            failure_class="assertion", classification=None, allow_unsupported=False,
        ), ("test_failure", 1))

    def test_early_cli_failures_keep_the_bootstrap_exit_boundary(self) -> None:
        invalid = minimal_result(
            classification="invalid_invocation",
            message="invalid manifest",
            cwd=REPO,
        )
        infrastructure = minimal_result(
            classification="infrastructure_failure",
            message="native policy could not start",
            cwd=REPO,
        )
        self.assertEqual(invalid["exit_code"], 2)
        self.assertEqual(infrastructure["exit_code"], 3)


if __name__ == "__main__":
    unittest.main()
