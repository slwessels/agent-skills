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
    def run_on(self, change=None):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        docs = tmp / "docs"
        shutil.copytree(HERE / "example", docs, ignore=shutil.ignore_patterns("index.html", "README.md"))
        model = json.loads((docs / "journey-map.json").read_text(encoding="utf-8"))
        if change:
            change(model)
        (docs / "journey-map.json").write_text(json.dumps(model), encoding="utf-8")
        done = subprocess.run([sys.executable, "-I", str(HERE / "gen_journey.py"), str(docs)], capture_output=True, text=True)
        return done, docs

    def refused(self, change, words):
        done, docs = self.run_on(change)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn(words, done.stderr)
        self.assertFalse((docs / "index.html").exists())

    def beside_the_capability_map(self, change_caps=None):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for name, skill in (("journeys", HERE), ("capabilities", HERE.parent / "capability-map")):
            shutil.copytree(skill / "example", tmp / name, ignore=shutil.ignore_patterns("index.html", "README.md"))
        if change_caps:
            f = tmp / "capabilities" / "capability-map.json"
            model = json.loads(f.read_text(encoding="utf-8"))
            change_caps(model)
            f.write_text(json.dumps(model), encoding="utf-8")
        done = subprocess.run([sys.executable, "-I", str(HERE / "gen_journey.py"), str(tmp / "journeys")],
                              capture_output=True, text=True)
        return done, tmp / "journeys"

    def test_each_screen_links_back_to_its_capability_part(self):
        done, docs = self.beside_the_capability_map()
        self.assertEqual(done.returncode, 0, done.stderr)
        page = (docs / "index.html").read_text(encoding="utf-8")
        for bit in ('id="s-buyer-pay"', 'href="../capabilities/index.html#part-2-2"', "Capability: 2.2 Payment"):
            self.assertIn(bit, page)

    def test_a_screen_no_capability_shows_stops_the_journey_map_too(self):
        def drop(m):
            for layer in m["layers"]:
                for c in layer["capabilities"]:
                    for p in c["parts"]:
                        p.pop("screens", None)
        done, docs = self.beside_the_capability_map(drop)
        self.assertEqual(done.returncode, 1)
        self.assertIn("no capability shows it", done.stderr)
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
        self.refused(lambda m: m["journeys"][0]["phases"][0]["steps"][0]["screens"][0].update(file="../../secret.png"), "is outside")

    def test_progress_is_refused(self):
        self.refused(lambda m: m["journeys"][0]["phases"][0]["steps"][0].update(status="built"), "is progress, not reference")
        self.refused(lambda m: m.update(mismatches=[]), "is progress, not reference")

    def test_page_holds_no_status(self):
        done, docs = self.run_on()
        page = (docs / "index.html").read_text(encoding="utf-8")
        for word in ("Not built", "Part built", "Open</span>", "Wording"):
            self.assertNotIn(word, page)

if __name__ == "__main__":
    unittest.main()
