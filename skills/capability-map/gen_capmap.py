#!/usr/bin/env python3
"""Business capability map generator (standard library only, no network).

Usage: python3 gen_capmap.py <docs folder> [--theme theme.json] [--trace trace.json] [--link-screens]

A pure reference: what the business must be able to do, in the agreed design, built or not. No progress, open
questions or history; those live in progress.json (build-progress skill).
Reads <folder>/capability-map.json, checks it and writes <folder>/index.html and <folder>/README.md. The page is
one self-contained file: a map of layers with a box per capability, and a view per capability that opens from its
box, with its parts, what is inside each, rules, requirements and screens. Each screen links to the journey step
that shows it (../journeys/journey-map.json); a broken or one-sided link fails the run. --check writes nothing.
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
    ids, targets, total_caps = set(), set(), 0
    for i, layer in enumerate(c.items(m, "layers", "model", 5, 1)):
        layer = c.obj(layer, f"layers[{i}]", ("name", "capabilities"))
        c.text(layer, "name", f"layers[{i}]", 40)
        for cap in c.items(layer, "capabilities", f"layers[{i}]", 12, 1):
            cap = c.obj(cap, f"layers[{i}] capability", ("id", "name", "purpose", "parts"), ("screens", "flow"),
                        ("in_total", "risks"))
            cid = cap.get("id")
            where = f"capability '{cid}'"
            total_caps += 1
            if not (isinstance(cid, str) and kit.ID.match(cid)) or cid == "all":
                c.add(where, "'id' must be letters, digits, '-' or '_' (not 'all')")
            elif cid in ids:
                c.add(where, "duplicate id")
            else:
                ids.add(cid)
                targets.add(cid)
            c.text(cap, "name", where, 40)
            c.text(cap, "purpose", where, 120)
            own = set()
            for part in c.items(cap, "parts", where, 10, 1):
                part = c.obj(part, where + " part", ("id", "name", "does", "detail"), ("screens",), ("built", "note"))
                at = f"{where} part '{part.get('id')}'"
                c.text(part, "name", at, 60)
                c.text(part, "does", at, 300)
                if "id" in part:
                    pid = part["id"]
                    if not (isinstance(pid, str) and kit.SUB_ID.match(pid)) or pid in ids:
                        c.add(where + " part", "a part 'id' must be unique among capabilities and parts")
                    else:
                        ids.add(pid)
                        targets.add(pid)
                        own.add(pid)
                for box in c.items(part, "detail", at, 8, 1):
                    box = c.obj(box, at + " detail", ("name", "text"))
                    c.text(box, "name", at + " detail", 40)
                    c.text(box, "text", at + " detail", 200)
                for x in c.items(part, "screens", at, 8):
                    c.screen(x, at + " screen", ("step", "no_step"))
            for x in c.items(cap, "screens", where, 8):
                c.screen(x, where + " screen", ("step", "no_step"))
            for step in c.items(cap, "flow", where, 8):
                step = c.obj(step, where + " flow", ("name", "part"))
                c.text(step, "name", where + " flow", 40)
                if "part" in step and step["part"] not in own:
                    c.add(where + " flow", f"'part' must be a part of this capability, not '{step.get('part')}'")
    if total_caps > 16:
        c.add("model", f"{total_caps} capabilities; the limit is 16 so the map stays one simple view")
    for i, d in enumerate(c.items(m, "rules", "model", 120)):
        d = c.obj(d, f"rules[{i}]", ("text", "capability"))
        c.text(d, "text", f"rules[{i}]", 400)
        if not (isinstance(d.get("capability"), str) and d["capability"] in targets | {"all"}):
            c.add(f"rules[{i}]", f"'capability' must be a capability id, a part id or 'all', not '{d.get('capability')}'")
    c.lines(m, "notes", "model", 12, 300)
    return c.errs


def _caps(model):
    return [(layer, cap) for layer in model["layers"] for cap in layer["capabilities"]]


def screen_files(model):
    return [x["file"] for _, cap in _caps(model) for box in [cap] + cap["parts"] for x in box.get("screens", [])]


# One tint per layer, laid over the theme's dark block colour so that the block's text stays readable.
TINTS = ("#1d9fc9", "#6b6be0", "#9a6ad6", "#2a9d8f", "#c77d2e")

CSS = """[hidden]{display:none!important}
.bar2{display:flex;gap:1rem;flex-wrap:wrap;align-items:center;margin-bottom:.9rem;color:var(--muted);font-size:.9rem}
.bar2 h2{margin:0;color:var(--ink)}.bar2 .end{margin-left:auto;display:flex;gap:.6rem}
.btn{display:inline-flex;align-items:center;min-height:40px;padding:.3rem .9rem;border:1px solid var(--link);border-radius:8px;background:transparent;color:var(--link);cursor:pointer;text-decoration:none;font-weight:700;font-size:.88rem}
.btn[aria-pressed=true]{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.band{display:grid;grid-template-columns:3rem minmax(0,1fr);gap:.8rem;padding:.8rem;margin-bottom:.9rem;border-radius:16px;color:var(--deep-ink);background:var(--deep);border:1px solid var(--tint)}
.band,.head{background-image:linear-gradient(var(--wash),var(--wash))}
.band>h3{margin:0;writing-mode:vertical-rl;transform:rotate(180deg);text-align:center;align-self:stretch;font-size:.9rem;text-transform:uppercase;letter-spacing:.14em}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(230px,100%),1fr));gap:.7rem;align-content:start}
a.tile{display:flex;flex-direction:column;gap:.35rem;min-height:8.5rem;padding:.8rem .9rem;border-radius:12px;background:var(--deep-card);color:var(--deep-ink);border:2px solid var(--deep-line);text-decoration:none}
a.tile:hover,a.tile:focus-visible{border-color:var(--hl)}
.tile strong{font-size:1.05rem;line-height:1.25}.tile small{color:var(--deep-muted);font-size:.86rem}
.tile .n{align-self:flex-start;font-size:.78rem;border:1px solid var(--deep-line);border-radius:6px;padding:0 .45rem;color:var(--deep-muted)}
.tile .go{margin-top:auto;font-size:.8rem;font-weight:700;color:var(--hl)}
.subs{display:none;gap:.3rem}.subs span{display:flex;gap:.5rem;border:1px solid var(--deep-line);border-radius:7px;padding:.25rem .5rem;font-size:.82rem}
.subs i{font-style:normal;color:var(--hl);min-width:1.9rem}.show .subs{display:grid}
.head{padding:1rem 1.2rem;margin-bottom:.9rem;border-radius:16px;color:var(--deep-ink);background-color:var(--deep);border:1px solid var(--tint)}
.head small{color:var(--hl);text-transform:uppercase;letter-spacing:.12em}.head h2{margin:.2rem 0;color:inherit}.head p{margin:0;color:var(--deep-muted)}
.flow{display:flex;flex-wrap:wrap;gap:.4rem;list-style:none;padding:0;margin:.9rem 0 0}.flow li{display:flex;align-items:center;gap:.4rem}
.flow li+li::before{content:"\\2192";color:var(--hl)}
.flow a{display:inline-flex;align-items:center;gap:.45rem;min-height:40px;padding:.2rem .8rem;border:1px solid var(--deep-line);border-radius:20px;background:var(--deep-card);color:var(--deep-ink);text-decoration:none;font-size:.9rem}
.flow i{font-style:normal;font-size:.75rem;color:var(--hl)}
.parts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(420px,100%),1fr));gap:.9rem;align-items:start}
.part,.whole{background:var(--deep);color:var(--deep-ink);border:1px solid var(--deep-line);border-radius:16px;padding:1rem}
.part:target{outline:3px solid var(--accent)}.whole{margin-top:.9rem}
.part .hd{display:flex;gap:.8rem;align-items:flex-start}.part .id{background:var(--accent);color:var(--accent-ink);border-radius:8px;padding:.15rem .55rem;font-weight:800}
.part h3{margin:0;font-size:1.15rem}.part .hd p{margin:.2rem 0 0;color:var(--deep-muted);font-size:.92rem}
.boxes{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(190px,100%),1fr));gap:.5rem;margin-top:.8rem}
.box{background:var(--deep-card);border:1px solid var(--deep-line);border-radius:10px;padding:.55rem .7rem}.box b{display:block;font-size:.92rem}.box span{font-size:.84rem;color:var(--deep-muted)}
.part h4,.whole h4{margin:.9rem 0 .3rem;font-size:.75rem;text-transform:uppercase;letter-spacing:.1em;color:var(--hl)}.part ul,.whole ul{margin:0;padding-left:1.1rem;font-size:.88rem}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:.6rem}
.shots figure{margin:0;display:flex;flex-direction:column;gap:.25rem}.shots .shot img{aspect-ratio:auto;height:120px}
.shots figure>a{display:inline-flex;align-items:center;min-height:32px;color:var(--hl);font-size:.8rem;font-weight:700}
.view h4.sub{margin:1rem 0 .4rem}
@media(max-width:640px){.band{grid-template-columns:1fr}.band>h3{writing-mode:horizontal-tb;transform:none;text-align:left}a.tile{min-height:0}}"""

# One view at a time, chosen by the address after '#'. Without scripts every view is on the page, one under another.
VIEWS = """<script>
(function(){
"use strict";
var map=document.getElementById("map-view"),views=[].slice.call(document.querySelectorAll("section.view")),toggle=document.getElementById("toggle");
function route(){var h="";try{h=decodeURIComponent(location.hash.slice(1))}catch(e){}
 var at=h&&document.getElementById(h),view=at&&at.closest("section.view");
 map.hidden=!!view;views.forEach(function(v){v.hidden=v!==view});
 if(at&&at!==view&&at!==map&&h!=="map")at.scrollIntoView({block:"start"});else window.scrollTo(0,0)}
toggle.addEventListener("click",function(){var on=map.classList.toggle("show");toggle.setAttribute("aria-pressed",String(on))});
document.addEventListener("keydown",function(e){if(e.key==="Escape"&&map.hidden&&!document.body.classList.contains("lbopen"))location.hash="map"});
addEventListener("hashchange",route);route();
})();
</script>"""


def _count(n, one, many):
    return f"{n} {one if n == 1 else many}"


def _req_table(trace, rids, jpage):
    rows = []
    for rid in rids:
        r = trace["requirements"][rid]
        steps = "".join(jpage(x) for x in r.get("steps", []))
        rows.append(f'<tr id="{kit.anchor("req-" + rid)}"><td><b>{esc(rid)}</b></td><td>{esc(r["text"])}</td>'
                    f'<td><div class="chips">{steps}</div></td></tr>')
    return ('<div class="table"><table><tr><th>Id</th><th>Requirement</th><th>Journey steps</th></tr>'
            + "".join(rows) + "</table></div>")


def render(model, theme, screens, folder, trace):
    caps = _caps(model)
    names = {cap["id"]: cap["name"] for _, cap in caps}
    names.update({p["id"]: f'{p["id"]} {p["name"]}' for _, cap in caps for p in cap["parts"]})
    names["all"] = "All"
    rules = model.get("rules", [])
    rules_of = {key: [r for r in rules if r["capability"] == key] for key in names}
    parts = sum(len(cap["parts"]) for _, cap in caps)
    title = theme["name"] or model["project"]
    reqs_of = {}
    for _, cap in caps:
        keys = [cap["id"]] + [p["id"] for p in cap["parts"]]
        reqs_of[cap["id"]] = [r for k in keys for r in trace["capabilities"].get(k, {}).get("requirements", [])
                              if r in trace["requirements"]]
    links = trace.get("screens")

    def jpage(step):
        s = trace["steps"].get(step, {})
        return kit.page_link(trace, "journeys", "s-" + step, s.get("name", step))

    def shots(items, group):
        out = []
        for x in items:
            back = ""
            if links and x.get("step"):
                back = kit.page_link(trace, "journeys", "s-" + x["step"],
                                     f'Journey: {links["steps"][x["step"]]} \u203a', "step-link")
            out.append(f'<figure>{kit.shot(screens, x, group)}{back}</figure>')
        return f'<div class="shots">{"".join(out)}</div>'

    def bullets(found):
        return "<ul>" + "".join(f'<li>{esc(r["text"])}</li>' for r in found) + "</ul>"

    def tint(i):
        colour = TINTS[i % len(TINTS)]
        return f' style="--tint:{colour};--wash:{colour}2e"'

    header = f'<div class="kicker">{esc(title)}</div><h1>Business capability map</h1>'
    if model.get("intro"):
        header += f'<p>{esc(model["intro"])}</p>'
    header += kit.extra_links(model, trace.get("maps", {}))

    sections = [("map", "Map")]
    sections += [(k, label) for k, label in (("rules", "Business rules"), ("notes", "Key points")) if model.get(k)]
    nav = "".join(f'<a href="#{k}">{v}</a>' for k, v in sections)

    number = {cap["id"]: i + 1 for i, (_, cap) in enumerate(caps)}
    body = [f'<div id="map-view"><div class="bar2" id="map"><h2>Capability map</h2><span>{_count(len(caps), "capability", "capabilities")}, '
            f'{_count(parts, "part", "parts")}. Open a box for its detail.</span><span class="end">'
            '<button type="button" class="btn" id="toggle" aria-pressed="false">Show parts on the map</button></span></div>']
    for i, layer in enumerate(model["layers"]):
        body.append(f'<div class="band"{tint(i)}><h3>{esc(layer["name"])}</h3><div class="tiles">')
        for cap in layer["capabilities"]:
            cid = cap["id"]
            subs = "".join(f'<span><i>{esc(p["id"])}</i>{esc(p["name"])}</span>' for p in cap["parts"])
            body.append(f'<a class="tile" href="#{kit.anchor("cap-" + cid)}"><span class="n">{number[cid]}</span>'
                        f'<strong>{esc(cap["name"])}</strong><small>{esc(cap["purpose"])}</small>'
                        f'<span class="subs">{subs}</span><span class="go">Open detail &#8250;</span></a>')
        body.append("</div></div>")
    if rules:
        body.append('<h2 id="rules">Business rules</h2><div class="table"><table><tr><th>Where</th><th>Rule</th></tr>'
                    + "".join(f'<tr><td>{esc(names[d["capability"]])}</td><td>{esc(d["text"])}</td></tr>' for d in rules)
                    + "</table></div>")
    if model.get("notes"):
        body.append('<h2 id="notes">Key points</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in model["notes"]) + "</ul>")
    body.append("</div>")

    layer_at = {cap["id"]: i for i, layer in enumerate(model["layers"]) for cap in layer["capabilities"]}
    for at, (layer, cap) in enumerate(caps):
        cid = cap["id"]
        go = [(caps[i][1], label) for i, label in ((at - 1, "Previous"), (at + 1, "Next")) if 0 <= i < len(caps)]
        turn = "".join(f'<a class="btn" href="#{kit.anchor("cap-" + x["id"])}" title="{esc(x["name"])}">{label}</a>'
                       for x, label in go)
        body.append(f'<section class="view" id="{kit.anchor("cap-" + cid)}"><div class="bar2"><a class="btn" href="#map">'
                    f'&#8249; Back to map</a><span>Map &#8250; {esc(layer["name"])} &#8250; {esc(cap["name"])}</span>'
                    f'<span class="end">{turn}</span></div><div class="head"{tint(layer_at[cid])}><small>{esc(layer["name"])} &middot; '
                    f'Capability {number[cid]}</small><h2>{esc(cap["name"])}</h2><p>{esc(cap["purpose"])}</p>')
        if cap.get("flow"):
            body.append('<ol class="flow">' + "".join(
                f'<li><a href="#{kit.anchor("part-" + s["part"])}">{esc(s["name"])}<i>{esc(s["part"])}</i></a></li>'
                for s in cap["flow"]) + "</ol>")
        body.append('</div><div class="parts">')
        for p in cap["parts"]:
            body.append(f'<article class="part" id="{kit.anchor("part-" + p["id"])}"><div class="hd"><span class="id">{esc(p["id"])}</span>'
                        f'<div><h3>{esc(p["name"])}</h3><p>{esc(p["does"])}</p></div></div><div class="boxes">'
                        + "".join(f'<div class="box"><b>{esc(b["name"])}</b><span>{esc(b["text"])}</span></div>'
                                  for b in p["detail"]) + "</div>")
            if rules_of[p["id"]]:
                body.append("<h4>Rules</h4>" + bullets(rules_of[p["id"]]))
            if p.get("screens"):
                body.append("<h4>Screens</h4>" + shots(p["screens"], "cap-" + cid))
            body.append("</article>")
        body.append("</div>")
        if rules_of[cid] or cap.get("screens"):
            body.append('<div class="whole">')
            if rules_of[cid]:
                body.append("<h4>Business rules for the whole capability</h4>" + bullets(rules_of[cid]))
            if cap.get("screens"):
                body.append("<h4>Screens</h4>" + shots(cap["screens"], "cap-" + cid))
            body.append("</div>")
        if reqs_of[cid]:
            body.append('<h4 class="sub">Requirements</h4>' + _req_table(trace, reqs_of[cid], jpage))
        body.append("</section>")

    page = kit.page(f"{title} capability map", theme, header, nav, "".join(body),
                    f"Reference as of {esc(model['as_of'])}.", CSS, screens, VIEWS,
                    "capabilities", trace.get("maps"))

    out = [f"# {md(model['project'])}: business capability map", "", f"Reference as of {model['as_of']}.", ""]
    for layer, cap in caps:
        out += [f"## {md(cap['name'])} ({md(layer['name'])})", "", md(cap["purpose"]), "", "| Part | What it does |", "|---|---|"]
        out += [f"| {md(p['id'])} {md(p['name'])} | {md(p['does'])} |" for p in cap["parts"]]
        out.append("")
        for p in cap["parts"]:
            out += [f"### {md(p['id'])} {md(p['name'])}", ""] + [f"- **{md(b['name'])}**: {md(b['text'])}" for b in p["detail"]] + [""]
    if rules:
        out += ["## Business rules", ""] + [f"- {md(names[d['capability']])}: {md(d['text'])}" for d in rules] + [""]
    if model.get("notes"):
        out += ["## Key points", ""] + [f"- {md(x)}" for x in model["notes"]] + [""]
    return page, "\n".join(out), f"{len(caps)} capabilities, {parts} parts"


if __name__ == "__main__":
    sys.exit(kit.run(sys.argv[1:], "capability-map.json", problems, render, screen_files))
