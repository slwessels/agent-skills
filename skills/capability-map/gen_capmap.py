#!/usr/bin/env python3
"""Business capability map generator (standard library only, no network).

Usage: python3 gen_capmap.py <docs folder> [--theme theme.json] [--trace trace.json] [--link-screens]

Reads <folder>/capability-map.json, checks it, computes the build percentages and writes <folder>/index.html
(one self-contained page: clickable map, detail per capability, open questions, decisions, rules, key points)
and <folder>/README.md. Exits 1 with one message per fault and writes nothing when the model breaks a rule.
"""
import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("diagram_kit", Path(__file__).with_name("kit.py"))
kit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kit)
esc, md = kit.esc, kit.md


def problems(model):
    c = kit.Check()
    m = c.obj(model, "model", ("project", "as_of", "measure", "layers"),
              ("intro", "links", "decisions", "rules", "questions", "notes"))
    c.text(m, "project", "model", 60)
    c.text(m, "intro", "model", 300)
    c.text(m, "measure", "model", 300)
    if "as_of" in m and not kit.is_date(m["as_of"]):
        c.add("model", "'as_of' must look like 2026-01-31")
    c.links(m, "model")
    ids, total_caps = set(), 0
    for i, layer in enumerate(c.items(m, "layers", "model", 5, 1)):
        layer = c.obj(layer, f"layers[{i}]", ("name", "capabilities"))
        c.text(layer, "name", f"layers[{i}]", 40)
        for cap in c.items(layer, "capabilities", f"layers[{i}]", 12, 1):
            cap = c.obj(cap, f"layers[{i}] capability", ("id", "name", "parts"), ("in_total", "screens", "risks"))
            cid = cap.get("id")
            where = f"capability '{cid}'"
            total_caps += 1
            if not (isinstance(cid, str) and kit.ID.match(cid)) or cid == "all":
                c.add(where, "'id' must be letters, digits, '-' or '_' (not 'all')")
            elif cid in ids:
                c.add(where, "duplicate id")
            else:
                ids.add(cid)
            c.text(cap, "name", where, 40)
            if "in_total" in cap and not isinstance(cap["in_total"], bool):
                c.add(where, "'in_total' must be true or false")
            for part in c.items(cap, "parts", where, 10, 1):
                part = c.obj(part, where + " part", ("name", "built", "note"), ("id",))
                if "id" in part:
                    pid = part["id"]
                    if not (isinstance(pid, str) and kit.SUB_ID.match(pid)) or pid in ids:
                        c.add(where + " part", "a part 'id' must be unique among capabilities and parts")
                    else:
                        ids.add(pid)
                c.text(part, "name", where + " part", 60)
                c.text(part, "note", where + " part", 200)
                b = part.get("built")
                if "built" in part and not (isinstance(b, int) and not isinstance(b, bool) and 0 <= b <= 100):
                    c.add(where, "'built' must be a whole number from 0 to 100")
            for x in c.items(cap, "screens", where, 8):
                c.screen(x, where + " screen")
            c.lines(cap, "risks", where, 8, 240)
    if total_caps > 16:
        c.add("model", f"{total_caps} capabilities; the limit is 16 so the map stays one simple view")
    caps = {cap.get("id") for layer in model.get("layers", []) if isinstance(layer, dict)
            for cap in layer.get("capabilities", []) if isinstance(cap, dict) and isinstance(cap.get("id"), str)} \
        if isinstance(model.get("layers"), list) else set()
    ref = lambda d, where: (isinstance(d.get("capability"), str) and d["capability"] in caps | {"all"}) or c.add(
        where, f"'capability' must be a capability id or 'all', not '{d.get('capability')}'")
    for i, d in enumerate(c.items(m, "decisions", "model", 60)):
        d = c.obj(d, f"decisions[{i}]", ("date", "text", "capability"))
        c.text(d, "text", f"decisions[{i}]", 300)
        if "date" in d and not kit.is_date(d["date"]):
            c.add(f"decisions[{i}]", "'date' must look like 2026-01-31")
        ref(d, f"decisions[{i}]")
    for i, d in enumerate(c.items(m, "rules", "model", 60)):
        d = c.obj(d, f"rules[{i}]", ("text", "capability"))
        c.text(d, "text", f"rules[{i}]", 400)
        ref(d, f"rules[{i}]")
    seen = set()
    for i, d in enumerate(c.items(m, "questions", "model", 60)):
        d = c.obj(d, f"questions[{i}]", ("id", "text", "capability", "until"))
        c.text(d, "text", f"questions[{i}]", 300)
        c.text(d, "until", f"questions[{i}]", 160)
        qid = d.get("id")
        if not (isinstance(qid, str) and kit.ID.match(qid)) or qid in seen:
            c.add(f"questions[{i}]", "'id' must be unique, such as Q1")
        else:
            seen.add(qid)
        ref(d, f"questions[{i}]")
    c.lines(m, "notes", "model", 12, 300)
    return c.errs


def _caps(model):
    return [(layer, cap) for layer in model["layers"] for cap in layer["capabilities"]]


def _avg(values):
    return int(sum(values) / len(values) + 0.5) if values else 0


def screen_files(model):
    return [x["file"] for _, cap in _caps(model) for x in cap.get("screens", [])]


def _band(p):
    return "#5fcf6b" if p >= 80 else "#ffd43b" if p >= 60 else "#ff922b" if p >= 40 else "#ff6b8b"


def _ring(p):
    return (f'<svg width="54" height="54" viewBox="0 0 54 54" role="img" aria-label="{p}% built">'
            '<circle cx="27" cy="27" r="22" fill="none" stroke="currentColor" stroke-opacity=".18" stroke-width="6"/>'
            f'<circle cx="27" cy="27" r="22" fill="none" stroke="{_band(p)}" stroke-width="6" stroke-linecap="round" '
            f'stroke-dasharray="{p * 1.3823:.1f} 138.2" transform="rotate(-90 27 27)"/>'
            f'<text x="27" y="31" text-anchor="middle" font-size="13" font-weight="700" fill="currentColor">{p}%</text></svg>')


CSS = """.legend{display:flex;gap:1rem;flex-wrap:wrap;font-size:.82rem;color:var(--muted);margin-bottom:.8rem;align-items:center}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:.35rem;flex:none}
.layer{background:var(--deep);color:var(--deep-ink);border:1px solid var(--deep-line);border-radius:18px;padding:1rem;margin-bottom:.9rem}
.layer>p{margin:0 0 .7rem .2rem;font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:.75rem;color:var(--hl)}
.caps{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(260px,100%),1fr));gap:.8rem}
a.cap{display:block;background:var(--deep-card);color:var(--deep-ink);text-decoration:none;border:1px solid var(--deep-line);border-radius:14px;padding:.8rem .9rem;transition:transform .15s,border-color .15s}
a.cap:hover,a.cap:focus-visible{border-color:var(--hl);transform:translateY(-2px)}
.head{display:flex;gap:.8rem;align-items:center}.head b{font-size:1.02rem}.head h3{margin:0;font-size:1.2rem}.head small{display:block;color:var(--deep-muted);text-transform:uppercase;letter-spacing:.06em;font-size:.7rem}
.flag{display:inline-block;background:var(--accent);color:var(--accent-ink);font-size:.7rem;font-weight:700;border-radius:20px;padding:0 .55rem;margin-top:.25rem}
a.cap ul{list-style:none;padding:0;margin:.6rem 0 0;font-size:.82rem}a.cap li{display:flex;align-items:center;border-top:1px solid var(--deep-line);padding:.2rem 0}a.cap li b{margin-left:auto;padding-left:.5rem}
a.cap .cov{margin:.5rem 0 0;font-size:.76rem;color:var(--deep-muted)}
section.detail{margin-bottom:1.8rem}section.detail>.head{background:var(--deep);color:var(--deep-ink);border-radius:14px;padding:.8rem 1rem;margin-bottom:.5rem}
.head a.top{margin-left:auto;color:var(--hl);font-size:.85rem;min-height:40px;display:inline-flex;align-items:center}
.pct{white-space:nowrap}.pct .bar{display:inline-block;width:90px;height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin-right:.5rem}.pct .bar i{display:block;height:100%}
.box{border-left:5px solid var(--accent);background:var(--panel);border-radius:10px;padding:.55rem .9rem;margin-top:.7rem}.box h4{margin:0 0 .2rem;font-size:.8rem;text-transform:uppercase;letter-spacing:.05em}.box ul{margin:.2rem 0;padding-left:1.1rem}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:.6rem;margin-top:.7rem}
section.detail h4.sub{margin:1rem 0 .4rem}
@media(max-width:640px){.pct .bar{width:40px}}"""


def _req_table(trace, rids, jpage):
    rows = []
    for rid in rids:
        r = trace["requirements"][rid]
        steps = "".join(jpage(x) for x in r.get("steps", []))
        tests = "".join(f'<div><code>{esc(trace["tests"][i]["file"])}:{int(trace["tests"][i]["line"])}</code></div>'
                        for i in r.get("tests", []))
        why = f'<div>{esc(r["skip"])}</div>' if r.get("skip") else ""
        rows.append(f'<tr id="req-{esc(rid)}"><td><b>{esc(rid)}</b></td><td>{esc(r["text"])}</td>'
                    f'<td><div class="chips">{steps}</div></td><td>{kit.state_chip(r.get("state"))}{why}{tests}</td></tr>')
    return ('<div class="table"><table><tr><th>Id</th><th>Requirement</th><th>Journey steps</th><th>Test</th></tr>'
            + "".join(rows) + "</table></div>")


def render(model, theme, screens, folder, trace):
    caps = _caps(model)
    names = {cap["id"]: cap["name"] for _, cap in caps}
    name_of = lambda cid: "All" if cid == "all" else names[cid]
    pct = {cap["id"]: _avg([p["built"] for p in cap["parts"]]) for _, cap in caps}
    counted = [p["built"] for _, cap in caps if cap.get("in_total", True) for p in cap["parts"]]
    total = _avg(counted)
    qs = model.get("questions", [])
    parts = sum(len(cap["parts"]) for _, cap in caps)
    left = [name_of(cap["id"]) for _, cap in caps if not cap.get("in_total", True)]
    title = theme["name"] or model["project"]
    reqs_of = {}
    for _, cap in caps:
        keys = [cap["id"]] + [p["id"] for p in cap["parts"] if p.get("id")]
        reqs_of[cap["id"]] = [r for k in keys for r in trace["capabilities"].get(k, {}).get("requirements", [])
                              if r in trace["requirements"]]
    traced = any(reqs_of.values()) or bool(trace["capabilities"])

    def jpage(step):
        s = trace["steps"].get(step, {})
        return kit.page_link(trace, "journeys", "s-" + step, s.get("name", step))

    header = f'<div class="kicker">{esc(title)}</div><h1>Business capability map</h1>'
    if model.get("intro"):
        header += f'<p>{esc(model["intro"])}</p>'
    header += f'<p>Status on {esc(model["as_of"])}.'
    links = [(x["label"], x["href"]) for x in model.get("links", [])] or [
        (label, trace["pages"][k]) for k, label in (("journeys", "Journey map"), ("architecture", "Architecture"))
        if trace["pages"].get(k)]
    header += "".join(f' <a href="{esc(h)}">{esc(t)}</a>' for t, h in links) + "</p>"
    header += (f'<div class="kpis"><div><b>{total}%</b>built</div><div><b>{len(caps)}</b>capabilities, {parts} parts</div>'
               f'<div><b>{len(qs)}</b>open questions</div>')
    if traced:
        all_reqs = trace["requirements"].values()
        ran = sum(1 for r in all_reqs if r.get("state") == "passed")
        written = sum(1 for r in all_reqs if r.get("state") in ("passed", "failed", "written"))
        header += (f'<div><b>{len(all_reqs)}</b>requirements</div><div><b>{written}</b>with a test'
                   f'{f", {ran} passed" if ran else ""}</div>')
    header += "</div>"

    sections = [("map", "Map"), ("detail", "Detail")]
    for key, label in (("questions", "Open questions"), ("decisions", "Decisions"), ("rules", "Business rules"),
                       ("notes", "Key points")):
        if model.get(key):
            sections.append((key, label))
    nav = "".join(f'<a href="#{k}">{v}</a>' for k, v in sections)

    body = ['<h2 id="map">Capability map</h2><div class="legend">']
    body += [f'<span><i class="dot" style="background:{_band(p)}"></i>{t}</span>' for p, t in
             ((80, "80% or more"), (60, "60 to 79%"), (40, "40 to 59%"), (0, "under 40%"))]
    body.append("<span>Select a capability to see its parts, requirements and screens.</span></div>")
    number = {cap["id"]: i + 1 for i, (_, cap) in enumerate(caps)}
    for layer in model["layers"]:
        body.append(f'<div class="layer"><p>{esc(layer["name"])}</p><div class="caps">')
        for cap in layer["capabilities"]:
            cid = cap["id"]
            n = sum(1 for q in qs if q["capability"] == cid)
            flag = f'<span class="flag">{n} open question{"s" if n != 1 else ""}</span>' if n else ""
            body.append(f'<a class="cap" href="#cap-{esc(cid)}"><div class="head">{_ring(pct[cid])}'
                        f'<div><small>Capability {number[cid]}</small><b>{esc(cap["name"])}</b><br>{flag}</div></div><ul>')
            body += [f'<li><i class="dot" style="background:{_band(p["built"])}"></i>{esc(p["name"])}<b>{p["built"]}%</b></li>'
                     for p in cap["parts"]]
            body.append("</ul>")
            if traced:
                mine = reqs_of[cid]
                done = sum(1 for r in mine if trace["requirements"][r].get("state") in ("passed", "failed", "written"))
                body.append(f'<p class="cov">{len(mine)} requirement{"" if len(mine) == 1 else "s"}, {done} with a test</p>')
            body.append("</a>")
        body.append("</div></div>")
    note = f'Built: {esc(model["measure"])}'
    if left:
        note += f' The total leaves out: {esc(", ".join(left))}.'
    body.append(f'<p class="legend">{note}</p><h2 id="detail">Detail by capability</h2>')
    for layer, cap in caps:
        cid = cap["id"]
        body.append(f'<section class="detail" id="cap-{esc(cid)}"><div class="head">{_ring(pct[cid])}<div>'
                    f'<small>{esc(layer["name"])} &middot; Capability {number[cid]}</small><h3>{esc(cap["name"])}</h3></div>'
                    '<a class="top" href="#map">Back to map</a></div><div class="table"><table>'
                    '<tr><th>Part</th><th>Built</th><th>What is there</th></tr>')
        for p in cap["parts"]:
            anchor = f' id="part-{esc(p["id"])}"' if p.get("id") else ""
            num = f'{esc(p["id"])} ' if p.get("id") else ""
            body.append(f'<tr{anchor}><td>{num}{esc(p["name"])}</td><td class="pct"><span class="bar"><i style="width:{p["built"]}%;'
                        f'background:{_band(p["built"])}"></i></span>{p["built"]}%</td><td>{esc(p["note"])}</td></tr>')
        body.append("</table></div>")
        if reqs_of[cid]:
            body.append('<h4 class="sub">Requirements and tests</h4>' + _req_table(trace, reqs_of[cid], jpage))
        elif traced:
            why = trace["capabilities"].get(cid, {}).get("skip")
            body.append(f'<div class="box"><h4>No requirement</h4>{esc(why or "None is recorded for this capability.")}</div>')
        if cap.get("screens"):
            body.append('<div class="shots">' + "".join(kit.shot(screens, x, "cap-" + cid) for x in cap["screens"]) + "</div>")
        mine = [q for q in qs if q["capability"] == cid]
        if mine:
            body.append('<div class="box"><h4>Open questions</h4><ul>' + "".join(
                f'<li><a href="#q-{esc(q["id"])}">{esc(q["id"])}</a> {esc(q["text"])}</li>' for q in mine) + "</ul></div>")
        if cap.get("risks"):
            body.append('<div class="box"><h4>Risks and defects</h4><ul>' + "".join(
                f"<li>{esc(x)}</li>" for x in cap["risks"]) + "</ul></div>")
        body.append("</section>")

    def table(key, label, heads, rows):
        body.append(f'<h2 id="{key}">{label}</h2><div class="table"><table><tr>' + "".join(f"<th>{h}</th>" for h in heads)
                    + "</tr>" + "".join(rows) + "</table></div>")
    if qs:
        table("questions", "Open questions", ("No.", "Question", "Capability", "Until answered"), [
            f'<tr id="q-{esc(q["id"])}"><td>{esc(q["id"])}</td><td>{esc(q["text"])}</td><td>{esc(name_of(q["capability"]))}</td>'
            f'<td>{esc(q["until"])}</td></tr>' for q in qs])
    if model.get("decisions"):
        table("decisions", "Decisions", ("Date", "Decision", "Capability"), [
            f'<tr><td>{esc(d["date"])}</td><td>{esc(d["text"])}</td><td>{esc(name_of(d["capability"]))}</td></tr>'
            for d in sorted(model["decisions"], key=lambda d: d["date"], reverse=True)])
    if model.get("rules"):
        table("rules", "Business rules", ("Capability", "Rule"), [
            f'<tr><td>{esc(name_of(d["capability"]))}</td><td>{esc(d["text"])}</td></tr>' for d in model["rules"]])
    if model.get("notes"):
        body.append('<h2 id="notes">Key points</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in model["notes"]) + "</ul>")

    page = kit.page(f"{title} capability map", theme, header, nav, "".join(body),
                    "Made from capability-map.json by gen_capmap.py. No network requests.", CSS, screens)

    out = [f"# {md(model['project'])}: business capability map", "", f"Status on {model['as_of']}. Built in total: {total}%.",
           "", f"Built: {md(model['measure'])}", ""]
    for layer, cap in caps:
        out += [f"## {md(cap['name'])} ({md(layer['name'])}, {pct[cap['id']]}%)", "", "| Part | Built | What is there |", "|---|---|---|"]
        out += [f"| {md(p['name'])} | {p['built']}% | {md(p['note'])} |" for p in cap["parts"]]
        out.append("")
        if cap.get("risks"):
            out += ["Risks and defects:", ""] + [f"- {md(x)}" for x in cap["risks"]] + [""]
    for key, label, line in (
            ("questions", "Open questions", lambda q: f"{q['id']} ({md(name_of(q['capability']))}): {md(q['text'])} Until answered: {md(q['until'])}"),
            ("decisions", "Decisions", lambda d: f"{d['date']} ({md(name_of(d['capability']))}): {md(d['text'])}"),
            ("rules", "Business rules", lambda d: f"{md(name_of(d['capability']))}: {md(d['text'])}"),
            ("notes", "Key points", md)):
        if model.get(key):
            out += [f"## {label}", ""] + [f"- {line(x)}" for x in model[key]] + [""]
    return page, "\n".join(out), f"{len(caps)} capabilities, {parts} parts, {total}% built"


if __name__ == "__main__":
    sys.exit(kit.run(sys.argv[1:], "capability-map.json", problems, render, screen_files))
