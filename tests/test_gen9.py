"""Integration controls for the native declaration and summary contracts."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMPILER = Path(os.environ.get("MNCS_COMPILER_CHECKOUT", ROOT.parent / "mncs-compiler"))
VM = Path(os.environ.get("MNCS_VM", ROOT.parent / "mncs-vm/target/release/mncs-vm"))


@unittest.skipUnless((COMPILER/".build/gen9/stage3.elf").is_file() and VM.is_file(),
                     "Gen 9 and release VM required")
class TestGen9(unittest.TestCase):
    def invoke(self, expected, *paths):
        result = subprocess.run([ROOT/"bin/mncs-test", "gen9", *paths], capture_output=True,
                                env=dict(os.environ, MNCS="/absent", MNCS_COMPILER_PROBE="/absent"),
                                timeout=240)
        self.assertEqual(result.returncode, expected, result.stderr[-512:])
        if expected == 3:
            self.assertFalse(result.stdout)
            return
        document = json.loads(result.stdout)
        for item in [*document["plans"], *document["cases"], *document["folds"], document]:
            self.assertEqual(item["build"]["artifact_id"], item["execution"]["record"]["artifact_id"])
        fields = dict(document["execution"]["record"]["returned"][0]["Record"]["fields"])
        self.assertEqual(fields["verdict_code"]["Integer"]["value"], expected)
        return document

    def test_cross_module(self):
        doc = self.invoke(0, ROOT/"tests/self_suite.mncs", ROOT/"tests/provider_cross_module.mncs")
        self.assertEqual(len(doc["cases"]), 8)
        self.assertEqual(doc["cases"][-1]["declaration"]["name"], "separate_module_identity")

    def test_discovery_batch_failure_and_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"late.mncs"
            header = "mncs 0.18; module examples.late; use mncs.test.assertions;\n"
            body = "test late_INDEX() -> (r: TestResult) {return from_assertion(equals_i64(1, 1, 7));}\n"
            # An entire helper-only page must not hide the tests that follow.
            helpers = "".join(f"fn h{i}() -> (r: u64) {{return 0;}}\n" for i in range(256))
            path.write_text(header+helpers+"".join(body.replace("INDEX", str(i)) for i in range(17)))
            doc = self.invoke(0, path)
            self.assertEqual([p["offset"] for p in doc["plans"]], [0, 256])
            self.assertEqual([c["declaration"]["name"] for c in doc["cases"]],
                             [f"late_{i}" for i in range(17)])
            self.assertEqual(len(doc["folds"]), 1)
            path.write_text(header+body.replace("1, 1", "1, 0"))
            self.invoke(1, path)
            path.write_text(header+"// "+body)
            self.invoke(3, path)
            path.write_text(header+"test wrong() -> (r: u64) {return 1;}")
            self.invoke(3, path)

    def test_step_budget_exhaustion_preserves_vm_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"bounded.mncs"
            path.write_text("""mncs 0.18;
module examples.bounded;
use mncs.test.assertions;
fn inner(seed: u64) -> (r: u64) {
    iterate i up_to 256 carrying count: u64 = seed {
        next count = count +% 1;
    }
    return count;
}
fn total() -> (r: u64) {
    iterate i up_to 256 carrying count: u64 = 0 {
        next count = inner(count);
    }
    return count;
}
test bounded() -> (r: TestResult) {
    return from_assertion(equals_i64(65536, total() as i64, 7));
}
""")
            command = [ROOT/"bin/mncs-test", "gen9", path]
            env = dict(os.environ, MNCS="/absent", MNCS_COMPILER_PROBE="/absent")
            exhausted = subprocess.run(command, capture_output=True, env=env, timeout=240)
            self.assertEqual(exhausted.returncode, 3, exhausted.stderr[-512:])
            self.assertFalse(exhausted.stdout)
            self.assertTrue(exhausted.stderr.startswith(b"{"), exhausted.stderr)
            diagnostic = json.loads(exhausted.stderr)
            self.assertEqual(diagnostic["schema_version"], "mncs.test-gen9.execution-diagnostic/1")
            self.assertEqual(diagnostic["outcome"], {"kind": "budget_exhausted", "dimension": "steps"})
            self.assertEqual(diagnostic["requested_step_budget"], 200_000)
            self.assertEqual(diagnostic["usage"]["steps"], 200_001)
            self.assertIn({"dimension": "steps", "limit": 200_000}, diagnostic["resource_limits"])
            self.assertNotIn("verdict", diagnostic)

            successful = self.invoke(0, path, "--step-budget", "1000000")
            case = successful["cases"][0]
            self.assertEqual(case["build"]["artifact_id"], diagnostic["artifact_identity"])
            self.assertEqual(case["build"]["test_binding"], diagnostic["test_binding"])
            self.assertGreater(case["execution"]["record"]["usage"]["steps"], 200_000)
            self.assertIn({"dimension": "steps", "limit": 1_000_000},
                          case["execution"]["record"]["resource_limits"])

    def test_step_budget_rejects_out_of_range_values(self):
        for budget in ("0", "-1", "1000001", "unbounded"):
            with self.subTest(budget=budget):
                result = subprocess.run([ROOT/"bin/mncs-test", "gen9", "--step-budget", budget],
                                        capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)
                self.assertIn(b"step budget must be", result.stderr)
