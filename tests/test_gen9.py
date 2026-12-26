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
        for item in [*document["cases"], *document["folds"], document]:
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
            path.write_text(header+"".join(body.replace("INDEX", str(i)) for i in range(17)))
            doc = self.invoke(0, path)
            self.assertEqual(len(doc["cases"]), 17)
            self.assertEqual(len(doc["folds"]), 1)
            path.write_text(header+body.replace("1, 1", "1, 0"))
            self.invoke(1, path)
            path.write_text(header+"// "+body)
            self.invoke(3, path)
            path.write_text(header+"test wrong() -> (r: u64) {return 1;}")
            self.invoke(3, path)
