import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


class Generator(unittest.TestCase):
    def run_on(self, change=None, extra=None):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        docs = tmp / "capabilities"
        shutil.copytree(HERE / "example", docs, ignore=shutil.ignore_patterns("index.html", "README.md"))
        shutil.copytree(HERE.parent / "journey-map" / "example", tmp / "journeys",
                        ignore=shutil.ignore_patterns("index.html", "README.md"))
        model = json.loads((docs / "capability-map.json").read_text(encoding="utf-8"))
        if extra:
            (docs / "screens" / extra).write_text('<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>',
                                                  encoding="utf-8")
        if change:
            change(model)
        (docs / "capability-map.json").write_text(json.dumps(model), encoding="utf-8")
        done = subprocess.run([sys.executable, "-I", str(HERE / "gen_capmap.py"), str(docs)], capture_output=True, text=True)
        return done, docs

    def refused(self, change, words):
        done, docs = self.run_on(change)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn(words, done.stderr)
        self.assertFalse((docs / "index.html").exists())

    def test_example_renders(self):
        done, docs = self.run_on()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((docs / "index.html").is_file())

    def test_text_is_escaped(self):
        done, docs = self.run_on(lambda m: m.update(project="<script>alert(1)</script>"))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("<script>alert", (docs / "index.html").read_text(encoding="utf-8"))

    def test_unknown_key_is_refused(self):
        self.refused(lambda m: m.update(extra=1), "unknown key")

    def test_screen_outside_folder_is_refused(self):
        self.refused(lambda m: m["layers"][0]["capabilities"][0]["parts"][0]["screens"][0].update(file="../../secret.png"), "cannot be read")

    def test_progress_is_refused(self):
        self.refused(lambda m: m["layers"][0]["capabilities"][0]["parts"][0].update(built=90), "is progress, not reference")
        self.refused(lambda m: m.update(questions=[]), "is progress, not reference")

    def test_part_without_id_is_refused(self):
        self.refused(lambda m: m["layers"][0]["capabilities"][0]["parts"][0].pop("id"), "missing key 'id'")

    def test_page_holds_no_status_and_warns_about_history(self):
        done, docs = self.run_on(lambda m: m.update(intro="We moved to TypeScript, legacy Go remains."))
        self.assertIn("reads like progress or history", done.stderr)
        done, docs = self.run_on()
        self.assertNotIn("check", done.stderr)
        page = (docs / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("% built", page)
        self.assertNotIn("Open questions", page)
    def test_every_capability_opens_its_own_view(self):
        done, docs = self.run_on()
        self.assertEqual(done.returncode, 0, done.stderr)
        page = (docs / "index.html").read_text(encoding="utf-8")
        for cid in ("attract", "order", "fulfil", "run"):
            self.assertIn(f'<a class="tile" href="#cap-{cid}">', page)
            self.assertIn(f'<section class="view" id="cap-{cid}">', page)
        for bit in ('id="part-1-1"', "Every product on sale", "Show parts on the map",
                    'href="../journeys/index.html#s-buyer-browse"'):
            self.assertIn(bit, page)

    def test_a_part_with_no_detail_is_refused(self):
        self.refused(lambda m: m["layers"][0]["capabilities"][0]["parts"][0].pop("detail"), "missing key 'detail'")
        self.refused(lambda m: m["layers"][0]["capabilities"][0].pop("purpose"), "missing key 'purpose'")

    def parts(self, m):
        return {p["id"]: p for layer in m["layers"] for c in layer["capabilities"] for p in c["parts"]}

    def test_a_screen_with_no_journey_step_is_refused(self):
        self.refused(lambda m: self.parts(m)["1.1"]["screens"][0].pop("step"), "names no journey step")

    def test_a_screen_naming_a_missing_or_wrong_step_is_refused(self):
        self.refused(lambda m: self.parts(m)["1.1"]["screens"][0].update(step="buyer.nope"), "does not exist")
        self.refused(lambda m: self.parts(m)["1.1"]["screens"][0].update(step="buyer.pay"), "does not show this picture")

    def test_a_journey_screen_no_capability_shows_is_refused(self):
        self.refused(lambda m: self.parts(m)["2.1"].pop("screens"), "no capability shows it")

    def test_a_screen_on_no_journey_says_why(self):
        def change(m):
            self.parts(m)["1.2"]["screens"] = [{"file": "screens/staff.svg", "caption": "Staff page",
                                                "no_step": "Staff have no journey yet."}]
        done, docs = self.run_on(change, extra="staff.svg")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("is on no journey", done.stderr)


if __name__ == "__main__":
    unittest.main()
