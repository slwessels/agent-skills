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
