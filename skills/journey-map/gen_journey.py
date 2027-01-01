#!/usr/bin/env python3
"""User and customer journey map generator (standard library only, no network).

Usage: python3 gen_journey.py <docs folder> [--theme theme.json] [--trace trace.json] [--link-screens]

Reads <folder>/journey-map.json, checks it and writes <folder>/index.html (one self-contained page: one tab per
person, phases of numbered step cards with their screenshots, links between steps, a viewer that walks the
screens in order)
and <folder>/README.md. Prints the steps without a screen and the screenshots no step uses.
"""
import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("diagram_kit", Path(__file__).with_name("kit.py"))
kit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kit)
esc, md = kit.esc, kit.md

STATUS = {"built": "Built", "partial": "Part built", "designed": "Designed, not built", "none": "Not built"}


def problems(model):
    c = kit.Check()
    m = c.obj(model, "model", ("project", "as_of", "journeys"), ("intro", "links", "measure", "questions", "mismatches"))
    c.text(m, "project", "model", 60)
    c.text(m, "intro", "model", 300)
    c.text(m, "measure", "model", 300)
    if "as_of" in m and not kit.is_date(m["as_of"]):
        c.add("model", "'as_of' must look like 2026-01-31")
    c.links(m, "model")
    qids = set()
    for i, q in enumerate(c.items(m, "questions", "model", 60)):
        q = c.obj(q, f"questions[{i}]", ("id", "text"))
        c.text(q, "text", f"questions[{i}]", 300)
        qid = q.get("id")
        if not (isinstance(qid, str) and kit.ID.match(qid)) or qid in qids:
            c.add(f"questions[{i}]", "'id' must be unique, such as Q1")
        else:
            qids.add(qid)
    for i, x in enumerate(c.items(m, "mismatches", "model", 30)):
        x = c.obj(x, f"mismatches[{i}]", ("says", "rule"), ("ref",))
        for key, size in (("says", 200), ("rule", 200), ("ref", 30)):
            c.text(x, key, f"mismatches[{i}]", size)
    jids = set()
    for j in c.items(m, "journeys", "model", 8, 1):
        j = c.obj(j, "journey", ("id", "name", "who", "phases"))
        jid = j.get("id")
        where = f"journey '{jid}'"
        if not (isinstance(jid, str) and kit.ID.match(jid)) or jid in jids:
            c.add(where, "'id' must be unique letters, digits, '-' or '_'")
        else:
            jids.add(jid)
        c.text(j, "name", where, 40)
        c.text(j, "who", where, 240)
        ids, links, count = set(), [], 0
        for phase in c.items(j, "phases", where, 8, 1):
            phase = c.obj(phase, where + " phase", ("name", "steps"))
            c.text(phase, "name", where + " phase", 40)
            for s in c.items(phase, "steps", where + " phase", 12, 1):
                s = c.obj(s, where + " step", ("id", "name", "action", "status"),
                          ("screens", "ref", "actions", "questions", "open", "warnings", "next"))
                sid = s.get("id")
                at = f"{where}, step '{sid}'"
                count += 1
                if not (isinstance(sid, str) and kit.ID.match(sid)) or sid in ids:
                    c.add(at, "'id' must be unique in its journey")
                else:
                    ids.add(sid)
                c.text(s, "name", at, 60)
                c.text(s, "action", at, 240)
                c.text(s, "ref", at, 30)
                status = s.get("status")
                if "status" in s and not (isinstance(status, str) and status in STATUS):
                    c.add(at, f"'status' must be one of {', '.join(STATUS)}")
                for x in c.items(s, "screens", at, 4):
                    x = c.obj(x, at + " screen", ("file", "caption"), ("channel",))
                    c.text(x, "file", at + " screen", 160)
                    c.text(x, "caption", at + " screen", 80)
                    c.text(x, "channel", at + " screen", 30)
                if status == "none" and s.get("screens"):
                    c.add(at, "a 'none' step has no screens; if a related page exists, use 'partial' or explain in 'open'")
                c.lines(s, "actions", at, 6, 30)
                c.lines(s, "open", at, 4, 240)
                c.lines(s, "warnings", at, 4, 240)
                for q in c.items(s, "questions", at, 8):
                    if not (isinstance(q, str) and q in qids):
                        c.add(at, f"question '{q}' is not in the model's 'questions'")
                for n in c.items(s, "next", at, 4):
                    n = c.obj(n, at + " next", ("to",), ("when",))
                    c.text(n, "when", at + " next", 60)
                    if isinstance(n.get("to"), str):
                        links.append((at, n["to"]))
                    else:
                        c.add(at, "'next' needs 'to' as a step id in text")
        if count > 40:
            c.add(where, f"{count} steps; the limit is 40, so split the journey")
        for at, to in links:
            if to not in ids:
                c.add(at, f"'next' names step '{to}' which is not in this journey")
    return c.errs


def _steps(journey):
    return [s for phase in journey["phases"] for s in phase["steps"]]


def screen_files(model):
    return [x["file"] for j in model["journeys"] for s in _steps(j) for x in s.get("screens", [])]


CSS = """.who{color:var(--muted);max-width:80ch;margin:0 0 .8rem}
.legend{display:flex;gap:.5rem .9rem;flex-wrap:wrap;font-size:.82rem;margin:0 0 .6rem;align-items:center;color:var(--muted)}
.phase{background:var(--deep);border:1px solid var(--deep-line);border-radius:18px;padding:.9rem;margin:.9rem 0}
.phase>p{color:var(--hl);margin:0 0 .7rem .2rem;font-size:.74rem;font-weight:800;text-transform:uppercase;letter-spacing:.08em}
ol.steps{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(260px,100%),1fr));gap:.9rem}
.step{background:var(--panel);color:var(--ink);border-radius:14px;padding:.7rem;display:flex;flex-direction:column;gap:.5rem;position:relative;min-width:0}
.step:not(:last-child)::after{content:"\\203A";position:absolute;right:-.75rem;top:3.8rem;color:var(--hl);font-size:1.5rem;font-weight:800;line-height:1}
.step:target{outline:4px solid var(--accent)}.step h3{font-size:.95rem;margin:.15rem 0 0}.step p{margin:0;font-size:.85rem}
.sh{display:flex;gap:.55rem;align-items:flex-start}.num{flex:none;width:1.7rem;height:1.7rem;display:flex;align-items:center;justify-content:center;border-radius:50%;background:var(--accent);color:var(--accent-ink);font-size:.8rem;font-weight:800}
.pill{display:inline-block;border:1px solid var(--line);border-radius:20px;padding:.1rem .55rem;font-size:.72rem;font-weight:700;white-space:nowrap}
.s-built{background:#c1f0a8;color:#10260a;border-color:#c1f0a8}.s-partial{background:#ffe066;color:#1a1500;border-color:#ffe066}.s-designed{border:1.5px dashed #d1214f;color:var(--ink)}.s-none{background:#ffc9d6;color:#3d0512;border-color:#ffc9d6}.s-open{border-color:var(--link);color:var(--link)}
.more{display:grid;grid-template-columns:repeat(3,1fr);gap:.35rem}.more .shot span{display:none}
.ph{aspect-ratio:16/10;border-radius:10px;border:1px solid var(--line);background:var(--bg);display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:.4rem;font-size:.82rem;padding:.5rem;color:var(--muted)}
.ph.s-designed{border:2px dashed #d1214f;color:var(--ink)}.ph em{font-style:normal;border:1px solid currentColor;border-radius:6px;padding:0 .4rem;font-size:.72rem;margin:0 .15rem}
.note{border-left:4px solid var(--link);padding:.35rem .55rem;font-size:.8rem;background:var(--bg);border-radius:6px}.warn{border-left-color:#e5486d}
.trace{border-top:1px solid var(--line);padding-top:.5rem;margin-top:auto}.trace .chips+.chips{margin-top:.3rem}
.step p.next a{display:inline-block;padding:.25rem 0}
@media(max-width:640px){.step:not(:last-child)::after{content:""}}"""

# Show one journey at a time. Without scripts, every journey stays visible.
TABS = """<script>
(function(){
"use strict";
var secs=[].slice.call(document.querySelectorAll("section.journey")),btns=[].slice.call(document.querySelectorAll("#bar button")),
 kpis=[].slice.call(document.querySelectorAll(".kpis")),extra=document.getElementById("mismatches-block");
if(!secs.length)return;
var current="";
function show(id){current=id;secs.forEach(function(s){s.hidden=s.id!==id});kpis.forEach(function(k){k.hidden=k.getAttribute("data-j")!==id});
 btns.forEach(function(b){b.setAttribute("aria-pressed",String(b.getAttribute("data-j")===id))})}
function route(){var h="";try{h=decodeURIComponent(location.hash.slice(1))}catch(e){}
 var el=h&&document.getElementById(h),sec=el&&el.closest("section.journey");
 if(sec){if(sec.id!==current)show(sec.id);if(el!==sec)el.scrollIntoView({block:"start"});else window.scrollTo(0,0)}
 else{if(!current)show(secs[0].id);if(el)el.scrollIntoView()}}
btns.forEach(function(b){b.addEventListener("click",function(){var id=b.getAttribute("data-j");show(id);window.scrollTo(0,0);try{history.replaceState(null,"","#"+id)}catch(e){}})});
addEventListener("hashchange",route);route();
})();
</script>"""


def _trace_block(trace, key):
    step = trace["steps"].get(key)
    if not step:
        return ""
    caps = "".join(kit.page_link(trace, "capabilities", ("part-" if "." in c or trace["capabilities"].get(c, {}).get("part")
                   else "cap-") + c, trace["capabilities"].get(c, {}).get("name", c)) for c in step.get("caps", []))
    reqs = "".join(kit.page_link(trace, "capabilities", "req-" + r, r) for r in step.get("requirements", []))
    return (f'<div class="trace"><div class="chips">{caps}</div><div class="chips">{reqs}{kit.state_chip(step.get("state"))}'
            '</div></div>')


def render(model, theme, screens, folder, trace):
    title = theme["name"] or model["project"]
    qtext = {q["id"]: q["text"] for q in model.get("questions", [])}
    header = f'<div class="kicker">{esc(title)}</div><h1>Journey map</h1>'
    if model.get("intro"):
        header += f'<p>{esc(model["intro"])}</p>'
    header += f'<p>Status on {esc(model["as_of"])}.'
    links = [(x["label"], x["href"]) for x in model.get("links", [])] or [
        (label, trace["pages"][k]) for k, label in (("capabilities", "Capability map"), ("architecture", "Architecture"))
        if trace["pages"].get(k)]
    header += "".join(f' <a href="{esc(h)}">{esc(t)}</a>' for t, h in links) + "</p>"
    nav = "".join(f'<button type="button" data-j="j-{esc(j["id"])}" aria-pressed="false">{esc(j["name"])}</button>'
                  for j in model["journeys"])
    if model.get("mismatches"):
        nav += '<a href="#mismatches">Wording to fix</a>'
    body, out, bare = [], [f"# {md(model['project'])}: journey map", "", f"Status on {model['as_of']}.", ""], 0
    for j in model["journeys"]:
        order = _steps(j)
        num = {s["id"]: i + 1 for i, s in enumerate(order)}
        names = {s["id"]: s["name"] for s in order}
        opens = {q for s in order for q in s.get("questions", [])} | {o for s in order for o in s.get("open", [])}
        counts = [(len(order), "steps")] + [(sum(1 for s in order if s["status"] == k), v.lower()) for k, v in STATUS.items()] \
            + [(len(opens), "open decisions")]
        header += f'<div class="kpis" data-j="j-{esc(j["id"])}">' + "".join(
            f"<div><b>{n}</b>{esc(j['name'])}: {esc(t)}</div>" for n, t in counts if n or t == "steps") + "</div>"
        body.append(f'<section class="journey" id="j-{esc(j["id"])}"><h2>{esc(j["name"])} journey</h2><p class="who">{esc(j["who"])}</p>'
                    '<div class="legend">' + "".join(f'<span class="pill s-{k}">{v}</span>' for k, v in STATUS.items())
                    + "<span>Select a picture to see it whole, then use Previous and Next.</span></div>")
        out += [f"## {md(j['name'])}", "", md(j["who"]), ""]
        for phase in j["phases"]:
            body.append(f'<div class="phase"><p>{esc(phase["name"])}</p><ol class="steps">')
            out += [f"### {md(phase['name'])}", ""]
            for s in phase["steps"]:
                status, n = s["status"], num[s["id"]]
                label = STATUS[status]
                has_open = '<span class="pill s-open">Open</span>' if s.get("questions") or s.get("open") else ""
                ref = f'<span class="pill">{esc(s["ref"])}</span>' if s.get("ref") else ""
                body.append(f'<li class="step" id="s-{esc(j["id"])}.{esc(s["id"])}"><div class="sh"><span class="num">{n}</span>'
                            f'<h3>{esc(s["name"])}</h3></div><div class="chips"><span class="pill s-{status}">{label}</span>'
                            f'{has_open}{ref}</div>')
                shots = []
                for x in s.get("screens", []):
                    where = f' ({x["channel"]})' if x.get("channel") else ""
                    shots.append(kit.shot(screens, x, j["id"], f'Step {n}: {s["name"]}. {x["caption"]}{where}'))
                if shots:
                    body.append(shots[0] + (f'<div class="more">{"".join(shots[1:])}</div>' if len(shots) > 1 else ""))
                else:
                    bare += 1
                    acts = "".join(f"<em>{esc(a)}</em>" for a in s.get("actions", []))
                    head = "Designed, not built" if status == "designed" else "No screen"
                    body.append(f'<div class="ph s-{status if status == "designed" else "x"}"><b>{head}</b><div>{acts}</div></div>')
                body.append(f'<p>{esc(s["action"])}</p>')
                body += [f'<div class="note warn">{esc(x)}</div>' for x in s.get("warnings", [])]
                body += [f'<div class="note"><b>{esc(q)}</b> {esc(qtext[q])}</div>' for q in s.get("questions", [])]
                body += [f'<div class="note"><b>Open</b> {esc(x)}</div>' for x in s.get("open", [])]
                links_next = []
                for x in s.get("next", []):
                    when = f'{esc(x["when"])}: ' if x.get("when") else ""
                    links_next.append(f'{when}<a href="#s-{esc(j["id"])}.{esc(x["to"])}">{num[x["to"]]}. {esc(names[x["to"]])}</a>')
                if links_next:
                    body.append(f'<p class="next">&#8594; {"<br>&#8594; ".join(links_next)}</p>')
                body.append(_trace_block(trace, f'{j["id"]}.{s["id"]}') + "</li>")
                line = f"{n}. **{md(s['name'])}** ({label}): {md(s['action'])}"
                line += "".join(f" Warning: {md(x)}" for x in s.get("warnings", []))
                line += "".join(f" {q}: {md(qtext[q])}" for q in s.get("questions", []))
                line += "".join(f" Open: {md(x)}" for x in s.get("open", []))
                if s.get("next"):
                    line += " Next: " + ", ".join(
                        f"{num[x['to']]}" + (f" if {md(x['when'])}" if x.get("when") else "") for x in s["next"]) + "."
                out.append(line)
            out.append("")
            body.append("</ol></div>")
        body.append("</section>")
    if model.get("mismatches"):
        body.append('<h2 id="mismatches">Wording that does not match the rules</h2><div class="table"><table>'
                    '<tr><th>What the product says</th><th>What the rule says</th><th>Reference</th></tr>')
        out += ["## Wording that does not match the rules", "", "| The product says | The rule says | Reference |", "|---|---|---|"]
        for x in model["mismatches"]:
            body.append(f'<tr><td>{esc(x["says"])}</td><td>{esc(x["rule"])}</td><td>{esc(x.get("ref", ""))}</td></tr>')
            out.append(f"| {md(x['says'])} | {md(x['rule'])} | {md(x.get('ref', ''))} |")
        body.append("</table></div>")
        out.append("")
    foot = "Made from journey-map.json by gen_journey.py. No network requests. Click a screen, then use the arrow keys to walk the journey."
    if model.get("measure"):
        foot = f'Built status: {esc(model["measure"])} ' + foot
    page = kit.page(f"{title} journey map", theme, header, nav, "".join(body), foot, CSS, screens, TABS)
    used = {(Path(folder) / f).resolve() for f in screen_files(model)}
    shots_dir = Path(folder) / "screens"
    unused = sorted(p.name for p in shots_dir.rglob("*") if p.suffix.lower() in kit.IMAGES and p.resolve() not in used) \
        if shots_dir.is_dir() else []
    total = sum(len(_steps(j)) for j in model["journeys"])
    summary = f"{len(model['journeys'])} journeys, {total} steps, {bare} without a screen, {len(unused)} unused screenshots"
    if unused:
        summary += " (" + ", ".join(unused[:12]) + (", ..." if len(unused) > 12 else "") + ")"
    return page, "\n".join(out), summary


if __name__ == "__main__":
    sys.exit(kit.run(sys.argv[1:], "journey-map.json", problems, render, screen_files))
