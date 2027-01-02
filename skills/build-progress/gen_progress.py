#!/usr/bin/env python3
"""Build progress page (standard library only, no network): the overlay on the three reference maps.

Usage: python3 gen_progress.py <docs/progress> [--theme theme.json] [--trace trace.json]
       python3 gen_progress.py --split <docs>

Reads <folder>/progress.json and the reference models next to it (../capabilities/capability-map.json,
../journeys/journey-map.json, ../architecture/architecture.json) and writes <folder>/index.html and README.md:
built and tested status, gaps, open questions and decisions against the same capability and step ids. Every id in
progress.json must exist in a model. All four pages link to each other. This one holds status: keep it private.
--split moves the progress found in older models out of them into <docs>/progress/progress.json. It rewrites the
models, never an existing progress.json.
"""
import importlib.util
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("diagram_kit", Path(__file__).with_name("kit.py"))
kit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kit)
esc, md = kit.esc, kit.md

STATUS = {"built": "Built", "partial": "Part built", "designed": "Designed, not built", "none": "Not built"}
SEVERITY = ("high", "medium", "low")
MODELS = {"capabilities": "capability-map.json", "journeys": "journey-map.json", "architecture": "architecture.json"}


# ---------------------------------------------------------------- the reference models

def read_json(path):
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError, RecursionError) as e:
        raise ValueError(f"{path} is not valid JSON: {str(e)[:120]}")
    if not isinstance(d, dict):
        raise ValueError(f"{path} must hold one object")
    return d


def read_models(docs):
    return {k: read_json(docs / k / f) for k, f in MODELS.items() if (docs / k / f).is_file()}


def index(models):
    """What progress can be attached to: {id: {kind, name, ...}}, in the order of the maps."""
    ids = {"all": {"kind": "all", "name": "All"}}
    try:
        for layer in models.get("capabilities", {}).get("layers", []):
            for cap in layer["capabilities"]:
                ids[cap["id"]] = {"kind": "capability", "name": cap["name"], "layer": layer["name"], "parts": []}
                for p in cap["parts"]:
                    ids[p["id"]] = {"kind": "part", "name": p["name"], "parent": cap["id"]}
                    ids[cap["id"]]["parts"].append(p["id"])
        for j in models.get("journeys", {}).get("journeys", []):
            n = 0
            for phase in j["phases"]:
                for s in phase["steps"]:
                    n += 1
                    ids[f"{j['id']}.{s['id']}"] = {"kind": "step", "name": s["name"], "journey": j["id"], "no": n}
        for lv in models.get("architecture", {}).get("levels", []):
            for node in lv["nodes"]:
                ids[f"{lv['id']}/{node['id']}"] = {"kind": "box", "name": node["name"], "level": lv["id"]}
    except (KeyError, TypeError, AttributeError) as e:
        raise ValueError(f"a reference model is not sound ({e}); run its own generator first. Every part needs an 'id'")
    return ids


# ---------------------------------------------------------------- the check

def problems(data, ids):
    c = kit.Check()
    m = c.obj(data, "progress", ("project", "as_of", "measure"),
              ("intro", "pages", "parts", "steps", "boxes", "gaps", "questions", "decisions", "wording",
               "not_in_total", "notes"))
    c.text(m, "project", "progress", 60)
    c.text(m, "intro", "progress", 300)
    c.text(m, "measure", "progress", 600)
    if "as_of" in m and not kit.is_date(m["as_of"]):
        c.add("progress", "'as_of' must look like 2026-01-31")
    pages = m.get("pages", {})
    if not isinstance(pages, dict) or set(pages) - set(MODELS) or not all(kit.safe_href(v) for v in pages.values()):
        c.add("pages", "takes capabilities, journeys, architecture, each a relative path or https address")

    def entries(key, kinds):
        d = m.get(key, {})
        if not isinstance(d, dict):
            c.add(key, "must be an object of id to entry")
            return []
        for i in d:
            if ids.get(i, {}).get("kind") not in kinds:
                c.add(f"{key} '{i}'", f"no such {' or '.join(kinds)} in the reference models")
        return d.items()

    def percent(d, key, where):
        v = d.get(key)
        if key in d and not (isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 100):
            c.add(where, f"'{key}' must be a whole number from 0 to 100")
    for i, v in entries("parts", ("part",)):
        v = c.obj(v, f"parts '{i}'", ("built",), ("tested", "note"))
        percent(v, "built", f"parts '{i}'")
        percent(v, "tested", f"parts '{i}'")
        c.text(v, "note", f"parts '{i}'", 400)
    for i, v in entries("steps", ("step",)):
        v = c.obj(v, f"steps '{i}'", ("status",), ("note",))
        if "status" in v and v["status"] not in STATUS:
            c.add(f"steps '{i}'", f"'status' must be one of {', '.join(STATUS)}")
        c.text(v, "note", f"steps '{i}'", 400)
    for i, v in entries("boxes", ("box",)):
        v = c.obj(v, f"boxes '{i}'", (), ("built", "planned", "note"))
        percent(v, "built", f"boxes '{i}'")
        c.text(v, "note", f"boxes '{i}'", 400)
        if "planned" in v and not isinstance(v["planned"], bool):
            c.add(f"boxes '{i}'", "'planned' must be true or false")

    def anchored(d, where):
        if not (isinstance(d.get("on"), str) and d["on"] in ids):
            c.add(where, f"'on' must be a capability, part, journey.step, level/node or 'all', not '{d.get('on')}'")
    for n, d in enumerate(c.items(m, "gaps", "progress", 300)):
        d = c.obj(d, f"gaps[{n}]", ("text", "on"), ("severity",))
        c.text(d, "text", f"gaps[{n}]", 400)
        anchored(d, f"gaps[{n}]")
        if "severity" in d and d["severity"] not in SEVERITY:
            c.add(f"gaps[{n}]", "'severity' must be high, medium or low")
    seen = set()
    for n, d in enumerate(c.items(m, "questions", "progress", 100)):
        d = c.obj(d, f"questions[{n}]", ("id", "text", "on"), ("until",))
        c.text(d, "text", f"questions[{n}]", 400)
        c.text(d, "until", f"questions[{n}]", 200)
        anchored(d, f"questions[{n}]")
        qid = d.get("id")
        if not (isinstance(qid, str) and kit.SUB_ID.match(qid)) or qid in seen:
            c.add(f"questions[{n}]", "'id' must be unique, such as Q1")
        else:
            seen.add(qid)
    for n, d in enumerate(c.items(m, "decisions", "progress", 200)):
        d = c.obj(d, f"decisions[{n}]", ("date", "text", "on"))
        c.text(d, "text", f"decisions[{n}]", 400)
        anchored(d, f"decisions[{n}]")
        if "date" in d and not kit.is_date(d["date"]):
            c.add(f"decisions[{n}]", "'date' must look like 2026-01-31")
    for n, d in enumerate(c.items(m, "wording", "progress", 60)):
        d = c.obj(d, f"wording[{n}]", ("says", "rule"), ("ref",))
        for key, size in (("says", 200), ("rule", 200), ("ref", 40)):
            c.text(d, key, f"wording[{n}]", size)
    left = m.get("not_in_total", [])
    if not isinstance(left, list) or not all(isinstance(x, str) and ids.get(x, {}).get("kind") in ("part", "capability") for x in left):
        c.add("not_in_total", "is a list of part or capability ids")
    c.lines(m, "notes", "progress", 30, 400)
    return c.errs


# ---------------------------------------------------------------- the page

def _avg(values):
    return int(sum(values) / len(values) + 0.5) if values else None


def _band(p):
    return "#8a93a0" if p is None else "#5fcf6b" if p >= 80 else "#ffd43b" if p >= 60 else "#ff922b" if p >= 40 else "#ff6b8b"


def _bar(p):
    if p is None:
        return '<span class="small">not recorded</span>'
    return f'<span class="meter"><i style="width:{p}%;background:{_band(p)}"></i></span>{p}%'


def _pct(p):
    return "&ndash;" if p is None else f"{p}%"


def _status(s):
    return f'<span class="chip s-{s}">{STATUS[s]}</span>' if s in STATUS else '<span class="chip t-none">Not recorded</span>'


CSS = """.caps{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(240px,100%),1fr));gap:.8rem}
.layer{background:var(--deep);color:var(--deep-ink);border:1px solid var(--deep-line);border-radius:18px;padding:1rem;margin-bottom:.9rem}
.layer>p{margin:0 0 .7rem;font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:.75rem;color:var(--hl)}
a.cap{display:block;background:var(--deep-card);color:var(--deep-ink);text-decoration:none;border:1px solid var(--deep-line);border-radius:14px;padding:.8rem .9rem}
a.cap:hover,a.cap:focus-visible{border-color:var(--hl)}a.cap b{display:block}a.cap small{color:var(--deep-muted)}
.big{font-size:1.8rem;font-weight:800;line-height:1.2}
.meter{display:inline-block;width:90px;height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin-right:.5rem}.meter i{display:block;height:100%}
td.num{white-space:nowrap}.small{color:var(--muted);font-size:.8rem}.gap{display:block;border-left:3px solid #e5486d;padding-left:.4rem;margin-top:.25rem}
.s-built{background:#c1f0a8;color:#10260a;border-color:#c1f0a8}.s-partial{background:#ffe066;color:#1a1500;border-color:#ffe066}.s-designed{border:1.5px dashed #d1214f}.s-none{background:#ffc9d6;color:#3d0512;border-color:#ffc9d6}
h3{margin:1.2rem 0 .5rem}body.todo tr[data-done="1"]{display:none}
@media(max-width:640px){.meter{width:40px}}"""

TOGGLE = """<script>
(function(){"use strict";var b=document.getElementById("todo");
b.addEventListener("click",function(){var on=document.body.classList.toggle("todo");b.setAttribute("aria-pressed",String(on))});
addEventListener("hashchange",function(){var t=document.getElementById(location.hash.slice(1));
 if(t&&t.getAttribute("data-done")==="1"&&document.body.classList.contains("todo")){b.click();t.scrollIntoView()}});
})();
</script>"""


def render(data, ids, theme, trace, models, docs):
    title = theme["name"] or data["project"]
    parts, steps = data.get("parts", {}), data.get("steps", {})
    gaps, questions = data.get("gaps", []), data.get("questions", [])
    left = set(data.get("not_in_total", []))
    left_names = sorted(ids[i]["name"] for i in left)
    left |= {p for c in left for p in ids.get(c, {}).get("parts", [])}
    pages = {k: f"../{k}/index.html" for k in models}
    pages.update({k: v for k, v in trace.get("maps", {}).items() if k != "progress"})
    pages.update(data.get("pages", {}))
    links = {"pages": pages}

    def ref(i, text=None):
        """A link from progress into the reference map that holds this id."""
        x = ids[i]
        text = text or x["name"]
        if x["kind"] == "part":
            return kit.page_link(links, "capabilities", "part-" + i, text, "ref")
        if x["kind"] == "capability":
            return kit.page_link(links, "capabilities", "cap-" + i, text, "ref")
        if x["kind"] == "step":
            return kit.page_link(links, "journeys", "s-" + i, text, "ref")
        if x["kind"] == "box":
            return kit.page_link(links, "architecture", f"{x['level']}:{i.split('/', 1)[1]}", text, "ref")
        return esc(text)

    def test(bucket, key):
        t = trace[bucket].get(key)
        return kit.state_chip(t.get("state")) if t else '<span class="small">not traced</span>'

    def gap_lines(*keys):
        return "".join(f'<span class="gap">{esc(g["text"])}</span>' for g in gaps if g["on"] in keys)

    caps = [i for i, x in ids.items() if x["kind"] == "capability"]
    built_of = {c: _avg([parts[p]["built"] for p in ids[c]["parts"] if p in parts]) for c in caps}
    tested_of = {c: _avg([parts[p]["tested"] for p in ids[c]["parts"] if "tested" in parts.get(p, {})]) for c in caps}
    counted = [v for p, v in parts.items() if p not in left]
    built = _avg([v["built"] for v in counted])
    tested = _avg([v["tested"] for v in counted if "tested" in v])
    all_parts = [p for p, x in ids.items() if x["kind"] == "part"]
    missing = len([p for p in all_parts if p not in parts])
    step_ids = [i for i, x in ids.items() if x["kind"] == "step"]
    done_steps = sum(1 for s in step_ids if steps.get(s, {}).get("status") == "built")

    header = f'<div class="kicker">{esc(title)} &middot; Internal</div><h1>Build progress</h1>'
    if data.get("intro"):
        header += f'<p>{esc(data["intro"])}</p>'
    header += f'<p>Status on {esc(data["as_of"])}.</p><div class="kpis">'
    if built is not None:
        header += f'<div><b>{built}%</b>built</div>'
    if tested is not None:
        header += f'<div><b>{tested}%</b>tested</div>'
    if step_ids:
        header += f'<div><b>{done_steps} of {len(step_ids)}</b>journey steps built</div>'
    header += f'<div><b>{len(gaps)}</b>gaps</div><div><b>{len(questions)}</b>open questions</div></div>'

    sections = [("overview", "Overview", caps), ("parts", "Parts", caps), ("journeys", "Journeys", step_ids),
                ("boxes", "Architecture", data.get("boxes")), ("gaps", "Gaps", gaps), ("questions", "Questions", questions),
                ("decisions", "Decisions", data.get("decisions")), ("wording", "Wording", data.get("wording")),
                ("notes", "Notes", data.get("notes"))]
    nav = "".join(f'<a href="#{k}">{v}</a>' for k, v, has in sections if has)
    nav += '<button type="button" id="todo" aria-pressed="false" style="margin-left:auto">Not done only</button>'

    body, out = [], [f"# {md(data['project'])}: build progress", "", f"Internal. Status on {data['as_of']}.", "",
                     f"How it was counted: {md(data['measure'])}", "",
                     f"Built: {'not recorded' if built is None else f'{built}%'}. Tested: "
                     f"{'not recorded' if tested is None else f'{tested}%'}.", ""]
    if caps:
        body.append('<h2 id="overview">Overview</h2>')
        layer = None
        for c in caps:
            if ids[c]["layer"] != layer:
                body.append(("</div></div>" if layer is not None else "") +
                            f'<div class="layer"><p>{esc(ids[c]["layer"])}</p><div class="caps">')
                layer = ids[c]["layer"]
            n = len([g for g in gaps if g["on"] == c or g["on"] in ids[c]["parts"]])
            body.append(f'<a class="cap" href="#{kit.anchor("cap-" + c)}"><b>{esc(ids[c]["name"])}</b>'
                        f'<span class="big" style="color:{_band(built_of[c])}">{_pct(built_of[c])}</span> <small>built'
                        f'{"" if tested_of[c] is None else f", {tested_of[c]}% tested"} &middot; {n} gap{"" if n == 1 else "s"}</small></a>')
        body.append('</div></div><p class="small">' + esc(data["measure"])
                    + (f" Parts with no figure, left out of the total: {missing}." if missing else "")
                    + (f" The total also leaves out: {esc(', '.join(left_names))}." if left else "") + "</p>")
        body.append('<h2 id="parts">Parts</h2>')
        out += ["## Parts", "", "| Id | Part | Built | Tested | Gaps and notes |", "|---|---|---|---|---|"]
        for c in caps:
            body.append(f'<h3 id="{kit.anchor("cap-" + c)}">{ref(c)}</h3>{gap_lines(c)}<div class="table"><table><tr><th>Part</th>'
                        '<th>Built</th><th>Tested</th><th>Test state</th><th>Gaps and notes</th></tr>')
            for p in ids[c]["parts"]:
                v = parts.get(p, {})
                body.append(f'<tr id="{kit.anchor("part-" + p)}" data-done="{1 if v.get("built") == 100 else 0}"><td>{esc(p)} {ref(p)}</td>'
                            f'<td class="num">{_bar(v.get("built"))}</td><td class="num">{_bar(v.get("tested"))}</td>'
                            f'<td>{test("capabilities", p)}</td><td>{esc(v.get("note", ""))}{gap_lines(p)}</td></tr>')
                note = "; ".join([v.get("note", "")] * bool(v.get("note")) + [g["text"] for g in gaps if g["on"] == p])
                out.append(f"| {md(p)} | {md(ids[p]['name'])} | {v.get('built', '-')} | {v.get('tested', '-')} | {md(note)} |")
            body.append("</table></div>")
        out.append("")
    if step_ids:
        body.append('<h2 id="journeys">Journeys</h2>')
        out += ["## Journeys", "", "| Step | Name | Status | Gaps and notes |", "|---|---|---|---|"]
        for j in models["journeys"]["journeys"]:
            mine = [s for s in step_ids if ids[s]["journey"] == j["id"]]
            body.append(f'<h3>{esc(j["name"])}</h3><div class="table"><table><tr><th>Step</th><th>Status</th>'
                        '<th>Test state</th><th>Gaps and notes</th></tr>')
            for s in mine:
                v = steps.get(s, {})
                body.append(f'<tr id="{kit.anchor("s-" + s)}" data-done="{1 if v.get("status") == "built" else 0}">'
                            f'<td>{ids[s]["no"]}. {ref(s)}</td><td>{_status(v.get("status"))}</td><td>{test("steps", s)}</td>'
                            f'<td>{esc(v.get("note", ""))}{gap_lines(s)}</td></tr>')
                note = "; ".join([v.get("note", "")] * bool(v.get("note")) + [g["text"] for g in gaps if g["on"] == s])
                out.append(f"| {md(s)} | {md(ids[s]['name'])} | {STATUS.get(v.get('status'), 'Not recorded')} | {md(note)} |")
            body.append("</table></div>")
        out.append("")

    def table(key, label, heads, rows, lines):
        body.append(f'<h2 id="{key}">{label}</h2><div class="table"><table><tr>' + "".join(f"<th>{h}</th>" for h in heads)
                    + "</tr>" + "".join(rows) + "</table></div>")
        out.extend([f"## {label}", ""] + [f"- {x}" for x in lines] + [""])
    if data.get("boxes"):
        table("boxes", "Architecture", ("Box", "Level", "Built", "Note"), [
            f'<tr><td>{ref(k)}</td><td>{esc(ids[k]["level"])}</td><td class="num">'
            f'{"planned" if v.get("planned") else _bar(v.get("built"))}</td><td>{esc(v.get("note", ""))}{gap_lines(k)}</td></tr>'
            for k, v in data["boxes"].items()],
            [f"{md(k)}: {'planned' if v.get('planned') else v.get('built', '-')} {md(v.get('note', ''))}" for k, v in data["boxes"].items()])
    if gaps:
        order = sorted(gaps, key=lambda g: SEVERITY.index(g["severity"]) if "severity" in g else 3)
        table("gaps", "Gaps", ("On", "Severity", "Gap"), [
            f'<tr><td>{ref(g["on"])}</td><td>{esc(g.get("severity", ""))}</td><td>{esc(g["text"])}</td></tr>' for g in order],
            [f"{md(ids[g['on']]['name'])}: {md(g['text'])}" for g in order])
    if questions:
        table("questions", "Open questions", ("No.", "Question", "On", "Until answered"), [
            f'<tr id="{kit.anchor("q-" + q["id"])}"><td>{esc(q["id"])}</td><td>{esc(q["text"])}</td><td>{ref(q["on"])}</td>'
            f'<td>{esc(q.get("until", ""))}</td></tr>' for q in questions],
            [f"{q['id']} ({md(ids[q['on']]['name'])}): {md(q['text'])}" for q in questions])
    if data.get("decisions"):
        order = sorted(data["decisions"], key=lambda d: d["date"], reverse=True)
        table("decisions", "Decisions", ("Date", "Decision", "On"), [
            f'<tr><td class="num">{esc(d["date"])}</td><td>{esc(d["text"])}</td><td>{ref(d["on"])}</td></tr>' for d in order],
            [f"{d['date']}: {md(d['text'])}" for d in order])
    if data.get("wording"):
        table("wording", "Wording that does not match the rules", ("The product says", "The rule says", "Reference"), [
            f'<tr><td>{esc(w["says"])}</td><td>{esc(w["rule"])}</td><td>{esc(w.get("ref", ""))}</td></tr>' for w in data["wording"]],
            [f"{md(w['says'])} Rule: {md(w['rule'])}" for w in data["wording"]])
    if data.get("notes"):
        body.append('<h2 id="notes">Notes</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in data["notes"]) + "</ul>")
        out += ["## Notes", ""] + [f"- {md(x)}" for x in data["notes"]] + [""]
    page = kit.page(f"{title} build progress", theme, header, nav, "".join(body),
                    "Internal. Do not share without the owner's approval.",
                    CSS, {}, TOGGLE,
                    "progress", dict(trace.get("maps", {}), **data.get("pages", {})))
    summary = (f"built {'not recorded' if built is None else f'{built}%'}, {len(parts)} of {len(all_parts)} parts and "
               f"{len(steps)} of {len(step_ids)} steps recorded, {len(gaps)} gaps, {len(questions)} questions")
    return page, "\n".join(out), summary


# ---------------------------------------------------------------- moving progress out of older models

def split(docs):
    target = docs / "progress" / "progress.json"
    if target.exists():
        raise ValueError(f"{target} exists; nothing is overwritten")
    models = read_models(docs)
    if not models:
        raise ValueError(f"no models under {docs}")
    p = {"project": "", "as_of": "", "measure": "", "parts": {}, "steps": {}, "boxes": {}, "gaps": [], "questions": [],
         "decisions": [], "wording": [], "not_in_total": [], "notes": []}
    measures, moved = [], 0
    for m in models.values():
        p["project"] = p["project"] or m.get("project", "")
        p["as_of"] = max(p["as_of"], m.get("as_of", "") or m.get("last_checked", {}).get("date", ""))
    questions = {}

    def question(q, on):
        if q["id"] not in questions:
            questions[q["id"]] = dict(q, on=on)
            p["questions"].append(questions[q["id"]])

    cap = models.get("capabilities")
    if cap:
        measures.append(cap.pop("measure", ""))
        taken = {x.get("id") for layer in cap["layers"] for c in layer["capabilities"] for x in [c] + c["parts"]}
        for layer in cap["layers"]:
            for c in layer["capabilities"]:
                for n, part in enumerate(c["parts"], 1):
                    if "id" not in part:
                        pid = f"{c['id']}.{n}"
                        while pid in taken:
                            pid += "x"
                        taken.add(pid)
                        part["id"] = pid
                    entry = {k: part.pop(k) for k in ("built", "note") if k in part}
                    if "built" in entry:
                        p["parts"][part["id"]] = entry
                        moved += 1
                    elif entry:
                        p["gaps"].append({"text": entry["note"], "on": part["id"]})
                p["gaps"] += [{"text": x, "on": c["id"]} for x in c.pop("risks", [])]
                if c.pop("in_total", True) is False:
                    p["not_in_total"].append(c["id"])
        for q in cap.pop("questions", []):
            on = q.pop("capability", "all")
            question(q, on)
        p["decisions"] += [{"date": d["date"], "text": d["text"], "on": d.get("capability", "all")}
                           for d in cap.pop("decisions", [])]
    jou = models.get("journeys")
    if jou:
        measures.append(jou.pop("measure", ""))
        texts = {q["id"]: q["text"] for q in jou.pop("questions", [])}
        p["wording"] = jou.pop("mismatches", [])
        for j in jou["journeys"]:
            for phase in j["phases"]:
                for s in phase["steps"]:
                    key = f"{j['id']}.{s['id']}"
                    if "status" in s:
                        p["steps"][key] = {"status": s.pop("status")}
                        moved += 1
                    p["gaps"] += [{"text": x, "on": key} for x in s.pop("warnings", []) + s.pop("open", [])]
                    for q in s.pop("questions", []):
                        question({"id": q, "text": texts.get(q, q)}, key)
        for q, text in texts.items():
            question({"id": q, "text": text}, "all")
    arch = models.get("architecture")
    if arch:
        p["notes"] += [f"{k['value']} {k['label']}" for k in arch.pop("kpis", [])]
        for lv in arch["levels"]:
            for node in lv["nodes"]:
                key = f"{lv['id']}/{node['id']}"
                entry = {k: node.pop(k) for k in ("built", "planned") if k in node}
                if entry:
                    p["boxes"][key] = entry
                    moved += 1
                p["gaps"] += [{"text": x, "on": key} for x in node.pop("open", [])]
    p["measure"] = " ".join(x for x in measures if x)[:600] or "Not stated: say how built and tested are counted."
    p = {k: v for k, v in p.items() if v}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(p, indent=1) + "\n", encoding="utf-8")
    for key, m in models.items():
        (docs / key / MODELS[key]).write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
    return (f"moved {moved} status entries, {len(p.get('gaps', []))} gaps and {len(p.get('questions', []))} questions "
            f"into {target}; rewrote {', '.join(MODELS[k] for k in models)}. Now give each capability a 'purpose' and each part 'does' and 'detail' "
            "line, and take old versions and rollout notes out of the models")


def main(argv):
    def fail(msgs):
        for m in msgs:
            print(f"gen_progress: {m}", file=sys.stderr)
        return 1
    usage = "usage: python3 gen_progress.py <docs/progress> [--theme theme.json] [--trace trace.json] | --split <docs>"
    if argv[:1] == ["--split"]:
        if len(argv) != 2:
            return fail([usage])
        try:
            print("gen_progress: " + split(Path(argv[1])))
        except ValueError as e:
            return fail([str(e)])
        except (KeyError, TypeError, AttributeError) as e:
            return fail([f"a model does not have the expected shape ({e}); nothing was written"])
        return 0
    got = kit.options(argv)
    if not got or got[3]:
        return fail([usage])
    folder, theme_file, trace_file, _ = got
    src = folder / "progress.json"
    if not src.is_file():
        return fail([f"no progress.json in {folder}; write it, or run --split on older models"])
    docs = folder.resolve().parent
    try:
        data, models = read_json(src), read_models(docs)
        ids = index(models)
        msgs = problems(data, ids)
        if msgs:
            return fail(msgs)
        theme, trace = kit.load(folder, theme_file), kit.add_maps(kit.load_trace(trace_file), folder)
        page, readme, summary = render(data, ids, theme, trace, models, docs)
        kit.write(folder, page, readme)
    except ValueError as e:
        return fail(str(e).split("\n"))
    print(f"gen_progress: {summary}; wrote {folder / 'index.html'} and {folder / 'README.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
