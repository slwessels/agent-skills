#!/usr/bin/env python3
"""Business capability map generator (standard library only, no network).

Usage: python3 gen_capmap.py <docs folder> [--theme theme.json] [--trace trace.json] [--link-screens]

A pure reference: what the business must be able to do, in the agreed design, built or not. No progress, open
questions or history; those live in progress.json (build-progress skill).
Reads <folder>/capability-map.json, checks it and writes <folder>/index.html (one self-contained page: clickable
map, detail per capability with its parts, requirements, rules and screens) and <folder>/README.md.
Exits 1 with one message per fault and writes nothing when the model breaks a rule.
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
    m = c.obj(model, "model", ("project", "as_of", "layers"), ("intro", "links", "rules", "notes"),
              ("measure", "decisions", "questions"))
    c.text(m, "project", "model", 60)
    c.text(m, "intro", "model", 300)
    if "as_of" in m and not kit.is_date(m["as_of"]):
        c.add("model", "'as_of' must look like 2026-01-31")
    c.links(m, "model")
    ids, caps, total_caps = set(), set(), 0
    for i, layer in enumerate(c.items(m, "layers", "model", 5, 1)):
        layer = c.obj(layer, f"layers[{i}]", ("name", "capabilities"))
        c.text(layer, "name", f"layers[{i}]", 40)
        for cap in c.items(layer, "capabilities", f"layers[{i}]", 12, 1):
            cap = c.obj(cap, f"layers[{i}] capability", ("id", "name", "parts"), ("screens",), ("in_total", "risks"))
            cid = cap.get("id")
            where = f"capability '{cid}'"
            total_caps += 1
            if not (isinstance(cid, str) and kit.ID.match(cid)) or cid == "all":
                c.add(where, "'id' must be letters, digits, '-' or '_' (not 'all')")
            elif cid in ids:
                c.add(where, "duplicate id")
            else:
                ids.add(cid)
                caps.add(cid)
            c.text(cap, "name", where, 40)
            for part in c.items(cap, "parts", where, 10, 1):
                part = c.obj(part, where + " part", ("id", "name"), ("does",), ("built", "note"))
                c.text(part, "name", where + " part", 60)
                c.text(part, "does", where + " part", 300)
                if "id" in part:
                    pid = part["id"]
                    if not (isinstance(pid, str) and kit.SUB_ID.match(pid)) or pid in ids:
                        c.add(where + " part", "a part 'id' must be unique among capabilities and parts")
                    else:
                        ids.add(pid)
            for x in c.items(cap, "screens", where, 8):
                c.screen(x, where + " screen")
    if total_caps > 16:
        c.add("model", f"{total_caps} capabilities; the limit is 16 so the map stays one simple view")
    for i, d in enumerate(c.items(m, "rules", "model", 60)):
        d = c.obj(d, f"rules[{i}]", ("text", "capability"))
        c.text(d, "text", f"rules[{i}]", 400)
        if not (isinstance(d.get("capability"), str) and d["capability"] in caps | {"all"}):
            c.add(f"rules[{i}]", f"'capability' must be a capability id or 'all', not '{d.get('capability')}'")
    c.lines(m, "notes", "model", 12, 300)
    return c.errs


def _caps(model):
    return [(layer, cap) for layer in model["layers"] for cap in layer["capabilities"]]


def screen_files(model):
    return [x["file"] for _, cap in _caps(model) for x in cap.get("screens", [])]


CSS = """.legend{font-size:.85rem;color:var(--muted);margin-bottom:.8rem}
.layer{background:var(--deep);color:var(--deep-ink);border:1px solid var(--deep-line);border-radius:18px;padding:1rem;margin-bottom:.9rem}
.layer>p{margin:0 0 .7rem .2rem;font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:.75rem;color:var(--hl)}
.caps{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(260px,100%),1fr));gap:.8rem}
a.cap{display:block;background:var(--deep-card);color:var(--deep-ink);text-decoration:none;border:1px solid var(--deep-line);border-radius:14px;padding:.8rem .9rem;transition:transform .15s,border-color .15s}
a.cap:hover,a.cap:focus-visible{border-color:var(--hl);transform:translateY(-2px)}
.head{display:flex;gap:.8rem;align-items:center}.head b{font-size:1.02rem}.head h3{margin:0;font-size:1.2rem}.head small{display:block;color:var(--deep-muted);text-transform:uppercase;letter-spacing:.06em;font-size:.7rem}
.no{flex:none;width:2.4rem;height:2.4rem;border-radius:50%;display:flex;align-items:center;justify-content:center;background:var(--accent);color:var(--accent-ink);font-weight:800}
a.cap ul{list-style:none;padding:0;margin:.6rem 0 0;font-size:.84rem}a.cap li{display:flex;gap:.5rem;border-top:1px solid var(--deep-line);padding:.22rem 0}a.cap li span{color:var(--deep-muted);min-width:2.2rem}
a.cap .cov{margin:.5rem 0 0;font-size:.76rem;color:var(--deep-muted)}
section.detail{margin-bottom:1.8rem}section.detail>.head{background:var(--deep);color:var(--deep-ink);border-radius:14px;padding:.8rem 1rem;margin-bottom:.5rem}
.head a.top{margin-left:auto;color:var(--hl);font-size:.85rem;min-height:40px;display:inline-flex;align-items:center}
.box{border-left:5px solid var(--accent);background:var(--panel);border-radius:10px;padding:.55rem .9rem;margin-top:.7rem}.box h4{margin:0 0 .2rem;font-size:.8rem;text-transform:uppercase;letter-spacing:.05em}.box ul{margin:.2rem 0;padding-left:1.1rem}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:.6rem;margin-top:.7rem}
section.detail h4.sub{margin:1rem 0 .4rem}"""


def _req_table(trace, rids, jpage):
    rows = []
    for rid in rids:
        r = trace["requirements"][rid]
        steps = "".join(jpage(x) for x in r.get("steps", []))
        rows.append(f'<tr id="req-{esc(rid)}"><td><b>{esc(rid)}</b></td><td>{esc(r["text"])}</td>'
                    f'<td><div class="chips">{steps}</div></td></tr>')
    return ('<div class="table"><table><tr><th>Id</th><th>Requirement</th><th>Journey steps</th></tr>'
            + "".join(rows) + "</table></div>")


def render(model, theme, screens, folder, trace):
    caps = _caps(model)
    names = {cap["id"]: cap["name"] for _, cap in caps}
    name_of = lambda cid: "All" if cid == "all" else names[cid]
    rules = model.get("rules", [])
    parts = sum(len(cap["parts"]) for _, cap in caps)
    title = theme["name"] or model["project"]
    reqs_of = {}
    for _, cap in caps:
        keys = [cap["id"]] + [p["id"] for p in cap["parts"]]
        reqs_of[cap["id"]] = [r for k in keys for r in trace["capabilities"].get(k, {}).get("requirements", [])
                              if r in trace["requirements"]]
    total_reqs = sum(len(v) for v in reqs_of.values())

    def jpage(step):
        s = trace["steps"].get(step, {})
        return kit.page_link(trace, "journeys", "s-" + step, s.get("name", step))

    header = f'<div class="kicker">{esc(title)}</div><h1>Business capability map</h1>'
    if model.get("intro"):
        header += f'<p>{esc(model["intro"])}</p>'
    links = [(x["label"], x["href"]) for x in model.get("links", [])] or [
        (label, trace["pages"][k]) for k, label in (("journeys", "Journey map"), ("architecture", "Architecture"))
        if trace["pages"].get(k)]
    if links:
        header += "<p>" + " &middot; ".join(f'<a href="{esc(h)}">{esc(t)}</a>' for t, h in links) + "</p>"
    header += f'<div class="kpis"><div><b>{len(caps)}</b>capabilities</div><div><b>{parts}</b>parts</div>'
    if total_reqs:
        header += f'<div><b>{total_reqs}</b>requirements</div>'
    header += "</div>"

    sections = [("map", "Map"), ("detail", "Detail")]
    sections += [(k, label) for k, label in (("rules", "Business rules"), ("notes", "Key points")) if model.get(k)]
    nav = "".join(f'<a href="#{k}">{v}</a>' for k, v in sections)

    body = ['<h2 id="map">Capability map</h2><p class="legend">Select a capability to see its parts, requirements, rules and screens.</p>']
    number = {cap["id"]: i + 1 for i, (_, cap) in enumerate(caps)}
    for layer in model["layers"]:
        body.append(f'<div class="layer"><p>{esc(layer["name"])}</p><div class="caps">')
        for cap in layer["capabilities"]:
            cid = cap["id"]
            body.append(f'<a class="cap" href="#cap-{esc(cid)}"><div class="head"><span class="no">{number[cid]}</span>'
                        f'<b>{esc(cap["name"])}</b></div><ul>')
            body += [f'<li><span>{esc(p["id"])}</span>{esc(p["name"])}</li>' for p in cap["parts"]]
            body.append("</ul>")
            if reqs_of[cid]:
                n = len(reqs_of[cid])
                body.append(f'<p class="cov">{n} requirement{"" if n == 1 else "s"}</p>')
            body.append("</a>")
        body.append("</div></div>")
    body.append('<h2 id="detail">Detail by capability</h2>')
    for layer, cap in caps:
        cid = cap["id"]
        body.append(f'<section class="detail" id="cap-{esc(cid)}"><div class="head"><span class="no">{number[cid]}</span><div>'
                    f'<small>{esc(layer["name"])}</small><h3>{esc(cap["name"])}</h3></div>'
                    '<a class="top" href="#map">Back to map</a></div><div class="table"><table>'
                    '<tr><th>Part</th><th>What it does</th></tr>')
        body += [f'<tr id="part-{esc(p["id"])}"><td>{esc(p["id"])} {esc(p["name"])}</td><td>{esc(p.get("does", ""))}</td></tr>'
                 for p in cap["parts"]]
        body.append("</table></div>")
        if reqs_of[cid]:
            body.append('<h4 class="sub">Requirements</h4>' + _req_table(trace, reqs_of[cid], jpage))
        mine = [r for r in rules if r["capability"] == cid]
        if mine:
            body.append('<div class="box"><h4>Business rules</h4><ul>' + "".join(
                f'<li>{esc(r["text"])}</li>' for r in mine) + "</ul></div>")
        if cap.get("screens"):
            body.append('<div class="shots">' + "".join(kit.shot(screens, x, "cap-" + cid) for x in cap["screens"]) + "</div>")
        body.append("</section>")
    if rules:
        body.append('<h2 id="rules">Business rules</h2><div class="table"><table><tr><th>Capability</th><th>Rule</th></tr>'
                    + "".join(f'<tr><td>{esc(name_of(d["capability"]))}</td><td>{esc(d["text"])}</td></tr>' for d in rules)
                    + "</table></div>")
    if model.get("notes"):
        body.append('<h2 id="notes">Key points</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in model["notes"]) + "</ul>")

    page = kit.page(f"{title} capability map", theme, header, nav, "".join(body),
                    f"Reference as of {esc(model['as_of'])}.", CSS, screens)

    out = [f"# {md(model['project'])}: business capability map", "", f"Reference as of {model['as_of']}.", ""]
    for layer, cap in caps:
        out += [f"## {md(cap['name'])} ({md(layer['name'])})", "", "| Part | What it does |", "|---|---|"]
        out += [f"| {md(p['id'])} {md(p['name'])} | {md(p.get('does', ''))} |" for p in cap["parts"]]
        out.append("")
    if rules:
        out += ["## Business rules", ""] + [f"- {md(name_of(d['capability']))}: {md(d['text'])}" for d in rules] + [""]
    if model.get("notes"):
        out += ["## Key points", ""] + [f"- {md(x)}" for x in model["notes"]] + [""]
    return page, "\n".join(out), f"{len(caps)} capabilities, {parts} parts"


if __name__ == "__main__":
    sys.exit(kit.run(sys.argv[1:], "capability-map.json", problems, render, screen_files))
