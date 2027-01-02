#!/usr/bin/env python3
"""Architecture docs generator (standard library only).

Usage: python3 gen_arch.py <docs folder> [--theme theme.json] [--trace trace.json] [--link-screens]

Reads <folder>/architecture.json (a model with no coordinates), checks it and writes <folder>/index.html (one
self-contained page: select a box to zoom into it; the page places the boxes to fit the screen it is on)
and <folder>/README.md. <folder>/theme.json (optional) styles the page; see kit.py. Screenshots are embedded
in the page unless --link-screens is given. --check only checks the model and writes nothing. Prints counts. Exits 1 with one message per fault and writes nothing if the model
breaks a rule. The same model always gives the same bytes.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("diagram_kit", Path(__file__).with_name("kit.py"))
THEME = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(THEME)
_spec = importlib.util.spec_from_file_location("diagram_schema", Path(__file__).with_name("schema_view.py"))
SCHEMA = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(SCHEMA)

KINDS = ("person", "system", "container", "component", "external", "store")
MIDDLE = ("system", "container", "component")
MAX_NODES, MAX_EDGES, MAX_LABEL_WORDS, MAX_PERSON_OUT = 12, 15, 4, 2
SPLIT = "split into drill-down views by container"

# ---------------------------------------------------------------- model check

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
COORD_KEYS = {"x", "y", "w", "h", "width", "height", "points", "position", "pos", "left", "top", "coords",
              "coordinates", "lb"}
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
SHA_RE = re.compile(r"^[0-9a-f]{7,64}$")


def _keys(d, required, optional, where, errs, progress=()):
    for k in d:
        if k in COORD_KEYS:
            errs.append(f"{where}: '{k}' is a coordinate; the model holds no coordinates, the generator places everything")
        elif k in progress:
            errs.append(f"{where}: '{k}' is progress, not reference: move it to progress.json (build-progress skill, --split)")
        elif k not in required and k not in optional:
            errs.append(f"{where}: unknown key '{k}'")
    for k in required:
        if k not in d:
            errs.append(f"{where}: missing key '{k}'")


def _text(d, key, where, errs, maxlen, nl=False, empty=False):
    """Check d[key] is a clean string. Returns it, or None when it is absent or bad."""
    if key not in d:
        return None
    v = d[key]
    if not isinstance(v, str):
        errs.append(f"{where}: '{key}' must be text")
        return None
    if not v.strip() and not empty:
        errs.append(f"{where}: '{key}' must not be empty")
        return None
    if CTRL.search(v) or (not nl and "\n" in v):
        errs.append(f"{where}: '{key}' has a control character or line break")
        return None
    if len(v) > maxlen:
        errs.append(f"{where}: '{key}' is {len(v)} characters; the limit is {maxlen}")
        return None
    return v


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validate(model):
    """One message per fault; [] when the model is sound."""
    if not isinstance(model, dict):
        return ["architecture.json must hold one object"]
    errs = []
    _keys(model, ("project", "depth", "last_checked", "levels"), ("intro", "links"), "model", errs, ("kpis",))
    links = model.get("links", [])
    if not isinstance(links, list) or len(links) > 6 or not all(
            isinstance(x, dict) and set(x) == {"label", "href"} and isinstance(x["label"], str) and 0 < len(x["label"]) <= 40
            and THEME.safe_href(x["href"]) for x in links):
        errs.append("model: 'links' is at most 6 items of {label, href (relative or https)}")
    _text(model, "project", "model", errs, 60)
    _text(model, "intro", "model", errs, 300)
    depth = model.get("depth")
    if "depth" in model and (not _int(depth) or not 1 <= depth <= 4):
        errs.append("model: 'depth' must be a whole number from 1 to 4")
        depth = None
    lc = model.get("last_checked")
    if "last_checked" in model:
        if not isinstance(lc, dict):
            errs.append("model: 'last_checked' must be an object with 'commit' and 'date'")
        else:
            _keys(lc, ("commit", "date"), (), "last_checked", errs)
            c, d = lc.get("commit"), lc.get("date")
            if "commit" in lc and not (isinstance(c, str) and SHA_RE.match(c)):
                errs.append("last_checked: 'commit' must be a git commit id (7 to 64 lowercase hex characters)")
            if "date" in lc and not THEME.is_date(d):
                errs.append("last_checked: 'date' must look like 2026-12-09")
    levels = model.get("levels")
    if "levels" not in model:
        return errs
    if not isinstance(levels, list) or not levels:
        return errs + ["model: 'levels' must be a list with at least one level"]
    good = {}  # id -> level dict for levels with sound ids and numbers
    for i, lv in enumerate(levels):
        where = f"levels[{i}]"
        if not isinstance(lv, dict):
            errs.append(f"{where}: must be an object")
            continue
        lid = lv.get("id")
        if isinstance(lid, str) and ID_RE.match(lid):
            where = f"level '{lid}'"
        _keys(lv, ("id", "title", "level", "nodes", "edges"), ("parent",), where, errs)
        if "id" in lv:
            if not (isinstance(lid, str) and ID_RE.match(lid)):
                errs.append(f"{where}: 'id' must be letters, digits, '-' or '_' (at most 40)")
            elif lid in good or any(isinstance(o, dict) and o is not lv and o.get("id") == lid
                                    for o in levels[:i]):
                errs.append(f"{where}: duplicate level id '{lid}'")
        _text(lv, "title", where, errs, 40)
        num = lv.get("level")
        if "level" in lv:
            if not _int(num) or not 1 <= num <= 4:
                errs.append(f"{where}: 'level' must be a whole number from 1 to 4")
            elif num == 4 and depth is not None and depth < 4:
                errs.append(f"{where}: level 4 is only allowed at depth 4 (the depth is {depth})")
            elif depth is not None and num > depth:
                errs.append(f"{where}: level {num} is above the depth {depth}")
        ids = _check_nodes(lv, where, errs)
        _check_edges(lv, ids, where, errs)
        if isinstance(lid, str) and ID_RE.match(lid) and _int(num) and 1 <= num <= 4 and lid not in good:
            good[lid] = lv
    _check_tree(levels, good, errs)
    if depth is not None and depth >= 3:
        _check_every_box_opens(good, depth, errs)
    return errs


def _check_nodes(lv, where, errs):
    ids = set()
    nodes = lv.get("nodes")
    if "nodes" not in lv:
        return ids
    if not isinstance(nodes, list) or not nodes:
        errs.append(f"{where}: 'nodes' must be a list with at least one node")
        return ids
    for j, n in enumerate(nodes):
        w = f"{where}, nodes[{j}]"
        if not isinstance(n, dict):
            errs.append(f"{w}: must be an object")
            continue
        nid = n.get("id")
        if isinstance(nid, str) and ID_RE.match(nid):
            w = f"{where}, node '{nid}'"
        _keys(n, ("id", "kind", "name", "type", "purpose", "sources"),
              ("drill_to", "screens", "capabilities", "no_code", "schema", "groups"), w, errs, ("built", "planned", "open"))
        _check_extras(n, w, errs)
        if "id" in n:
            if not (isinstance(nid, str) and ID_RE.match(nid)):
                errs.append(f"{w}: 'id' must be letters, digits, '-' or '_' (at most 40)")
            elif nid in ids:
                errs.append(f"{where}: duplicate node id '{nid}'")
            else:
                ids.add(nid)
        if "kind" in n and n["kind"] not in KINDS:
            errs.append(f"{w}: 'kind' must be one of {', '.join(KINDS)}")
        _text(n, "name", w, errs, 40)
        _text(n, "type", w, errs, 50)
        _text(n, "purpose", w, errs, 600, nl=True)
        _text(n, "no_code", w, errs, 200)
        if "no_code" in n and (n.get("kind") != "component" or lv.get("level") != 3 or "drill_to" in n):
            errs.append(f"{w}: 'no_code' is only for a level 3 component that has no 'drill_to'")
        if "sources" in n:
            s = n["sources"]
            if not isinstance(s, list) or not all(isinstance(x, str) and x.strip() and len(x) <= 120
                                                  and not CTRL.search(x) and "\n" not in x for x in s):
                errs.append(f"{w}: 'sources' must be a list of file names or paths (text, at most 120 characters)")
        if "drill_to" in n and not isinstance(n["drill_to"], str):
            errs.append(f"{w}: 'drill_to' must be a level id")
    return ids


def _check_extras(n, w, errs):
    caps = n.get("capabilities", [])
    if not isinstance(caps, list) or len(caps) > 12 or not all(isinstance(x, str) and THEME.SUB_ID.match(x) for x in caps):
        errs.append(f"{w}: 'capabilities' is at most 12 capability or part ids")
    sc = n.get("screens", [])
    if not isinstance(sc, list) or len(sc) > 8 or not all(
            isinstance(x, dict) and set(x) == {"file", "caption"} and all(isinstance(v, str) and v.strip() for v in x.values())
            and len(x["caption"]) <= 80 for x in sc):
        errs.append(f"{w}: 'screens' is at most 8 items of {{file, caption (80 characters)}}")


def _check_edges(lv, ids, where, errs):
    edges = lv.get("edges")
    if "edges" not in lv:
        return
    if not isinstance(edges, list):
        errs.append(f"{where}: 'edges' must be a list")
        return
    seen = set()
    for j, e in enumerate(edges):
        w = f"{where}, edges[{j}]"
        if not isinstance(e, dict):
            errs.append(f"{w}: must be an object")
            continue
        a, b = e.get("from"), e.get("to")
        if isinstance(a, str) and isinstance(b, str):
            w = f"{where}, edge '{a} -> {b}'"
        _keys(e, ("from", "to", "label"), (), w, errs)
        for end in ("from", "to"):
            if end in e and not isinstance(e[end], str):
                errs.append(f"{w}: '{end}' must be a node id")
            elif end in e and e[end] not in ids:
                errs.append(f"{w}: names node '{e[end]}' which does not exist in this level")
        if isinstance(a, str) and a == b:
            errs.append(f"{w}: joins '{a}' to itself")
        if isinstance(a, str) and isinstance(b, str):
            if (a, b) in seen:
                errs.append(f"{w}: listed twice; merge parallel edges into one label")
            seen.add((a, b))
        label = _text(e, "label", w, errs, 40, empty=True)
        if label is not None and len(label.split()) > MAX_LABEL_WORDS:
            errs.append(f"{w}: label has {len(label.split())} words; the limit is {MAX_LABEL_WORDS} words, verb first")


def _check_tree(levels, good, errs):
    ones = [i for i, lv in good.items() if lv["level"] == 1]
    if len(ones) != 1:
        errs.append(f"model: there must be exactly one level 1 (found {len(ones)})")
    for lid, lv in good.items():
        p = lv.get("parent")
        where = f"level '{lid}'"
        if "parent" in lv and not isinstance(p, str):
            errs.append(f"{where}: 'parent' must be a level id")
        elif lv["level"] == 1 and "parent" in lv:
            errs.append(f"{where}: level 1 has no parent")
        elif lv["level"] > 1 and p is None:
            errs.append(f"{where}: level {lv['level']} needs a 'parent' (the level it is drilled from)")
        elif p is not None and p not in good:
            errs.append(f"{where}: parent '{p}' does not exist")
        elif p is not None and lv["level"] != good[p]["level"] + 1:
            errs.append(f"{where}: level {lv['level']} must be one more than its parent's level {good[p]['level']}")
    for lid, lv in good.items():
        for n in lv.get("nodes", []) if isinstance(lv.get("nodes"), list) else []:
            t = n.get("drill_to") if isinstance(n, dict) else None
            if isinstance(t, str):
                nid = n.get("id")
                if t not in good:
                    errs.append(f"level '{lid}', node '{nid}': drill_to '{t}' is not a level in this model")
                elif good[t].get("parent") != lid:
                    errs.append(f"level '{lid}', node '{nid}': drill_to '{t}' is not a child level of this level")
    if len(ones) == 1:
        seen, todo = set(), [ones[0]]
        while todo:
            cur = todo.pop()
            if cur in seen:
                continue
            seen.add(cur)
            for n in good[cur].get("nodes", []) if isinstance(good[cur].get("nodes"), list) else []:
                t = n.get("drill_to") if isinstance(n, dict) else None
                if isinstance(t, str) and t in good and good[t].get("parent") == cur:
                    todo.append(t)
        for lid in good:
            if lid not in seen:
                errs.append(f"level '{lid}' cannot be reached by drilling down from level 1")


def _check_every_box_opens(good, depth, errs):
    """The design below is never dropped in silence. Every container and data store opens its components; at
    depth 4 every component opens its code or says why it cannot, and each container reaches some code."""
    def nodes(lv, kinds):
        found = lv.get("nodes") if isinstance(lv.get("nodes"), list) else []
        return [n for n in found if isinstance(n, dict) and n.get("kind") in kinds]
    if depth == 4 and not any(lv["level"] == 4 for lv in good.values()):
        errs.append("model: depth is 4 but there is no level 4 (code) view; write the code level")
    for lid, lv in good.items():
        if lv["level"] == 2:
            for n in nodes(lv, ("container", "store")):
                where = f"level '{lid}', node '{n.get('id')}'"
                below = good.get(n.get("drill_to")) if isinstance(n.get("drill_to"), str) else None
                if "drill_to" not in n:
                    errs.append(f"{where}: every container and data store opens its components "
                                "('drill_to' a level 3 view)")
                elif below:
                    inside = nodes(below, ("component",))
                    if not inside:
                        errs.append(f"{where}: its level 3 view '{n['drill_to']}' holds no component")
                    elif depth == 4 and not any("drill_to" in c for c in inside):
                        errs.append(f"{where}: none of its components opens code; write at least one level 4 view")
        elif lv["level"] == 3 and depth == 4:
            for n in nodes(lv, ("component",)):
                if "drill_to" not in n and "no_code" not in n:
                    errs.append(f"level '{lid}', node '{n.get('id')}': at depth 4 a component opens its code "
                                "('drill_to' a level 4 view) or says why it cannot ('no_code')")


def load_checked(model):
    """The model itself when it is sound, else ValueError with every message."""
    errs = validate(model)
    if errs:
        raise ValueError("\n".join(errs))
    return model


# ---------------------------------------------------------------- rules for one level

def _rule_faults(nodes, edges):
    out = []
    if len(nodes) > MAX_NODES:
        out.append(f"{len(nodes)} nodes in one level (limit {MAX_NODES}); {SPLIT}")
    if len(edges) > MAX_EDGES:
        out.append(f"{len(edges)} edges in one level (limit {MAX_EDGES}); {SPLIT}")
    for p in sorted(n["id"] for n in nodes if n.get("kind") == "person"):
        k = sum(1 for e in edges if e["from"] == p)
        if k > MAX_PERSON_OUT:
            out.append(f"person '{p}' has {k} outgoing edges (limit {MAX_PERSON_OUT}); combine them into one edge")
    return out


def problems(model, generated=()):
    """Every fault: the model rules first, then the size limits of each level. Views drawn from a database
    schema are as large as the schema's groups, so the line limit is not theirs."""
    errs = validate(model)
    if errs:
        return errs
    return [f"level '{lv['id']}': {m}" for lv in model["levels"] if lv["id"] not in generated
            for m in _rule_faults(lv["nodes"], lv["edges"])]


# ---------------------------------------------------------------- the page

def _ordered(model):
    return sorted(range(len(model["levels"])), key=lambda i: (model["levels"][i]["level"], i))


def _page_data(model, trace, cards=None):
    levels, order = {}, []
    for idx in _ordered(model):
        lv = model["levels"][idx]
        nodes = []
        for src in lv["nodes"]:
            d = {"id": src["id"], "k": src["kind"], "name": src["name"], "type": src["type"],
                 "d": src["purpose"], "srcs": src["sources"]}
            if src.get("drill_to"):
                d["to"] = src["drill_to"]
            if src.get("no_code"):
                d["nocode"] = src["no_code"]
            if "screens" in src:
                d["screens"] = src["screens"]
            if src.get("capabilities"):
                d["caps"] = [_cap_ref(trace, c) for c in src["capabilities"]]
            nodes.append(d)
        edges = [{"a": e["from"], "b": e["to"], "l": e["label"]} for e in lv["edges"]]
        levels[lv["id"]] = {"title": lv["title"], "level": lv["level"], "parent": lv.get("parent"),
                            "nodes": nodes, "edges": edges}
        if cards and lv["id"] in cards:
            levels[lv["id"]]["tables"] = cards[lv["id"]]
            for d in nodes:
                d["k"] = "table"
        order.append(lv["id"])
    for lid in {levels[c]["parent"] for c in (cards or {})}:
        for d in levels[lid]["nodes"]:
            d["k"] = "group"
    return {"project": model["project"], "depth": model["depth"], "order": order, "levels": levels}


def _cap_ref(trace, cid):
    """A capability named on a box: its name, its address on the capability map and the state of its tests."""
    t = trace["capabilities"].get(cid, {})
    href = trace["pages"].get("capabilities")
    if href:
        href = f"{href.split('#')[0]}#{THEME.anchor(('part-' if t.get('part') else 'cap-') + cid)}"
    return {"name": t.get("name", cid), "href": href, "reqs": len(t.get("requirements", []))}


def screen_files(model):
    return sorted({x["file"] for lv in model["levels"] for n in lv["nodes"] for x in n.get("screens", [])})


CSS = """.layout{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:1.1rem;align-items:start}
.stage{background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden;scroll-margin-top:4.2rem}
.stage .title{padding:.8rem 1rem 0}.stage .title h2{margin:0;font-size:1.3rem}.stage .title p{margin:.2rem 0 0;color:var(--muted);font-size:.88rem}
#dia{padding:.5rem}#dia svg{display:block;width:100%;height:auto}
.zoomout{transition:transform .3s ease-in,opacity .3s ease-in}.zoomin{animation:zin .3s ease-out}
@keyframes zin{from{transform:scale(.86);opacity:0}to{transform:none;opacity:1}}
@media(prefers-reduced-motion:reduce){.zoomin{animation:none}}
svg .node{cursor:pointer;outline:none}svg .node .box{stroke-width:2}svg .node.go:hover .box{stroke-width:4;stroke:var(--mark)}
svg .node:hover .box{filter:brightness(1.08)}svg .node:focus-visible .box,svg .node.sel .box{stroke:var(--mark);stroke-width:4}
svg .edge{fill:none;stroke:var(--edge);stroke-width:1.6}svg .elab{font-size:11.5px;fill:var(--ink)}svg .elabbg{fill:var(--panel);stroke:var(--line)}
aside{display:flex;flex-direction:column;gap:.8rem}
.card{background:var(--panel);border:1px solid var(--line);border-top:3px solid var(--accent);border-radius:12px;padding:.75rem .9rem}
.card h3{margin:0 0 .35rem;font-size:1rem}.card h4{margin:.7rem 0 .25rem;font-size:.76rem;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.card p{margin:.25rem 0;font-size:.88rem}.card ul{margin:.2rem 0;padding-left:1.1rem;font-size:.84rem}.small{color:var(--muted);font-size:.82rem}
.levels{display:grid;grid-template-columns:repeat(auto-fit,minmax(60px,1fr));gap:4px;margin:.3rem 0 .5rem}
.levels button,.levels span{font-size:.72rem;text-align:center;padding:.4rem .1rem;border-radius:6px;border:1px solid var(--line);background:var(--bg);color:var(--muted);min-height:40px}
.levels button{cursor:pointer;color:var(--ink)}.levels [aria-current]{background:var(--deep);color:var(--hl);border-color:var(--deep);font-weight:700}
.btn{display:inline-flex;align-items:center;min-height:40px;padding:.3rem .9rem;border:0;border-radius:8px;background:var(--accent);color:var(--accent-ink);font-weight:700;cursor:pointer}
.link{background:none;border:0;padding:.3rem 0;color:var(--link);cursor:pointer;text-align:left;text-decoration:underline}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:.5rem}
.key{display:flex;flex-wrap:wrap;gap:.35rem .8rem;font-size:.78rem;color:var(--muted)}.key i{display:inline-block;width:14px;height:11px;border-radius:3px;margin-right:.3rem;border:1px solid var(--line)}
.tcards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(330px,100%),1fr));gap:.7rem;padding:0 .7rem .7rem;align-items:start}
.tcard{border:1px solid var(--line);border-radius:10px;padding:.6rem .7rem;min-width:0;scroll-margin-top:7.5rem}.tcard.sel{border-color:var(--mark);box-shadow:0 0 0 2px var(--mark)}
.tcard h3{margin:0 0 .4rem;font-size:1rem}.tcard p{margin:.3rem 0;font-size:.85rem}.tcard th,.tcard td{padding:.3rem .45rem;font-size:.8rem}.tcard .table table{min-width:0}
.tcard .link{padding:0}.tcard summary{cursor:pointer;font-size:.82rem;min-height:32px;padding-top:.4rem}.tcard h4{margin:.5rem 0 .2rem;font-size:.75rem}.tcard ul{margin:0;padding-left:1.1rem;font-size:.78rem}
.key1{display:inline-block;border:1px solid var(--line);border-radius:5px;padding:0 .3rem;margin-right:.3rem;font-size:.7rem;font-weight:700}
@media(max-width:980px){.layout{grid-template-columns:minmax(0,1fr)}}"""

SCRIPT = r"""<script type="application/json" id="data">@@DATA@@</script>
<script>
(function(){
"use strict";
var D=JSON.parse(document.getElementById("data").textContent),V=D.levels,P=window.diagramPictures;
var $=function(i){return document.getElementById(i)};
var KIND={person:"Person",system:"Software system",container:"Container",component:"Component",external:"Outside system",store:"Data store",group:"Table group",table:"Table"};
var reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
var cur=null,curSel=null,nodes={},timer=null;
function esc(s){return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;")}
function has(o,k){return Object.prototype.hasOwnProperty.call(o,k)}
function parentNode(id){var p=V[id].parent;if(!p)return null;var l=V[p].nodes;for(var i=0;i<l.length;i++)if(l[i].to===id)return l[i];return null}
function trail(id){var o=[];while(id){o.unshift(id);id=V[id].parent}return o}
function hash(l,n){return "#"+l+(n?":"+n:"")}

/* what one level shows: its own boxes, and for a drilled level the neighbours of the box it opens */
function scene(id){
 var v=V[id],pn=parentNode(id),own={},list=[],edges=[],inside=0;
 v.nodes.forEach(function(n){own[n.id]=1;var out=n.k==="person"?"top":n.k==="external"?"bottom":"mid";
  list.push({id:n.id,n:n,row:out});if(out==="mid")inside++});
 v.edges.forEach(function(e){edges.push({a:e.a,b:e.b,l:e.l})});
 if(pn){var up=V[v.parent],at={};up.nodes.forEach(function(n){at[n.id]=n});
  up.edges.forEach(function(e){var other=e.a===pn.id?e.b:e.b===pn.id?e.a:null;if(!other||!at[other]||own[other])return;
   /* a level that names its own people or outside systems has said which ones matter here */
   var k=at[other].k;if(v.nodes.some(function(n){return n.name===at[other].name||((k==="person"||k==="external")&&n.k===k)}))return;
   var caller=e.b===pn.id,gid="nb:"+other;
   if(!nodes[gid]){var g={id:gid,n:at[other],ghost:v.parent,row:caller?"top":"bottom"};nodes[gid]=g;list.push(g)}
   edges.push({a:caller?gid:"boundary",b:caller?"boundary":gid,l:e.l})})}
 return {list:list,edges:edges,boundary:pn&&inside?pn.name+"  ["+KIND[pn.k].toLowerCase()+"]":null}}

var measure=document.createElement("canvas").getContext("2d");
function textWidth(t,size,weight){if(!measure)return t.length*size*.56;measure.font=weight+" "+size+"px "+getComputedStyle(document.body).fontFamily;return measure.measureText(t).width}
function wrap(t,max,size,weight,lines){var words=String(t).split(/\s+/),out=[],c="";
 words.forEach(function(w){while(textWidth(w,size,weight)>max&&w.length>2){var k=w.length-1;while(k>1&&textWidth(w.slice(0,k),size,weight)>max)k--;var u=w.lastIndexOf("_",k-1);if(u>0)k=u+1;if(c){out.push(c);c=""}out.push(w.slice(0,k));w=w.slice(k)}
  var next=c?c+" "+w:w;if(c&&textWidth(next,size,weight)>max){out.push(c);c=w}else c=next});
 if(c)out.push(c);if(out.length>lines){out.length=lines;out[lines-1]=out[lines-1].replace(/.{0,2}$/,"")+"\u2026"}return out}

/* order the inside boxes in layers, callers above the ones they call, stores last */
function layers(mid,edges){var id={},rank={};mid.forEach(function(x){id[x.id]=x;rank[x.id]=0});
 var es=edges.filter(function(e){return has(id,e.a)&&has(id,e.b)&&id[e.a].n.k!=="store"&&id[e.b].n.k!=="store"}),i,changed=true;
 for(i=0;i<mid.length&&changed;i++){changed=false;es.forEach(function(e){if(rank[e.b]<rank[e.a]+1&&rank[e.a]+1<mid.length){rank[e.b]=rank[e.a]+1;changed=true}})}
 var out=[],stores=mid.filter(function(x){return x.n.k==="store"}),max=0;mid.forEach(function(x){max=Math.max(max,rank[x.id])});
 for(i=0;i<=max;i++){var r=mid.filter(function(x){return x.n.k!=="store"&&rank[x.id]===i});if(r.length)out.push(r)}
 if(stores.length)out.push(stores);return out}

function layout(sc,W){
 var gap=20,vgap=64,pad=12,y=8,pos={},rows=[],bounds=null;
 function row(name){return sc.list.filter(function(x){return x.row===name})}
 var top=row("top"),mid=layers(row("mid"),sc.edges),bottom=row("bottom");
 function centre(x,id){var s=0,k=0;sc.edges.forEach(function(e){var o=e.a===id?e.b:e.b===id?e.a:null;if(o&&pos[o]){s+=pos[o].x+pos[o].w/2;k++}});return k?s/k:x}
 function place(items,x0,x1){if(!items.length)return;
  items=items.map(function(it,i){return {it:it,k:centre(x0+(x1-x0)*(i+.5)/items.length,it.id),i:i}}).sort(function(a,b){return a.k-b.k||a.i-b.i}).map(function(o){return o.it});
  var per=Math.max(1,Math.min(5,items.length,Math.floor((x1-x0+gap)/(160+gap))));
  var w=Math.min(250,Math.floor((x1-x0-gap*(per-1))/per),W<500?x1-x0-40:250);
  for(var i=0;i<items.length;i+=per){var line=items.slice(i,i+per),h=0;
   line.forEach(function(it){var n=it.n;it.w=w;it.name=wrap(n.name,w-24,15,700,3);it.sub=wrap(n.type,w-24,12,400,2);
    it.h=22+16+it.name.length*18+it.sub.length*15+(n.to&&!it.ghost?22:0);h=Math.max(h,it.h)});
   var x=x0+(x1-x0-(line.length*w+(line.length-1)*gap))/2;
   line.forEach(function(it){it.x=x;it.y=y;it.h=h;pos[it.id]=it;x+=w+gap});y+=h+vgap;rows.push(line)}}
 place(top,pad,W-pad);
 if(sc.boundary){var t=y-(top.length?16:0),y0=t;y=t+42;mid.forEach(function(r){place(r,pad+14,W-pad-14)});var h=y-vgap+20-y0;
  bounds={x:pad,y:y0,w:W-2*pad,h:h};pos.boundary=bounds;y=y0+h+vgap-12}
 else mid.forEach(function(r){place(r,pad,W-pad)});
 place(bottom,pad,W-pad);
 return {pos:pos,bounds:bounds,H:y-vgap+12,W:W}}

function route(sc,lay){
 var pos=lay.pos,ends=[],used={};
 sc.edges.forEach(function(e){var a=pos[e.a],b=pos[e.b];if(!a||!b)return;
  var same=e.a!=="boundary"&&e.b!=="boundary"&&Math.abs(a.y-b.y)<4,down=b.y+b.h/2>a.y+a.h/2;
  if(e.a==="boundary")down=b.y>a.y+a.h/2;if(e.b==="boundary")down=a.y<b.y+b.h/2;
  ends.push({e:e,a:a,b:b,same:same,sa:e.a+(same?"s":down?"s":"n"),sb:e.b+(same?"s":down?"n":"s"),da:same?1:down?1:-1,db:same?1:down?-1:1})});
 ends.forEach(function(x){[[x.sa,x.b,x,"pa"],[x.sb,x.a,x,"pb"]].forEach(function(q){(used[q[0]]=used[q[0]]||[]).push({k:q[1].x+q[1].w/2,x:q[2],f:q[3]})})});
 Object.keys(used).forEach(function(key){var l=used[key].sort(function(p,q){return p.k-q.k});
  l.forEach(function(p,i){var box=p.f==="pa"?p.x.a:p.x.b,dir=p.f==="pa"?p.x.da:p.x.db,isB=box===pos.boundary;
   var other=p.f==="pa"?p.x.b:p.x.a,px=isB?Math.max(box.x+30,Math.min(box.x+box.w-30,other.x+other.w/2)):box.x+box.w*(i+1)/(l.length+1);
   p.x[p.f]={x:px,y:dir>0?box.y+box.h:box.y,d:dir}})});
 return ends}

function draw(sc,W){
 var lay=layout(sc,W),ends=route(sc,lay),paths="",labels="",taken=[];
 var boxes=Object.keys(lay.pos).filter(function(k){return k!=="boundary"}).map(function(k){return lay.pos[k]});
 var lanes=[];
 function bez(p,u){var m=1-u;return {x:m*m*m*p[0].x+3*m*m*u*p[1].x+3*m*u*u*p[2].x+u*u*u*p[3].x,y:m*m*m*p[0].y+3*m*m*u*p[1].y+3*m*u*u*p[2].y+u*u*u*p[3].y}}
 function crossed(at,own){var out=[];for(var i=1;i<24;i++){var q=at(i/24);boxes.forEach(function(o){if(own.indexOf(o)<0&&q.x>o.x-4&&q.x<o.x+o.w+4&&q.y>o.y-4&&q.y<o.y+o.h+4&&out.indexOf(o)<0)out.push(o)})}return out}
 /* a line that would pass behind another box goes round it, through the nearest free vertical lane */
 function lane(a,b,own){var y0=Math.min(a.y,b.y),y1=Math.max(a.y,b.y),mid=boxes.filter(function(o){return own.indexOf(o)<0&&o.y<y1&&o.y+o.h>y0}),want=(a.x+b.x)/2,xs=[4,W-4];
  mid.forEach(function(o){xs.push(o.x-9,o.x+o.w+9)});
  xs=xs.filter(function(v){return v>=3&&v<=W-3&&!mid.some(function(o){return v>o.x-5&&v<o.x+o.w+5})}).sort(function(p,q){return Math.abs(p-want)-Math.abs(q-want)});
  var v=xs.length?xs[0]:4,used=lanes.filter(function(l){return Math.abs(l.x-v)<4&&l.y0<y1&&l.y1>y0}).length;lanes.push({x:v,y0:y0,y1:y1});
  return Math.max(2,Math.min(W-2,v+(used%2?1:-1)*Math.ceil(used/2)*4))}
 ends.forEach(function(x){var a=x.pa,b=x.pb,k=x.same?44:Math.max(30,Math.abs(b.y-a.y)/2),own=[x.a,x.b];
  var c=[a,{x:a.x,y:a.y+a.d*k},{x:b.x,y:b.y+b.d*k},b],at=function(u){return bez(c,u)},d="M"+a.x+","+a.y+" C"+c[1].x+","+c[1].y+" "+c[2].x+","+c[2].y+" "+b.x+","+b.y;
  if(!x.same&&crossed(at,own).length){var v=lane(a,b,own),m={x:v,y:a.y+a.d*34},n={x:v,y:b.y+b.d*34};
   var p=[a,{x:a.x,y:a.y+a.d*26},{x:v,y:a.y+a.d*8},m],q=[n,{x:v,y:b.y+b.d*8},{x:b.x,y:b.y+b.d*26},b];
   d="M"+a.x+","+a.y+" C"+p[1].x+","+p[1].y+" "+p[2].x+","+p[2].y+" "+m.x+","+m.y+" L"+n.x+","+n.y+" C"+q[1].x+","+q[1].y+" "+q[2].x+","+q[2].y+" "+b.x+","+b.y;
   at=function(u){return u<.25?bez(p,u*4):u>.75?bez(q,(u-.75)*4):{x:v,y:m.y+(n.y-m.y)*(u-.25)*2}}}
  paths+='<path class="edge" d="'+d+'" marker-end="url(#ah)"><title>'+esc(x.e.l)+"</title></path>";
  if(!x.e.l)return;var t=x.e.l.length>28?x.e.l.slice(0,27)+"\u2026":x.e.l,tw=textWidth(t,11.5,400)+12;
  var tries=[.5,.4,.6,.3,.7,.22,.78,.14,.86],shift=[0,-tw/2-6,tw/2+6],best=null;
  for(var s=0;s<shift.length&&!best;s++)for(var i=0;i<tries.length&&!best;i++){var pt=at(tries[i]);
   var r={x:pt.x+shift[s]-tw/2,y:pt.y-9,w:tw,h:18};
   var hit=function(o){return r.x<o.x+o.w+2&&o.x<r.x+r.w+2&&r.y<o.y+o.h+2&&o.y<r.y+r.h+2};
   if(r.x>=2&&r.x+r.w<=W-2&&!boxes.some(hit)&&!taken.some(hit))best=r}
  if(!best)return;taken.push(best);
  labels+='<g><rect class="elabbg" x="'+best.x+'" y="'+best.y+'" width="'+best.w+'" height="18" rx="5"/><text class="elab" x="'+(best.x+best.w/2)+'" y="'+(best.y+13)+'" text-anchor="middle">'+esc(t)+"</text><title>"+esc(x.e.l)+"</title></g>"});
 var bnd="";if(lay.bounds){var B=lay.bounds;bnd='<rect x="'+B.x+'" y="'+B.y+'" width="'+B.w+'" height="'+B.h+'" rx="16" fill="none" stroke="var(--mark)" stroke-width="2" stroke-dasharray="8 6"/><text x="'+(B.x+14)+'" y="'+(B.y+24)+'" font-size="13" font-weight="700" fill="var(--ink)">'+esc(wrap(sc.boundary,B.w-28,13,700,1)[0])+"</text>"}
 var out="";sc.list.forEach(function(it){var n=it.n,p=lay.pos[it.id];if(!p)return;var go=n.to&&!it.ghost,x=it.x,y=it.y,w=it.w,h=it.h;
  var fill=it.ghost?"var(--bg)":"var(--"+n.k+")",ink=it.ghost?"var(--ink)":"var(--"+n.k+"-ink)",stroke=it.ghost?"var(--edge)":"var(--"+n.k+"-edge)";
  var label=n.name+", "+n.type+(go?". Press Enter to zoom in.":". Press Enter for details.");
  var s='<g class="node'+(go?" go":"")+'" data-id="'+esc(it.id)+'" tabindex="0" role="button" aria-label="'+esc(label)+'"><rect class="box" x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+(n.k==="person"?28:10)+'" style="fill:'+fill+";stroke:"+stroke+'"'+(it.ghost?' stroke-dasharray="7 5"':"")+"/>";
  var th=16+it.name.length*18+it.sub.length*15+(go?22:0),ty=y+(h-th)/2+11,cx=x+w/2;
  function line(t,size,weight,cls,op){s+='<text x="'+cx+'" y="'+ty+'" text-anchor="middle" font-size="'+size+'" font-weight="'+weight+'" opacity="'+op+'"'+(cls?' class="'+cls+'"':"")+' style="fill:'+ink+'">'+esc(t)+"</text>"}
  line((it.ghost?"Neighbour: ":"")+KIND[n.k],10.5,400,"",.85);ty+=19;
  it.name.forEach(function(t){line(t,15,700,"nm",1);ty+=18});
  it.sub.forEach(function(t){line(t,12,400,"",.9);ty+=15});
  if(go){s+='<rect x="'+(cx-46)+'" y="'+(ty-9)+'" width="92" height="19" rx="9.5" style="fill:var(--accent)"/><text x="'+cx+'" y="'+(ty+5)+'" text-anchor="middle" font-size="11.5" font-weight="700" style="fill:var(--accent-ink)">\u2295 zoom in</text>'}
  out+=s+"</g>"});
 return '<svg viewBox="0 0 '+W+" "+lay.H+'" role="group" aria-label="Diagram"><defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" style="fill:var(--edge)"/></marker></defs>'+bnd+paths+out+labels+"</svg>"}

function chips(n){return n.caps?'<h4>Capabilities</h4><div class="chips">'+n.caps.map(function(c){var t=esc(c.name)+(c.reqs?" \u00b7 "+c.reqs+" req"+(c.reqs>1?"s":""):"");
 return c.href?'<a class="chip" href="'+esc(c.href)+'"'+(/^https:/.test(c.href)?' target="_blank" rel="noopener"':"")+'>'+t+"</a>":'<span class="chip">'+t+"</span>"}).join("")+"</div>":""}
function about(n,group){var h=n.d?"<p>"+esc(n.d)+"</p>":"";
 if(n.nocode)h+='<p class="small">No code view: '+esc(n.nocode)+"</p>";
 h+=chips(n);
 if(n.screens&&n.screens.length)h+='<h4>Screens</h4><div class="shots">'+n.screens.map(function(x){return '<button type="button" class="shot" data-g="'+esc(group)+'" data-c="'+esc(x.caption)+'"><img data-f="'+esc(x.file)+'" alt="'+esc(x.caption)+'"><span>'+esc(x.caption)+"</span></button>"}).join("")+"</div>";
 if(n.srcs&&n.srcs.length)h+="<h4>Sources</h4><ul>"+n.srcs.map(function(s){return "<li><code>"+esc(s)+"</code></li>"}).join("")+"</ul>";
 return h}
function select(gid,scroll){
 curSel=gid;var it=nodes[gid],box=$("sel");
 Array.prototype.forEach.call($("dia").querySelectorAll(".node"),function(g){g.classList.toggle("sel",g.getAttribute("data-id")===gid)});
 Array.prototype.forEach.call($("tables").querySelectorAll(".tcard"),function(c){c.classList.toggle("sel",c.id==="t-"+gid)});
 if(!it){box.innerHTML='<h3>Selected</h3><p class="small">Point at, tab to or tap a box to see its details here.</p>';return}
 var n=it.n,sc=current,h="<h3>"+esc(n.name)+'</h3><p class="small">'+esc(KIND[n.k])+" \u00b7 "+esc(n.type)+"</p>";
 if(n.to&&!it.ghost)h+='<p><button type="button" class="btn" data-go="'+esc(hash(n.to))+'">Zoom into '+esc(n.name)+"</button></p>";
 if(it.ghost)h+='<p><button type="button" class="btn" data-go="'+esc(n.to?hash(n.to):hash(it.ghost,n.id))+'">Go to '+esc(n.name)+"</button></p>";
 h+=about(n,"sel");
 var rel=sc.edges.filter(function(e){return e.a===gid||e.b===gid});
 if(rel.length)h+="<h4>Connections</h4><ul>"+rel.map(function(e){var out=e.a===gid,o=out?e.b:e.a,name=o==="boundary"?parentNode(cur).name:nodes[o].n.name;
  var t=(out?"To ":"From ")+esc(name)+(e.l?": "+esc(e.l):"");return "<li>"+(o==="boundary"?t:'<button type="button" class="link" data-sel="'+esc(o)+'">'+t+"</button>")+"</li>"}).join("")+"</ul>";
 box.innerHTML=h;window.diagramFill(box);
 if(scroll&&matchMedia("(max-width:980px)").matches)box.scrollIntoView({block:"nearest"})}

/* the columns of each table in a schema view, under the diagram */
function cards(list){return '<div class="tcards">'+list.map(function(t){
 function go(x){return '<button type="button" class="link" data-go="'+esc(x.to)+'">'+esc(x.name)+"</button>"}
 var rows=t.cols.map(function(c){return "<tr><td><b>"+esc(c.name)+"</b>"+(c.note?'<div class="small">'+esc(c.note)+"</div>":"")+"</td><td><code>"+esc(c.type)+"</code>"+(c.null?' <span class="small">or empty</span>':"")+"</td><td>"+(c.pk?'<span class="key1">PK</span>':"")+(c.uq?'<span class="key1">unique</span>':"")+(c.fk?"&#8594; "+go(c.fk):"")+"</td></tr>"}).join("");
 var more=[["Checks",t.checks],["Triggers",t.triggers],["Indexes",t.indexes]].filter(function(x){return x[1].length});
 return '<div class="tcard" id="t-'+esc(t.id)+'"><h3>'+esc(t.name)+(t.view?' <span class="small">view</span>':"")+"</h3>"+(t.comment?"<p>"+esc(t.comment)+"</p>":"")
  +'<div class="table"><table><tr><th>Column</th><th>Type</th><th>Key</th></tr>'+rows+"</table></div>"
  +(t.used.length?'<p class="small">Used by '+t.used.map(go).join(", ")+"</p>":"")
  +(more.length?"<details><summary>"+more.map(function(x){return x[1].length+" "+x[0].toLowerCase()}).join(", ")+"</summary>"+more.map(function(x){return "<h4>"+x[0]+"</h4><ul>"+x[1].map(function(s){return "<li><code>"+esc(s)+"</code></li>"}).join("")+"</ul>"}).join("")+"</details>":"")+"</div>"}).join("")+"</div>"}

var current=null;
function render(anim){
 var v=V[cur],pn=parentNode(cur),dia=$("dia");nodes={};
 var W=Math.max(340,Math.round(dia.clientWidth-16)||900);
 v.nodes.forEach(function(n){nodes[n.id]={id:n.id,n:n}});
 current=scene(cur);current.list.forEach(function(x){nodes[x.id]=x});
 dia.className="";dia.style.cssText="";dia.innerHTML=draw(current,W);
 $("tables").innerHTML=v.tables?cards(v.tables):"";
 if(anim&&!reduce){void dia.offsetWidth;dia.className="zoomin"}
 var t=trail(cur);
 $("bar").innerHTML=t.map(function(id,i){var name=i?parentNode(id).name:V[id].title;return (i?'<span aria-hidden="true">\u203a</span>':"")+'<button type="button"'+(i===t.length-1?' aria-current="page"':"")+' data-go="'+esc(hash(id))+'">'+esc(name)+"</button>"}).join("")
  +(v.parent?'<button type="button" style="margin-left:auto" data-go="'+esc(hash(v.parent))+'">\u2191 Up one level</button>':"");
 $("bar").scrollLeft=$("bar").scrollWidth;
 $("vtitle").innerHTML="<h2>"+esc(v.title)+'</h2><p>Level '+v.level+" of "+D.depth+". "+(v.nodes.some(function(n){return n.to})?"Select a box marked \u2295 to zoom in.":"Select a box to see its details.")+"</p>";
 var names=["Context","Containers","Components","Code"],steps="";
 for(var i=1;i<=D.depth;i++)steps+=i===v.level?'<span aria-current="step">'+i+". "+names[i-1]+"</span>":t[i-1]?'<button type="button" data-go="'+esc(hash(t[i-1]))+'">'+i+". "+names[i-1]+"</button>":"<span>"+i+". "+names[i-1]+"</span>";
 var kinds={};current.list.forEach(function(x){if(!x.ghost)kinds[x.n.k]=1});
 $("about").innerHTML="<h3>"+esc(pn?pn.name:v.title)+'</h3><div class="levels">'+steps+"</div>"+(pn?about(pn,"level"):"")
  +'<h4>Key</h4><div class="key">'+Object.keys(kinds).map(function(k){return '<span><i style="background:var(--'+k+')"></i>'+KIND[k]+"</span>"}).join("")+"<span>Dashed: a neighbour from the level above</span></div>"
  +'<h4>All views</h4><ul>'+D.order.map(function(id){var p=parentNode(id);return '<li><button type="button" class="link" data-go="'+esc(hash(id))+'">'+V[id].level+". "+esc(V[id].title)+(p?" ("+esc(p.name)+")":"")+"</button></li>"}).join("")+"</ul>";
 window.diagramFill($("about"));
 document.title=v.title+" - "+D.project;
 Array.prototype.forEach.call(dia.querySelectorAll(".node"),function(g){var id=g.getAttribute("data-id"),n=nodes[id].n,zoom=n.to&&!nodes[id].ghost;
  g.addEventListener("pointerenter",function(ev){if(ev.pointerType==="mouse")select(id)});
  g.addEventListener("focus",function(){select(id)});
  function act(){if(zoom)go(hash(n.to),g);else{var card=$("t-"+id);select(id,!card);if(card)card.scrollIntoView({block:"nearest"})}}
  g.addEventListener("click",act);
  g.addEventListener("keydown",function(ev){if(ev.key==="Enter"||ev.key===" "){ev.preventDefault();act()}})});
 select(curSel&&nodes[curSel]?curSel:null);
 var card=curSel&&$("t-"+curSel);if(card)card.scrollIntoView({block:"nearest"})}

function go(target,g){
 if(timer){clearTimeout(timer);timer=null}
 var dia=$("dia");
 function move(){timer=null;if(location.hash===target){read(true)}else location.hash=target}
 if(g&&!reduce){var r=g.getBoundingClientRect(),d=dia.getBoundingClientRect();dia.style.transformOrigin=(r.left-d.left+r.width/2)+"px "+(r.top-d.top+r.height/2)+"px";dia.className="zoomout";void dia.offsetWidth;dia.style.transform="scale(2.4)";dia.style.opacity="0";timer=setTimeout(move,260)}
 else move()}
function read(anim){var h="";try{h=decodeURIComponent(location.hash.slice(1))}catch(e){}
 var p=h.split(":"),id=has(V,p[0])?p[0]:D.order[0],changed=id!==cur;cur=id;curSel=p[1]||null;render(anim&&changed);
 if(anim){var s=document.querySelector(".stage");if(s.getBoundingClientRect().top<0)s.scrollIntoView({block:"start"})}}
document.addEventListener("click",function(ev){var b=ev.target.closest&&ev.target.closest("[data-go],[data-sel]");if(!b)return;
 if(b.hasAttribute("data-sel"))select(b.getAttribute("data-sel"),true);else go(b.getAttribute("data-go"))});
addEventListener("hashchange",function(){read(true)});
addEventListener("keydown",function(ev){if(ev.key==="Escape"&&cur&&V[cur].parent)go(hash(V[cur].parent))});
var wait,last=0;function size(){var w=$("dia").clientWidth;if(w!==last){last=w;render(false)}}
read(false);last=$("dia").clientWidth;
if(window.ResizeObserver)new ResizeObserver(function(){clearTimeout(wait);wait=setTimeout(size,150)}).observe($("dia"));
else addEventListener("resize",size);
})();
</script>"""


def render_html(model, theme=None, screens=None, linked=False, trace=None, cards=None):
    theme = theme or THEME.load(Path("."), None)
    screens = screens if screens is not None else {f: f for f in screen_files(model)}
    trace = trace or THEME.load_trace(None)
    title = theme["name"] or model["project"]
    header = f'<div class="kicker">{THEME.esc(title)}</div><h1>Architecture</h1>'
    if model.get("intro"):
        header += f'<p>{THEME.esc(model["intro"])}</p>'
    header += THEME.extra_links(model, trace.get("maps", {}))
    body = ('<div class="layout"><section class="stage"><div class="title" id="vtitle" aria-live="polite"></div><div id="dia">'
            '<noscript><p>This page draws its diagram with a script. README.md next to it has the same facts as text.</p>'
            '</noscript></div><div id="tables"></div></section><aside><div class="card" id="sel"></div><div class="card" id="about"></div></aside></div>')
    foot = f"Reference as of {THEME.esc(model['last_checked']['date'])}." + (
        " Screenshots load from the files next to this page." if linked and screens else "")
    script = SCRIPT.replace("@@DATA@@", THEME.embed(_page_data(model, trace, cards)))
    return THEME.page(f"{title} architecture", theme, header, "", body, foot, CSS, screens, script,
                      "architecture", trace.get("maps"))


LEVEL_TEXT = {1: "System context: the system, the people who use it and the other systems it talks to.",
              2: "Containers: the separately running or deployable parts and how they talk to each other.",
              3: "Components: the main building blocks inside one container.",
              4: "Code: the classes or functions inside one component."}


def _md(s):
    s = " ".join(str(s).split())
    for a, b in (("\\", "\\\\"), ("*", "\\*"), ("`", "\\`"), ("<", "&lt;"), (">", "&gt;"), ("](", "]\\(")):
        s = s.replace(a, b)
    return s


def _cell(s):
    return _md(s).replace("|", "\\|")


def render_readme(model, linked=False, cards=None):
    lc = model["last_checked"]
    last = f"Last checked against commit {lc['commit']} on {lc['date']}"
    levels = [model["levels"][i] for i in _ordered(model)]
    title = {lv["id"]: f"Level {lv['level']}: {lv['title']}" for lv in levels}
    out = [f"# {_md(model['project'])}: architecture", "",
           "This folder holds the architecture of the project in the C4 style: a few levels, each one zooming in "
           "on a box of the level above. `index.html` is the diagram page. This file says the same in words.", "",
           f"Depth: {model['depth']} (levels 1 to {model['depth']}).", "", last, "",
           *([_md(model["intro"]), ""] if model.get("intro") else []),
           "## How to open the diagrams", "",
           "- Double-click `index.html` to open it in your browser. Point at a box to see what it is and where it "
           "comes from. A box marked `zoom in` opens the next level; `Up one level` or the browser Back button goes up again.",
           "- Or serve the folder and open the address it prints: run `python3 -m http.server` in this folder.",
           "- GitHub shows the source of an HTML file, not the page. Open the file from your own computer or serve it.",
           "- Nothing is loaded from the internet; " + ("screenshots load from the files next to the page, so keep the "
                                                 "folder together." if linked else "the page is one file."), "",
           "## Index", ""]
    out += [f"- {_md(title[lv['id']])}" for lv in levels]
    out.append("")
    for lv in levels:
        names = {n["id"]: n["name"] for n in lv["nodes"]}
        out += [f"## {_md(title[lv['id']])}", "", LEVEL_TEXT[lv["level"]], "", "Parts:", ""]
        for n in lv["nodes"]:
            line = f"- **{_md(n['name'])}** ({_md(n['kind'])}, {_md(n['type'])}): {_md(n['purpose'])}"
            if n.get("drill_to"):
                line += f" Opens: {_md(title[n['drill_to']])}."
            if n.get("no_code"):
                line += f" No code view: {_md(n['no_code'])}"
            out.append(line)
        for t in (cards or {}).get(lv["id"], []):
            out += ["", f"### {_md(t['name'])}", "", "| Column | Type | Key |", "|---|---|---|"]
            for c in t["cols"]:
                key = ", ".join(x for x in ("PK" if c["pk"] else "", "unique" if c["uq"] else "",
                                            "to " + c["fk"]["name"] if c.get("fk") else "") if x)
                out.append(f"| {_cell(c['name'])} | {_cell(c['type'])}{' or empty' if c['null'] else ''} | {_cell(key)} |")
        if lv["edges"]:
            out += ["", "Connections:", ""]
            for e in lv["edges"]:
                out.append(f"- {_md(names[e['from']])} to {_md(names[e['to']])}" + (f": {_md(e['label'])}" if e["label"] else ""))
        srcs = sorted({s for n in lv["nodes"] for s in n["sources"]})
        out += ["", "Sources:", ""]
        out += [f"- `{s.replace(chr(96), chr(39))}`" for s in srcs] or ["- none listed"]
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------- command line

def _fail(msgs):
    for m in msgs:
        print(f"gen_arch: {m}", file=sys.stderr)
    return 1


def main(argv):
    usage = "usage: python3 gen_arch.py <docs folder> [--theme theme.json] [--trace trace.json] [--link-screens] [--check]"
    check_only = "--check" in argv
    got = THEME.options([a for a in argv if a != "--check"])
    if not got:
        return _fail([usage])
    folder, theme_file, trace_file, link = got
    src = folder / "architecture.json"
    if not folder.is_dir():
        return _fail([f"no such folder: {folder}"])
    if not src.is_file():
        return _fail([f"no architecture.json in {folder}; write the model first"])
    try:
        model = json.loads(src.read_text(encoding="utf-8"))
    except (ValueError, OSError, RecursionError) as e:
        return _fail([f"{src} is not valid JSON: {str(e)[:120]}"])
    written = model
    try:
        model, cards, generated = SCHEMA.expand(model, folder, THEME.asset)
    except ValueError as e:
        return _fail(str(e).split("\n"))
    msgs = problems(model, generated)
    if msgs:
        return _fail(msgs)
    if check_only:
        print(f"gen_arch: {len(model['levels'])} levels, model is sound; nothing written")
        return 0
    try:
        theme, screens = THEME.load(folder, theme_file), THEME.load_screens(screen_files(model), folder, link)
        trace = THEME.add_maps(THEME.load_trace(trace_file), folder)
    except ValueError as e:
        return _fail(str(e).split("\n"))
    lost = [f"level '{lv['id']}', node '{n['id']}': capability '{c}' is not in the trace file"
            for lv in model["levels"] for n in lv["nodes"] for c in n.get("capabilities", [])
            if trace["capabilities"] and c not in trace["capabilities"]]
    if lost:
        return _fail(lost)
    page = render_html(model, theme, screens, link, trace, cards)
    readme = render_readme(model, link and bool(screens), cards)
    for line in THEME.leftovers(written):
        print(f"gen_arch: check {line}", file=sys.stderr)
    if model["depth"] < 4:
        print(f"gen_arch: check depth is {model['depth']}, so the code level (4) is left out; "
              "use 4 unless a lower depth was asked for", file=sys.stderr)
    try:
        THEME.write(folder, page, readme)
    except ValueError as e:
        return _fail([str(e)])
    nodes = sum(len(lv["nodes"]) for lv in model["levels"])
    edges = sum(len(lv["edges"]) for lv in model["levels"])
    print(f"gen_arch: {len(model['levels'])} levels, {nodes} nodes, {edges} edges; "
          f"wrote {folder / 'index.html'} and {folder / 'README.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
