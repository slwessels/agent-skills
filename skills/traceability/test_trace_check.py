import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        shutil.copytree(HERE / "example", self.tmp / "p")
        self.folder = self.tmp / "p/docs/traceability"
        self.tests = self.tmp / "p/tests"
        for made in ("trace.json", "matrix.md"):
            (self.folder / made).unlink(missing_ok=True)

    def run_check(self, *extra):
        return subprocess.run([sys.executable, "-I", str(HERE / "trace_check.py"), str(self.folder), "--tests", str(self.tests), *extra],
                              capture_output=True, text=True)

    def registry(self, change):
        path = self.folder / "registry.json"
        reg = json.loads(path.read_text(encoding="utf-8"))
        change(reg)
        path.write_text(json.dumps(reg), encoding="utf-8")

    def spec(self, text, name="more.spec.ts"):
        (self.tests / name).write_text(text, encoding="utf-8")

    def trace(self):
        return json.loads((self.folder / "trace.json").read_text(encoding="utf-8"))

    def broken(self, words):
        done = self.run_check()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn(words, done.stderr)
        self.assertFalse((self.folder / "trace.json").exists())

    def test_gap_is_reported_and_still_written(self):
        self.registry(lambda r: r.update(skips=[x for x in r["skips"] if x["id"] != "3.1"]))
        done = self.run_check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("capability '3.1'", done.stderr)
        self.assertEqual(self.trace()["requirements"]["REQ-CAT-1"]["state"], "written")

    def test_example_passes_and_check_detects_stale_files(self):
        self.assertEqual(self.run_check().returncode, 0, self.run_check().stderr)
        self.assertEqual(self.run_check("--check").returncode, 0)
        (self.folder / "matrix.md").write_text("old", encoding="utf-8")
        self.assertIn("out of date", self.run_check("--check").stderr)

    def test_without_progress_everything_counts_as_built(self):
        (self.folder.parent / "progress/progress.json").unlink()
        done = self.run_check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("requirement 'REQ-FUL-2': no running test", done.stderr)
        self.assertIn("step 'buyer.track'", done.stderr)

    def test_unknown_tag(self):
        self.spec("test('x @req:REQ-NOPE', async () => {});\n")
        self.broken("names nothing that exists")

    def test_untagged_test(self):
        self.spec("test('x', async () => {});\n")
        self.broken("traces to nothing")

    def test_unknown_capability_and_step(self):
        self.registry(lambda r: r["requirements"][0].update(capability="9.9", steps=["buyer.nope"]))
        self.broken("capability '9.9' does not exist")

    def test_duplicate_requirement(self):
        self.registry(lambda r: r["requirements"].append(dict(r["requirements"][0])))
        self.broken("duplicate id")

    def test_skip_needs_a_reason(self):
        self.registry(lambda r: r["skips"][0].update(reason=" "))
        self.broken("needs exactly")

    def test_fixme_is_not_a_test(self):
        path = self.tests / "buyer.spec.ts"
        path.write_text(path.read_text(encoding="utf-8").replace("test('checks", "test.fixme('checks"), encoding="utf-8")
        done = self.run_check()
        self.assertIn("requirement 'REQ-ORD-1': no running test", done.stderr)
        self.assertEqual(done.returncode, 1)

    def test_comments_strings_describe_tags_and_inner_skip(self):
        self.spec("// test('gone @req:NOPE', () => {});\n"
                  "test.describe('a ) group', { tag: '@cap:4.1' }, () => {\n"
                  "  test('inner', async () => { const r = /\\)'/; test.fixme(); });\n"
                  "  test(\"title with ( bracket\", async () => { const s = \"test('@req:NOPE2')\"; });\n"
                  "});\n", "odd.spec.ts")
        done = self.run_check()
        self.assertEqual(done.returncode, 0, done.stderr)
        odd = {t["title"]: t for t in self.trace()["tests"] if t["file"].endswith("odd.spec.ts")}
        self.assertEqual(odd["inner"]["state"], "planned")
        self.assertEqual(odd["title with ( bracket"]["tags"], ["@cap:4.1"])

    def test_stubs_are_fixme_and_never_overwrite(self):
        (self.tests / "buyer.spec.ts").unlink()
        target = self.tests / "journeys.spec.ts"
        self.run_check("--stubs", str(target))
        text = target.read_text(encoding="utf-8")
        self.assertEqual(text.count("test.fixme("), 4)
        self.assertIn('"@req:REQ-ORD-2"', text)
        self.assertIn("nothing is overwritten", self.run_check("--stubs", str(target)).stderr)

    def test_results_mark_failed(self):
        report = self.tmp / "r.json"
        report.write_text(json.dumps({"suites": [{"specs": [], "suites": [{"specs": [
            {"file": "buyer.spec.ts", "line": 5, "tests": [{"status": "unexpected"}]}]}]}]}), encoding="utf-8")
        self.run_check("--results", str(report))
        self.assertEqual(self.trace()["requirements"]["REQ-CAT-1"]["state"], "failed")


if __name__ == "__main__":
    unittest.main()
