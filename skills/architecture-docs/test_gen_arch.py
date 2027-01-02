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
    def run_on(self, change=None, theme=None):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        docs = tmp / "docs"
        shutil.copytree(HERE / "example", docs, ignore=shutil.ignore_patterns("index.html", "README.md"))
        model = json.loads((docs / "architecture.json").read_text(encoding="utf-8"))
        if change:
            change(model)
        (docs / "architecture.json").write_text(json.dumps(model), encoding="utf-8")
        if theme is not None:
            (docs / "theme.json").write_text(json.dumps(theme), encoding="utf-8")
        done = subprocess.run([sys.executable, "-I", str(HERE / "gen_arch.py"), str(docs)], capture_output=True, text=True)
        return done, docs

    def test_example_renders(self):
        done, docs = self.run_on()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Search service", (docs / "README.md").read_text(encoding="utf-8"))

    def test_partial_theme_gets_matching_surface_colours(self):
        done, docs = self.run_on(theme={"colors": {"bg": "#000000"}})
        self.assertEqual(done.returncode, 0, done.stderr)
        page = (docs / "index.html").read_text(encoding="utf-8")
        for rule in ("--bg:#000000", "--ink:#ffffff", "--panel:#000000"):
            self.assertIn(rule, page)

    def test_a_box_limit_is_enforced(self):
        def change(m):
            lv = m["levels"][0]
            lv["nodes"] += [dict(lv["nodes"][-1], id=f"x{i}") for i in range(12)]
        done, docs = self.run_on(change)
        self.assertEqual(done.returncode, 1)
        self.assertIn("limit 12", done.stderr)

    def test_progress_is_refused(self):
        done, docs = self.run_on(lambda m: m["levels"][1]["nodes"][1].update(built=80))
        self.assertEqual(done.returncode, 1)
        self.assertIn("is progress, not reference", done.stderr)

    def test_a_component_may_not_drop_its_code_level_in_silence(self):
        def change(m):
            node = [n for lv in m["levels"] for n in lv["nodes"] if n["id"] == "router"][0]
            del node["no_code"]
        done, docs = self.run_on(change)
        self.assertEqual(done.returncode, 1)
        self.assertIn("node 'router': at depth 4 a component opens its code", done.stderr)
        self.assertFalse((docs / "index.html").exists())

    def test_depth_four_needs_a_code_view(self):
        def change(m):
            for n in (n for lv in m["levels"] for n in lv["nodes"] if n.get("schema")):
                del n["schema"], n["groups"]
            m["levels"] = [lv for lv in m["levels"] if lv["level"] < 4]
            for n in (n for lv in m["levels"] if lv["level"] == 3 for n in lv["nodes"] if n["kind"] == "component"):
                n.pop("drill_to", None)
                n["no_code"] = "not read"
        done, _ = self.run_on(change)
        self.assertEqual(done.returncode, 1)
        self.assertIn("no level 4 (code) view", done.stderr)

    def test_every_container_and_store_opens(self):
        for box, view in (("web", "web-parts"), ("db", "db-parts")):
            def change(m):
                for lv in m["levels"]:
                    for n in lv["nodes"]:
                        if n["id"] == box:
                            for key in ("drill_to", "schema", "groups"):
                                n.pop(key, None)
                gone = {view} | {lv["id"] for lv in m["levels"] if lv.get("parent") == view}
                m["levels"] = [lv for lv in m["levels"] if lv["id"] not in gone]
            done, docs = self.run_on(change)
            self.assertEqual(done.returncode, 1, box)
            self.assertIn(f"node '{box}': every container and data store opens its components", done.stderr)
            self.assertFalse((docs / "index.html").exists())

    def test_a_container_reaches_some_code(self):
        def change(m):
            for lv in m["levels"]:
                if lv["id"] == "search-parts":
                    for n in lv["nodes"]:
                        n.pop("drill_to")
                        n["no_code"] = "not read"
            m["levels"] = [lv for lv in m["levels"] if lv["id"] != "indexer-code"]
        done, _ = self.run_on(change)
        self.assertEqual(done.returncode, 1)
        self.assertIn("none of its components opens code", done.stderr)

    def db(self, m):
        return [n for lv in m["levels"] for n in lv["nodes"] if n.get("schema")][0]

    def test_a_schema_draws_groups_tables_and_columns(self):
        done, docs = self.run_on()
        self.assertEqual(done.returncode, 0, done.stderr)
        page = (docs / "index.html").read_text(encoding="utf-8")
        data = json.loads(page.split('<script type="application/json" id="data">')[1].split("</script>")[0])
        self.assertEqual([n["name"] for n in data["levels"]["db-schema"]["nodes"]], ["Customers", "Catalogue", "Orders"])
        orders = data["levels"]["db-g3"]
        self.assertEqual(orders["level"], 4)
        line = [t for t in orders["tables"] if t["name"] == "order_lines"][0]
        keys = {c["name"]: (c["pk"], c.get("fk", {}).get("name")) for c in line["cols"]}
        self.assertEqual(keys["order_id"], (True, "orders.id"))
        self.assertEqual(keys["product_id"], (True, "products.id"))
        self.assertIn("| order_id |", (docs / "README.md").read_text(encoding="utf-8"))

    def test_without_groups_the_tables_are_grouped_by_their_keys(self):
        done, docs = self.run_on(lambda m: self.db(m).pop("groups"))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("and related", (docs / "README.md").read_text(encoding="utf-8"))

    def test_groups_must_match_the_schema(self):
        def change(m):
            groups = self.db(m)["groups"]
            groups[0]["tables"] = ["customers", "nope"]
        done, docs = self.run_on(change)
        self.assertEqual(done.returncode, 1)
        self.assertIn("names table 'nope', which the schema does not have", done.stderr)
        self.assertIn("table 'addresses' is in no group", done.stderr)
        self.assertFalse((docs / "index.html").exists())

    def test_a_bad_schema_file_is_refused(self):
        for value, words in (("../../db.json", "db"), ("missing.schema.json", "missing"), ("architecture.json", "not a schema file")):
            done, _ = self.run_on(lambda m: self.db(m).update(schema=value))
            self.assertEqual(done.returncode, 1, value)
            self.assertIn(words, done.stderr)
            self.assertNotIn("Traceback", done.stderr)

    def test_check_writes_nothing(self):
        _, docs = self.run_on()
        (docs / "index.html").unlink()
        done = subprocess.run([sys.executable, "-I", str(HERE / "gen_arch.py"), str(docs), "--check"],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("nothing written", done.stdout)
        self.assertFalse((docs / "index.html").exists())

    def test_a_lower_depth_is_said_aloud(self):
        def change(m):
            m["depth"] = 3
            m["levels"] = [lv for lv in m["levels"] if lv["level"] < 4]
            for n in (n for lv in m["levels"] for n in lv["nodes"]):
                n.pop("no_code", None)
                if str(n.get("drill_to", "")).endswith("-code"):
                    del n["drill_to"]
        done, _ = self.run_on(change)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("the code level (4) is left out", done.stderr)

    def test_dark_mode_page(self):
        done, docs = self.run_on(theme={"mode": "dark", "colors": {"brand": "#000080"}})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("color-scheme:dark", (docs / "index.html").read_text(encoding="utf-8"))

    def test_screen_outside_folder_is_refused(self):
        def change(m):
            node = [n for lv in m["levels"] for n in lv["nodes"] if n.get("screens")][0]
            node["screens"][0]["file"] = "../../secret.png"
        done, docs = self.run_on(change)
        self.assertEqual(done.returncode, 1)
        self.assertFalse((docs / "index.html").exists())

    def test_unwritable_text_writes_nothing(self):
        done, docs = self.run_on(lambda m: m.update(intro="bad \ud800 text"))
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        self.assertFalse((docs / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
