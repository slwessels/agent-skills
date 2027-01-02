import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


class Progress(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.docs = self.tmp / "docs"
        shutil.copytree(HERE / "example" / "docs", self.docs)
        self.folder = self.docs / "progress"
        for made in ("index.html", "README.md"):
            (self.folder / made).unlink(missing_ok=True)

    def run_on(self, *args):
        return subprocess.run([sys.executable, "-I", str(HERE / "gen_progress.py"), *(args or [str(self.folder)])],
                              capture_output=True, text=True)

    def change(self, f, path="progress/progress.json"):
        p = self.docs / path
        d = json.loads(p.read_text(encoding="utf-8"))
        f(d)
        p.write_text(json.dumps(d), encoding="utf-8")

    def refused(self, f, words):
        self.change(f)
        done = self.run_on()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn(words, done.stderr)
        self.assertFalse((self.folder / "index.html").exists())

    def test_example_renders_with_links_to_the_reference(self):
        done = self.run_on()
        self.assertEqual(done.returncode, 0, done.stderr)
        page = (self.folder / "index.html").read_text(encoding="utf-8")
        for href in ("../capabilities/index.html#part-1.1", "../journeys/index.html#s-buyer.pay",
                     "../architecture/index.html#containers:api"):
            self.assertIn(href, page)
        self.assertIn("Internal", page)

    def all_four(self):
        pages = {"progress": self.run_on()}
        for key, skill, script in (("architecture", "architecture-docs", "gen_arch"),
                                   ("capabilities", "capability-map", "gen_capmap"), ("journeys", "journey-map", "gen_journey")):
            pages[key] = subprocess.run([sys.executable, "-I", str(HERE.parent / skill / f"{script}.py"),
                                         str(self.docs / key)], capture_output=True, text=True)
        for key, done in pages.items():
            self.assertEqual(done.returncode, 0, f"{key}: {done.stderr}")
        return {k: (self.docs / k / "index.html").read_text(encoding="utf-8") for k in pages}

    def bar(self, page):
        return page.split('<nav class="maps"', 1)[1].split("</nav>", 1)[0]

    def test_all_four_maps_link_to_each_other(self):
        pages = self.all_four()
        for key, page in pages.items():
            for other in pages:
                if other != key:
                    self.assertIn(f'href="../{other}/index.html"', self.bar(page), f"{key} to {other}")
            self.assertEqual(self.bar(page).count('aria-current="page"'), 1, key)

    def test_published_addresses_come_from_maps_json(self):
        (self.docs / "maps.json").write_text(json.dumps(
            {"architecture": "https://example.com/a", "capabilities": "https://example.com/c",
             "journeys": "https://example.com/j", "progress": None}), encoding="utf-8")
        pages = self.all_four()
        self.assertIn('href="https://example.com/c" target="_blank" rel="noopener"', self.bar(pages["journeys"]))
        for key in ("architecture", "capabilities", "journeys"):
            self.assertNotIn("Build progress", self.bar(pages[key]), key)

    def test_a_bad_maps_json_is_refused(self):
        (self.docs / "maps.json").write_text(json.dumps({"progress": "javascript:alert(1)"}), encoding="utf-8")
        done = self.run_on()
        self.assertEqual(done.returncode, 1)
        self.assertIn("maps.json", done.stderr)

    def test_unknown_ids_are_refused(self):
        self.refused(lambda d: d["parts"].update({"9.9": {"built": 10}}), "no such part")

    def test_unknown_step_and_anchor_are_refused(self):
        self.refused(lambda d: (d["steps"].update({"buyer.nope": {"status": "built"}}),
                                d["gaps"].append({"text": "x", "on": "nowhere"})), "no such step")

    def test_a_part_with_no_figure_is_said_so(self):
        self.change(lambda d: d["parts"].pop("1.1"))
        done = self.run_on()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("6 of 7 parts", done.stdout)
        self.assertIn("not recorded", (self.folder / "index.html").read_text(encoding="utf-8"))

    def test_split_moves_progress_out_and_keeps_it(self):
        shutil.rmtree(self.folder)
        self.change(lambda m: m["layers"][0]["capabilities"][0]["parts"][0].update(built=90, note="Search works"),
                    "capabilities/capability-map.json")
        self.change(lambda m: m["layers"][0]["capabilities"][0]["parts"][0].pop("id"), "capabilities/capability-map.json")
        self.change(lambda m: m["journeys"][0]["phases"][0]["steps"][0].update(status="partial", open=["Filter?"]),
                    "journeys/journey-map.json")
        done = self.run_on("--split", str(self.docs))
        self.assertEqual(done.returncode, 0, done.stderr)
        data = json.loads((self.folder / "progress.json").read_text(encoding="utf-8"))
        self.assertEqual(data["parts"]["attract.1"], {"built": 90, "note": "Search works"})
        self.assertEqual(data["steps"]["buyer.browse"], {"status": "partial"})
        self.assertIn({"text": "Filter?", "on": "buyer.browse"}, data["gaps"])
        cap = (self.docs / "capabilities/capability-map.json").read_text(encoding="utf-8")
        self.assertNotIn('"built"', cap)
        self.assertEqual(self.run_on().returncode, 0, self.run_on().stderr)
        self.assertIn("nothing is overwritten", self.run_on("--split", str(self.docs)).stderr)


if __name__ == "__main__":
    unittest.main()
