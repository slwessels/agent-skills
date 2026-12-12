"""Offline tests for gen_flow.py (standard library only). Run: python3 -m unittest test_gen_flow -v"""
import ast
import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "gen_flow.py"
EXAMPLE = HERE / "example" / "flow.json"
spec = importlib.util.spec_from_file_location("gen_flow", SCRIPT)
gf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gf)


def model():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def step(m, sid):
    return next(s for s in m["steps"] if s["id"] == sid)


def run(cmd, folder):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), cmd, str(folder)], capture_output=True, text=True)


def folder_with(tmp, m):
    d = Path(tmp)
    (d / "flow.json").write_text(json.dumps(m), encoding="utf-8")
    return d


class Valid(unittest.TestCase):
    def test_example_has_no_problems(self):
        self.assertEqual(gf.validate(model()), [])

    def test_example_renders_all_views(self):
        with tempfile.TemporaryDirectory() as t:
            d = folder_with(t, model())
            r = run("generate", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            page = (d / "index.html").read_text(encoding="utf-8")
            for k in ("view-p", "view-j", "view-s", 'role="tab"', "DRAFT", "<svg", 'data-ref="p:s_open"',
                      'data-ref="w:j_form"', 'data-go="p:s_submit"'):
                self.assertIn(k, page)

    def test_page_is_offline_and_self_contained(self):
        with tempfile.TemporaryDirectory() as t:
            d = folder_with(t, model())
            run("generate", d)
            page = (d / "index.html").read_text(encoding="utf-8")
            self.assertNotRegex(page, r"https?://|<link|<img|@import|url\((?!#)|src=|<iframe|fetch\(|XMLHttpRequest")
            self.assertEqual(page.count("<script"), 2)
            self.assertIn('name="viewport"', page)

    def test_same_model_same_bytes(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for d in (folder_with(a, model()), folder_with(b, model())):
                run("generate", d)
                run("spec", d)
            for f in ("index.html", "spec.md"):
                self.assertEqual((Path(a) / f).read_bytes(), (Path(b) / f).read_bytes())

    def test_text_is_escaped(self):
        m = model()
        step(m, "s_fill")["label"] = "Fill <b>in</b> & go"
        with tempfile.TemporaryDirectory() as t:
            d = folder_with(t, m)
            self.assertEqual(run("generate", d).returncode, 0)
            page = (d / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("<b>in</b>", page)
            self.assertIn("&lt;b&gt;", page)

    def test_narrow_screen_scrolls_to_details_and_offers_a_way_back(self):
        with tempfile.TemporaryDirectory() as t:
            d = folder_with(t, model())
            run("generate", d)
            page = (d / "index.html").read_text(encoding="utf-8")
            self.assertIn("max-width:899px", page)
            self.assertIn('querySelector("aside").scrollIntoView', page)
            self.assertIn("Back to the diagram", page)

    def test_script_uses_only_the_standard_library(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        mods = {n.names[0].name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import)}
        mods |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertLessEqual(mods, {"heapq", "html", "json", "re", "sys", "pathlib"})
        self.assertLess(len(SCRIPT.read_text(encoding="utf-8").splitlines()), 1100)


def css_rules(page):
    """Map each CSS selector text in the page's style block to its declarations."""
    css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    return {sel.strip(): body for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)}


def rule(rules, selector):
    found = [b for k, b in rules.items() if selector in [x.strip() for x in k.split(",")]]
    assert found, selector
    return ";".join(found)


class PageLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            d = folder_with(t, model())
            run("generate", d)
            cls.page = (d / "index.html").read_text(encoding="utf-8")
        cls.rules = css_rules(cls.page)

    def test_journey_cells_have_a_minimum_width(self):
        w = int(re.search(r"min-width:(\d+)px", rule(self.rules, "table.j td")).group(1))
        self.assertGreaterEqual(w, 140)
        rh = int(re.search(r"min-width:(\d+)px", rule(self.rules, "table.j th.rh")).group(1))
        self.assertGreaterEqual(rh, 90)

    def test_journey_table_is_not_squeezed_into_the_screen(self):
        self.assertNotIn("table-layout:fixed", rule(self.rules, "table.j"))
        self.assertIn("min-width:100%", rule(self.rules, "table.j"))

    def test_journey_words_are_never_broken_mid_word(self):
        for sel in ("table.j td", "table.j th", "table.j .cardbtn", "table.j button.link"):
            body = rule(self.rules, sel)
            self.assertIn("word-break:normal", body, sel)
            self.assertIn("overflow-wrap:normal", body, sel)
        for sel, body in self.rules.items():
            if "table.j" in sel:
                self.assertNotRegex(body, r"overflow-wrap:\s*(anywhere|break-word)|word-break:\s*(break-all|break-word)", sel)

    def test_journey_table_scrolls_inside_its_own_frame(self):
        self.assertRegex(self.page, r'<div class="scroll">\s*<table class="j"')
        self.assertIn("overflow:auto", rule(self.rules, ".scroll"))
        self.assertIn("max-width:100%", rule(self.rules, ".scroll"))

    def test_diagrams_have_fit_and_actual_size_toggle(self):
        self.assertEqual(self.page.count(">Fit to width<"), 2)
        self.assertEqual(self.page.count(">Actual size<"), 2)
        self.assertEqual(self.page.count('class="scroll fitbox"'), 2)
        self.assertIn('(min-width:900px)', self.page)  # fit by default on desktop only

    def test_fit_keeps_text_readable(self):
        body = rule(self.rules, ".fit svg.dg")
        self.assertIn("width:100%", body)
        scale = float(re.search(r"var\(--w\)\*([\d.]+)px", body).group(1))
        smallest = 11  # smallest font in the diagrams, in px at actual size
        self.assertGreaterEqual(scale * smallest, 9)
        self.assertLessEqual(scale, 1)
        self.assertRegex(self.page, r'<svg class="dg" style="--w:\d+"')


class Rejected(unittest.TestCase):
    def test_three_faults_each_named_nothing_written(self):
        m = model()
        m["steps"].append({"id": "s_orphan", "kind": "step", "lane": "l_cust", "label": "Orphan step",
                           "next": [{"to": "s_done"}]})
        step(m, "s_riskok")["next"] = [{"to": "s_open", "label": "Acceptable"}]
        m["states"]["statuses"].append({"id": "st_stuck", "name": "Stuck"})
        m["states"]["moves"].append({"from": "st_sent", "to": "st_stuck", "label": "Gets stuck", "by": "Nobody"})
        with tempfile.TemporaryDirectory() as t:
            d = folder_with(t, m)
            for cmd in ("check", "generate", "spec"):
                r = run(cmd, d)
                self.assertEqual(r.returncode, 1, cmd)
                self.assertIn("step 's_orphan' cannot be reached from a start", r.stderr)
                self.assertIn("step 's_riskok': a decision needs at least two branches", r.stderr)
                self.assertIn("status 'st_stuck' has no way out", r.stderr)
                self.assertEqual(sorted(p.name for p in d.iterdir()), ["flow.json"], cmd)

    def one(self, mutate, expect):
        m = model()
        mutate(m)
        errs = gf.validate(m)
        self.assertTrue(any(expect in e for e in errs), (expect, errs))

    def test_unique_ids(self):
        self.one(lambda m: m["steps"].append(dict(step(m, "s_fill"))), "duplicate step id 's_fill'")

    def test_empty_labels(self):
        self.one(lambda m: step(m, "s_fill").update(label="  "), "'label' must not be empty")
        self.one(lambda m: m["states"]["statuses"][1].update(name=""), "'name' must not be empty")
        self.one(lambda m: m["journey"]["stages"][0]["steps"][0]["wireframe"][0].update(label=""),
                 "'label' must not be empty")

    def test_unlabelled_branch(self):
        self.one(lambda m: step(m, "s_complete")["next"][0].pop("label"), "every decision branch needs a label")

    def test_lane_without_actor(self):
        self.one(lambda m: m["lanes"][0].pop("actor"), "missing key 'actor'")
        self.one(lambda m: m["lanes"][0].update(actor="nobody"), "every lane needs an actor")

    def test_journey_step_triggering_missing_process_step(self):
        self.one(lambda m: m["journey"]["stages"][1]["steps"][0].update(triggers=["s_missing"]),
                 "triggers process step 's_missing', which does not exist")

    def test_start_and_end_reachability(self):
        def no_exit(m):
            step(m, "s_fix")["next"] = [{"to": "s_fix2"}]
            m["steps"].append({"id": "s_fix2", "kind": "step", "lane": "l_cust", "label": "Loop", "next": [{"to": "s_fix"}]})
        self.one(no_exit, "cannot reach an end")
        self.one(lambda m: m["steps"].__setitem__(slice(None), [s for s in m["steps"] if s["kind"] != "start"]),
                 "no step of kind 'start'")
        self.one(lambda m: step(m, "s_done").update(kind="step", next=[{"to": "s_done2"}]) or m["steps"].remove(step(m, "s_no")),
                 "no step of kind 'end'")

    def test_state_without_way_in(self):
        def mut(m):
            m["states"]["statuses"].append({"id": "st_lost", "name": "Lost", "final": True})
        self.one(mut, "status 'st_lost' has no way in")

    def test_coordinates_and_unknown_keys_refused(self):
        self.one(lambda m: step(m, "s_fill").update(x=10), "'x' is a coordinate")
        self.one(lambda m: step(m, "s_fill").update(colour="red"), "unknown key 'colour'")

    def test_malformed_references_give_problems_not_a_traceback(self):
        muts = [
            lambda m: m["lanes"][0].update(actor=["a_cust"]),
            lambda m: step(m, "s_fill").update(lane={"x": 1}),
            lambda m: step(m, "s_fill")["next"][0].update(to=["s_done"]),
            lambda m: m["journey"]["stages"][1]["steps"][0].update(triggers=[["s_fill"], {"a": 1}]),
            lambda m: m["states"]["moves"][0].update(**{"from": ["st_draft"]}),
            lambda m: m["states"]["moves"][0].update(to={"a": 1}),
            lambda m: m["states"]["statuses"][0].update(id=["st_draft"]),
            lambda m: step(m, "s_fill").update(id=["s_fill"]),
        ]
        for n, mut in enumerate(muts):
            m = model()
            mut(m)
            with tempfile.TemporaryDirectory() as t:
                d = folder_with(t, m)
                for cmd in ("check", "generate", "spec"):
                    r = run(cmd, d)
                    self.assertEqual(r.returncode, 1, (n, cmd, r.stderr))
                    self.assertNotIn("Traceback", r.stderr, (n, cmd))
                    self.assertIn("problem(s)", r.stderr)
                self.assertEqual(sorted(p.name for p in d.iterdir()), ["flow.json"])

    def test_bad_json_and_missing_file(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(run("check", t).returncode, 1)
            (Path(t) / "flow.json").write_text("{nope", encoding="utf-8")
            self.assertEqual(run("check", t).returncode, 1)


class Spec(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.m = model()
        d = folder_with(self.t.name, self.m)
        self.assertEqual(run("spec", d).returncode, 0)
        self.md = (d / "spec.md").read_text(encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def blocks(self, prefix):
        return re.findall(rf"^### {prefix}\d+: .*?(?=^### |^## |\Z)", self.md, re.S | re.M)

    def test_requirement_per_step_with_given_when_then(self):
        reqs = self.blocks("R")
        self.assertEqual(len(reqs), len(self.m["steps"]))
        for b in reqs:
            for k in ("- Given: ", "- When: ", "- Then: "):
                self.assertIn(k, b)

    def test_test_per_decision_branch(self):
        tests = self.blocks("T")
        want = sum(len(s["next"]) for s in self.m["steps"] if s["kind"] == "decision")
        self.assertEqual(len(tests), want)
        self.assertIn("### T1: Form complete? -> Complete", self.md)
        for b in tests:
            for k in ("- Given: ", "- When: ", "- Then: "):
                self.assertIn(k, b)

    def test_status_table(self):
        self.assertIn("| Status | Start or end | Moves in | Moves out |", self.md)
        self.assertIn("| Draft | start |", self.md)
        self.assertIn("| Declined | end |", self.md)
        self.assertIn("| From | To | What happens | Who or what moves it |", self.md)

    def test_needs_answer_form_pipes_and_dots(self):
        m = model()
        m["states"]["statuses"][1]["name"] = "A|B"
        step(m, "s_fill")["data_in"] = "Name and email."
        step(m, "s_fill")["data_out"] = "A record."
        md = gf.render_spec(m)
        self.assertIn("A\\|B", md)
        self.assertNotRegex(md, r"[^.]\.\.(?!\.)")
        self.assertIn("[NEEDS ANSWER: ", md)
        self.assertNotIn("[NEEDS ANSWER] ", md)

    def test_open_questions_and_sections(self):
        part = self.md.split("## Open questions")[1].split("## Sign-off")[0]
        self.assertIn("How long may a risk review take?", part)
        self.assertIn("Do we email the customer at every status change?", part)
        self.assertIn("May a declined customer apply again at once?", part)
        for h in ("## Brief", "## Boundaries", "## Requirements", "## Sign-off"):
            self.assertIn(h, self.md)

    def test_no_unknowns_means_none_listed(self):
        m = model()
        for s in m["steps"]:
            s.pop("unknown", None)
        for g in m["journey"]["stages"]:
            for j in g["steps"]:
                j.pop("unknown", None)
        for s in m["states"]["statuses"]:
            s.pop("unknown", None)
        self.assertIn("None marked in the model.", gf.render_spec(m))


def rects_of(lay):
    return {i: (b["x"], b["y"], b["w"], b["h"]) for i, b in lay["boxes"].items()}


def overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


class Layout(unittest.TestCase):
    def layouts(self):
        m = model()
        return [("process", gf.process_layout(m)), ("states", gf.state_layout(m))]

    def test_script_reports_no_layout_problems(self):
        for name, lay in self.layouts():
            self.assertEqual(lay["problems"], [], name)

    def test_no_overlapping_boxes(self):
        for name, lay in self.layouts():
            items = list(rects_of(lay).items())
            self.assertGreaterEqual(len(items), 7)
            for n, (i, a) in enumerate(items):
                for j, b in items[n + 1:]:
                    self.assertFalse(overlap(a, b), f"{name}: {i} overlaps {j}")

    def test_no_label_crosses_a_box_or_another_label(self):
        for name, lay in self.layouts():
            labs = [e for e in lay["edges"] if e["label"]]
            self.assertTrue(all(e["lab"] for e in labs), name)
            for n, e in enumerate(labs):
                for i, a in rects_of(lay).items():
                    self.assertFalse(overlap(e["lab"], a), f"{name}: label {e['label']} crosses {i}")
                for e2 in labs[n + 1:]:
                    self.assertFalse(overlap(e["lab"], e2["lab"]), f"{name}: {e['label']} / {e2['label']}")

    def test_lines_are_orthogonal_and_avoid_boxes(self):
        for name, lay in self.layouts():
            for e in lay["edges"]:
                for p, q in zip(e["pts"], e["pts"][1:]):
                    self.assertTrue(p[0] == q[0] or p[1] == q[1], f"{name}: slanted line")
                    seg = (min(p[0], q[0]), min(p[1], q[1]), abs(p[0] - q[0]), abs(p[1] - q[1]))
                    for i, a in rects_of(lay).items():
                        self.assertFalse(overlap(seg, a), f"{name}: {e['from']}->{e['to']} crosses {i}")

    def test_checker_catches_a_label_crossed_by_a_line(self):
        for name, lay in self.layouts():
            self.assertEqual(gf.verify(lay), [], name)
        lay = gf.state_layout(model())
        e = next(x for x in lay["edges"] if x["label"] and x["lab"])
        other = next(o for o in lay["edges"] if o is not e)
        x, y = other["pts"][0]
        e["lab"] = (x - 30, y - 9, 60, 18)   # park the label on another edge's first point
        self.assertTrue(any("crossed by another line" in m for m in gf.verify(lay)), gf.verify(lay))

    def test_random_models_lay_out_cleanly(self):
        import random
        rnd = random.Random(7)
        for n in range(12):
            k = rnd.randint(4, 9)
            lanes = [{"id": f"l{i}", "name": f"Lane {i}"} for i in range(3)]
            nodes = [{"id": f"n{i}", "kind": "step", "w": 160, "h": 60, "lane": f"l{rnd.randint(0, 2)}",
                      "lines": ["x"], "root": i == 0} for i in range(k)]
            edges = [{"from": f"n{i}", "to": f"n{i + 1}", "label": rnd.choice(["", "Yes", "No", "Needs more"])}
                     for i in range(k - 1)]
            for _ in range(2):
                a, b = rnd.sample(range(k), 2)
                edges.append({"from": f"n{a}", "to": f"n{b}", "label": "Back"})
            lay = gf.build_layout(nodes, edges, lanes, gf.LABEL_W)
            self.assertEqual(lay["problems"], [], (n, lay["problems"]))

    def test_long_lane_names_are_not_cut(self):
        m = model()
        m["lanes"][0]["name"] = "Customer service back office team"   # wraps to 3 lines
        lay = gf.process_layout(m)
        svg = gf.svg_of(lay, "p", "x")
        self.assertIn(">office team</tspan>", svg)

    def test_checker_catches_a_bad_layout(self):
        lay = gf.process_layout(model())
        ids = list(lay["boxes"])
        lay["boxes"][ids[1]].update(x=lay["boxes"][ids[0]]["x"], y=lay["boxes"][ids[0]]["y"])
        self.assertTrue(any("overlap" in e for e in gf.verify(lay)))


if __name__ == "__main__":
    unittest.main()
