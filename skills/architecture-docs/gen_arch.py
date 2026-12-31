#!/usr/bin/env python3
"""Architecture docs generator (standard library only).

Usage: python3 gen_arch.py <docs folder> [--theme theme.json] [--link-screens]

Reads <folder>/architecture.json (a model with no coordinates), places every box and routes every line
itself, checks its own result, and writes <folder>/index.html (one self-contained page with drill-down)
and <folder>/README.md. <folder>/theme.json (optional) styles the page; see kit.py. Screenshots are embedded
in the page unless --link-screens is given. Prints counts. Exits 1 with one message per fault and writes nothing if the model
or the layout breaks a rule. The same model always gives the same bytes.
"""
import bisect
import heapq
import html
import importlib.util
import json
import math
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("diagram_kit", Path(__file__).with_name("kit.py"))
THEME = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(THEME)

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
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _keys(d, required, optional, where, errs):
    for k in d:
        if k in COORD_KEYS:
            errs.append(f"{where}: '{k}' is a coordinate; the model holds no coordinates, the generator places everything")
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
    _keys(model, ("project", "depth", "last_checked", "levels"), ("intro", "kpis"), "model", errs)
    _text(model, "project", "model", errs, 60)
    _text(model, "intro", "model", errs, 300)
    kpis = model.get("kpis", [])
    if not isinstance(kpis, list) or len(kpis) > 6 or not all(
            isinstance(k, dict) and set(k) == {"value", "label"} and all(isinstance(v, str) for v in k.values())
            and len(k["value"]) <= 12 and len(k["label"]) <= 40 for k in kpis):
        errs.append("model: 'kpis' is at most 6 items of {value (12 characters), label (40 characters)}")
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
            if "date" in lc and not (isinstance(d, str) and DATE_RE.match(d)):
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
              ("drill_to", "built", "planned", "open", "screens"), w, errs)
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
        if "sources" in n:
            s = n["sources"]
            if not isinstance(s, list) or not all(isinstance(x, str) and x.strip() and len(x) <= 120
                                                  and not CTRL.search(x) and "\n" not in x for x in s):
                errs.append(f"{w}: 'sources' must be a list of file names or paths (text, at most 120 characters)")
        if "drill_to" in n and not isinstance(n["drill_to"], str):
            errs.append(f"{w}: 'drill_to' must be a level id")
    return ids


def _check_extras(n, w, errs):
    if "built" in n and not (_int(n["built"]) and 0 <= n["built"] <= 100):
        errs.append(f"{w}: 'built' must be a whole number from 0 to 100")
    if "planned" in n and not isinstance(n["planned"], bool):
        errs.append(f"{w}: 'planned' must be true or false")
    o = n.get("open", [])
    if not isinstance(o, list) or len(o) > 10 or not all(isinstance(x, str) and x.strip() and len(x) <= 240 for x in o):
        errs.append(f"{w}: 'open' is at most 10 lines of text (240 characters each)")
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


def load_checked(model):
    """The model itself when it is sound, else ValueError with every message."""
    errs = validate(model)
    if errs:
        raise ValueError("\n".join(errs))
    return model


# ---------------------------------------------------------------- text size

_NARROW = set("ijl.,:;'|! ")
_SLIM = set("()[]{}/\\-tfrI`\"")
_WIDE = set("mwMW@%")


def _cw(c):
    """Width of one character in thousandths of the font size (a fixed table, nothing is measured)."""
    if c in _NARROW:
        return 280
    if c in _SLIM:
        return 340
    if c in _WIDE:
        return 900
    if c.isupper():
        return 680
    if c.isascii():
        return 560
    return 760


def text_width(text, size, bold=False):
    return math.ceil(sum(_cw(c) for c in text) * size * (1080 if bold else 1000) / 1000000)


def wrap(text, size, bold, maxw):
    """Greedy word wrap into lines no wider than maxw. A word wider than a line is cut."""
    lines, cur = [], ""
    for word in text.split():
        while text_width(word, size, bold) > maxw:
            k = len(word)
            while k > 1 and text_width(word[:k], size, bold) > maxw:
                k -= 1
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(word[:k])
            word = word[k:]
        if not word:
            continue
        trial = f"{cur} {word}" if cur else word
        if cur and text_width(trial, size, bold) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


NAME_SIZE, TYPE_SIZE, NAME_LINE, TYPE_LINE = 15, 12, 18, 15
PAD_X, PAD_Y, BADGE_H, MAX_TEXT, MIN_W, MIN_H = 14, 12, 22, 190, 150, 64
BAR_H = 16


def _box_size(n):
    name = wrap(n["name"], NAME_SIZE, True, MAX_TEXT)
    typ = wrap(n["type"], TYPE_SIZE, False, MAX_TEXT)
    widest = max([text_width(x, NAME_SIZE, True) for x in name] + [text_width(x, TYPE_SIZE) for x in typ] + [0])
    drill = bool(n.get("drill_to"))
    w = max(MIN_W, widest + 2 * PAD_X)
    h = max(MIN_H, 2 * PAD_Y + len(name) * NAME_LINE + len(typ) * TYPE_LINE + (BADGE_H if drill else 0)
            + (BAR_H if "built" in n else 0) + 4)
    return w + w % 2, h + h % 2, name, typ, drill


# ---------------------------------------------------------------- geometry helpers

def _hits(p, q, box):
    """True when the straight axis-parallel piece p-q runs through, or along, the closed box (x1,y1,x2,y2).
    Touching at a single point does not count."""
    x1, x2 = sorted((p[0], q[0]))
    y1, y2 = sorted((p[1], q[1]))
    ox, oy = min(x2, box[2]) - max(x1, box[0]), min(y2, box[3]) - max(y1, box[1])
    return ox >= 0 and oy >= 0 and (ox > 0 or oy > 0)


def _overlap_area(a, b):
    """Two rectangles (x1,y1,x2,y2) share an area (not just an edge)."""
    return min(a[2], b[2]) - max(a[0], b[0]) > 0 and min(a[3], b[3]) - max(a[1], b[1]) > 0


def _rect(n):
    return n["x"], n["y"], n["x"] + n["w"], n["y"] + n["h"]


def _lbrect(lb, pad=0):
    return lb[0] - pad, lb[1] - pad, lb[0] + lb[2] + pad, lb[1] + lb[3] + pad


def _on_boundary(pt, box):
    x, y = pt
    return box[0] <= x <= box[2] and box[1] <= y <= box[3] and (x in (box[0], box[2]) or y in (box[1], box[3]))


def _rule_faults(nodes, edges):
    out = []
    if len(nodes) > MAX_NODES:
        out.append(f"{len(nodes)} nodes in one level (limit {MAX_NODES}); {SPLIT}")
    if len(edges) > MAX_EDGES:
        out.append(f"{len(edges)} edges in one level (limit {MAX_EDGES}); {SPLIT}")
    persons = {n["id"] for n in nodes if n.get("kind") == "person"}
    for p in sorted(persons):
        k = sum(1 for e in edges if e["from"] == p)
        if k > MAX_PERSON_OUT:
            out.append(f"person '{p}' has {k} outgoing edges (limit {MAX_PERSON_OUT}); combine them into one edge")
    for e in edges:
        k = len((e.get("label") or "").split())
        if k > MAX_LABEL_WORDS:
            out.append(f"edge '{e['from']} -> {e['to']}': label has {k} words; the limit is {MAX_LABEL_WORDS} words")
    return out


def check(lay):
    """The gate for one laid-out level: one message per fault."""
    out = _rule_faults(lay["nodes"], lay["edges"])
    boxes = {n["id"]: _rect(n) for n in lay["nodes"]}
    ids = sorted(boxes)
    for i in ids:
        b = boxes[i]
        if b[0] < 0 or b[1] < 0 or b[2] > lay["w"] or b[3] > lay["h"]:
            out.append(f"box {i} lies outside the drawing")
    for k, a in enumerate(ids):
        for b in ids[k + 1:]:
            if _overlap_area(boxes[a], boxes[b]):
                out.append(f"boxes {a} and {b} overlap")
    for e in lay["edges"]:
        name, pts = f"{e['from']} -> {e['to']}", e["points"]
        if len(pts) < 2:
            out.append(f"edge {name} has no route")
            continue
        if e["from"] in boxes and not _on_boundary(pts[0], boxes[e["from"]]):
            out.append(f"edge {name} does not start at box {e['from']}")
        if e["to"] in boxes and not _on_boundary(pts[-1], boxes[e["to"]]):
            out.append(f"edge {name} does not end at box {e['to']}")
        if any(p[0] != q[0] and p[1] != q[1] for p, q in zip(pts, pts[1:])):
            out.append(f"edge {name} has a diagonal piece")
            continue
        for bid in ids:
            if any(_hits(p, q, boxes[bid]) for p, q in zip(pts, pts[1:])):
                out.append(f"edge {name} goes through box {bid}")
    placed = []
    for e in lay["edges"]:
        name = f"{e['from']} -> {e['to']}"
        if not e.get("label"):
            continue
        lb = e.get("lb")
        if not lb:
            out.append(f"edge {name}: no room for the label '{e['label']}'")
            continue
        r = _lbrect(lb)
        if r[0] < 0 or r[1] < 0 or r[2] > lay["w"] or r[3] > lay["h"]:
            out.append(f"label of edge {name} lies outside the drawing")
        for bid in ids:
            if _overlap_area(r, boxes[bid]):
                out.append(f"label of edge {name} overlaps box {bid}")
        for other, r2 in placed:
            if _overlap_area(r, r2):
                out.append(f"labels of edges {other} and {name} overlap")
        placed.append((name, r))
    return out


def count_crossings(lay):
    """Edge-edge crossings (reported, not failed): perpendicular pieces of two edges that cross."""
    total = 0
    es = [e for e in lay["edges"] if len(e["points"]) >= 2]
    for a in range(len(es)):
        for b in range(a + 1, len(es)):
            for p, q in zip(es[a]["points"], es[a]["points"][1:]):
                for r, s in zip(es[b]["points"], es[b]["points"][1:]):
                    ph, rh = p[1] == q[1], r[1] == s[1]
                    if ph == rh:
                        continue
                    (h1, h2), (v1, v2) = ((p, q), (r, s)) if ph else ((r, s), (p, q))
                    if min(h1[0], h2[0]) < v1[0] < max(h1[0], h2[0]) and min(v1[1], v2[1]) < h1[1] < max(v1[1], v2[1]):
                        total += 1
    return total


# ---------------------------------------------------------------- layout

MAX_ROW = 5
LANE_H, LANE_W = 24, 22
LABEL_H = 20
BEND, CROSS = 30, 45
PORT_F = ((500, 0), (300, 4), (700, 4))


def _middle_rows(ids, edges):
    """Row number per middle node: callers above callees; cycles are broken by reversing the edge that closes
    them in a depth-first walk that visits ids in order."""
    out = {i: sorted({b for a, b in edges if a == i and b in ids}) for i in ids}
    state, back = {}, set()

    def walk(u):
        state[u] = 1
        for v in out[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                walk(v)
        state[u] = 2
    for i in sorted(ids):
        if i not in state:
            walk(i)
    pred = {i: [] for i in ids}
    for u in ids:
        for v in out[u]:
            if (u, v) not in back:
                pred[v].append(u)
    row, left = {}, set(ids)
    while left:
        ready = sorted(i for i in left if all(p in row for p in pred[i]))
        for i in ready:
            row[i] = max([row[p] + 1 for p in pred[i]] + [0])
            left.discard(i)
    return row


def _chunks(items):
    if len(items) <= MAX_ROW:
        return [items]
    k = math.ceil(len(items) / MAX_ROW)
    size = math.ceil(len(items) / k)
    return [items[i:i + size] for i in range(0, len(items), size)]


def _layers(nodes, edges):
    by = {n["id"]: n for n in nodes}
    groups = [[i for i in sorted(by) if by[i]["kind"] == "person"]]
    mid = {i for i in by if by[i]["kind"] in MIDDLE}
    mrow = _middle_rows(mid, [(e["from"], e["to"]) for e in edges])
    for r in sorted(set(mrow.values())):
        groups.append([i for i in sorted(mid) if mrow[i] == r])
    groups.append([i for i in sorted(by) if by[i]["kind"] == "store"])
    groups.append([i for i in sorted(by) if by[i]["kind"] == "external"])
    layers = []
    for g in groups:
        if g:
            layers += _chunks(g)
    return layers


def _frac(layers):
    return {i: (k + 0.5) / len(row) for row in layers for k, i in enumerate(row)}


def _row_crossings(layers, pairs):
    """Straight-line crossings between edges drawn from (fraction across, row) points."""
    f, r = _frac(layers), {i: n for n, row in enumerate(layers) for i in row}
    segs = [((f[a], r[a]), (f[b], r[b])) for a, b in pairs if r[a] != r[b]]

    def side(p, q, s):
        return (q[0] - p[0]) * (s[1] - p[1]) - (q[1] - p[1]) * (s[0] - p[0])
    total = 0
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            (a, b), (c, d) = segs[i], segs[j]
            if len({a, b, c, d}) < 4:
                continue
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                total += 1
    return total


def _order(layers, pairs):
    """Barycentre sweeps (down and up, several times), then adjacent swaps; the order with the fewest
    crossings wins. Ties are broken by id, so the result is always the same."""
    nb = {}
    for a, b in pairs:
        nb.setdefault(a, set()).add(b)
        nb.setdefault(b, set()).add(a)
    layers = [list(r) for r in layers]
    best = [list(r) for r in layers]
    best_c = _row_crossings(layers, pairs)

    def sweep(rng, up):
        f = _frac(layers)
        row_of = {i: n for n, row in enumerate(layers) for i in row}
        for n in rng:
            keyed = []
            for k, i in enumerate(layers[n]):
                ref = [f[j] for j in nb.get(i, ()) if (row_of[j] > n if up else row_of[j] < n)]
                keyed.append((sum(ref) / len(ref) if ref else f[i], k, i))
            layers[n] = [i for _, _, i in sorted(keyed)]
            f = _frac(layers)
    for _ in range(8):
        sweep(range(1, len(layers)), False)
        sweep(range(len(layers) - 2, -1, -1), True)
        c = _row_crossings(layers, pairs)
        if c < best_c:
            best, best_c = [list(r) for r in layers], c
    layers = [list(r) for r in best]
    for _ in range(4):
        moved = False
        for n, row in enumerate(layers):
            for k in range(len(row) - 1):
                before = _row_crossings(layers, pairs)
                row[k], row[k + 1] = row[k + 1], row[k]
                if _row_crossings(layers, pairs) < before:
                    moved = True
                else:
                    row[k], row[k + 1] = row[k + 1], row[k]
        if not moved:
            break
    return layers


def _spread(des, widths, gap):
    """Left edges closest to the wanted ones (least squares) that keep the order and the gap."""
    n = len(des)
    off = [0] * n
    for i in range(1, n):
        off[i] = off[i - 1] + widths[i - 1] + gap
    blocks = []
    for i in range(n):
        blocks.append([des[i] - off[i], 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            s, c = blocks.pop()
            blocks[-1][0] += s
            blocks[-1][1] += c
    res, i = [], 0
    for s, c in blocks:
        for _ in range(c):
            res.append(s / c + off[i])
            i += 1
    return res


class _Router:
    """Orthogonal routing on a grid made of the free channels between rows and columns."""
    DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
    OPP = (1, 0, 3, 2)

    def __init__(self, boxes, xs, ys):
        self.boxes = boxes
        self.X, self.Y = sorted(set(xs)), sorted(set(ys))
        self.xi = {x: i for i, x in enumerate(self.X)}
        self.yi = {y: i for i, y in enumerate(self.Y)}
        self.hb, self.vb = set(), set()
        for x, y, w, h in boxes.values():
            x2, y2 = x + w, y + h
            for j in range(bisect.bisect_left(self.Y, y), bisect.bisect_right(self.Y, y2)):
                for i in range(max(bisect.bisect_right(self.X, x) - 1, 0), bisect.bisect_left(self.X, x2)):
                    if i + 1 < len(self.X) and self.X[i] < x2 and self.X[i + 1] > x:
                        self.hb.add((i, j))
            for i in range(bisect.bisect_left(self.X, x), bisect.bisect_right(self.X, x2)):
                for j in range(max(bisect.bisect_right(self.Y, y) - 1, 0), bisect.bisect_left(self.Y, y2)):
                    if j + 1 < len(self.Y) and self.Y[j] < y2 and self.Y[j + 1] > y:
                        self.vb.add((i, j))
        self.dh, self.dv = set(), set()
        self.corner, self.through = set(), set()
        self.segs, self.corner_pts = [], []

    def ports(self, bid):
        x, y, w, h = self.boxes[bid]
        out = []
        for f, c in PORT_F:
            out.append((x + round(w * f / 1000), y, "T", c))
            out.append((x + round(w * f / 1000), y + h, "B", c))
            out.append((x, y + round(h * f / 1000), "L", c + 12))
            out.append((x + w, y + round(h * f / 1000), "R", c + 12))
        return out

    def _mark(self, pts):
        X, Y = self.X, self.Y
        for p, q in zip(pts, pts[1:]):
            self.segs.append((p, q))
            if p[1] == q[1]:
                xa, xb = sorted((p[0], q[0]))
                for j in range(bisect.bisect_right(Y, p[1] - 10), bisect.bisect_left(Y, p[1] + 10)):
                    for i in range(max(bisect.bisect_right(X, xa) - 1, 0), bisect.bisect_left(X, xb)):
                        if i + 1 < len(X) and X[i] < xb and X[i + 1] > xa:
                            self.dh.add((i, j))
            else:
                ya, yb = sorted((p[1], q[1]))
                for i in range(bisect.bisect_right(X, p[0] - 10), bisect.bisect_left(X, p[0] + 10)):
                    for j in range(max(bisect.bisect_right(Y, ya) - 1, 0), bisect.bisect_left(Y, yb)):
                        if j + 1 < len(Y) and Y[j] < yb and Y[j + 1] > ya:
                            self.dv.add((i, j))

    def _free_straight(self, p, q, skip):
        if any(_hits(p, q, (x, y, x + w, y + h)) for b, (x, y, w, h) in self.boxes.items() if b not in skip):
            return False
        for r, s in self.segs:
            if p[0] == q[0] and r[0] == s[0] and abs(p[0] - r[0]) < 10:
                if min(max(p[1], q[1]), max(r[1], s[1])) > max(min(p[1], q[1]), min(r[1], s[1])):
                    return False
            if p[1] == q[1] and r[1] == s[1] and abs(p[1] - r[1]) < 10:
                if min(max(p[0], q[0]), max(r[0], s[0])) > max(min(p[0], q[0]), min(r[0], s[0])):
                    return False
        for c in self.corner_pts:
            if min(p[0], q[0]) - 6 <= c[0] <= max(p[0], q[0]) + 6 and min(p[1], q[1]) - 6 <= c[1] <= max(p[1], q[1]) + 6:
                return False
        return True

    def straight(self, a, b):
        """A single straight piece from a facing side of a to a facing side of b, when one is clear."""
        ax, ay, aw, ah = self.boxes[a]
        bx, by, bw, bh = self.boxes[b]
        cands = []
        lo, hi = max(ax, bx) + 12, min(ax + aw, bx + bw) - 12
        if hi >= lo and (ay + ah <= by or by + bh <= ay):
            y1, y2 = (ay + ah, by) if ay + ah <= by else (ay, by + bh)
            mid = (lo + hi) // 2
            for d in sorted(range(-(hi - lo) // 2, (hi - lo) // 2 + 1, 12), key=lambda t: (abs(t), t)):
                cands.append([(mid + d, y1), (mid + d, y2)])
        lo, hi = max(ay, by) + 12, min(ay + ah, by + bh) - 12
        if hi >= lo and (ax + aw <= bx or bx + bw <= ax):
            x1, x2 = (ax + aw, bx) if ax + aw <= bx else (ax, bx + bw)
            mid = (lo + hi) // 2
            for d in sorted(range(-(hi - lo) // 2, (hi - lo) // 2 + 1, 12), key=lambda t: (abs(t), t)):
                cands.append([(x1, mid + d), (x2, mid + d)])
        for pts in cands:
            if self._free_straight(pts[0], pts[1], (a, b)):
                self._mark(pts)
                self.corner_pts += pts
                return [list(p) for p in pts]
        return None

    def _blocked(self, i, j, d):
        if d == 0:
            k = (i, j)
            return k in self.hb or k in self.dh
        if d == 1:
            k = (i - 1, j)
            return k in self.hb or k in self.dh
        if d == 2:
            k = (i, j)
            return k in self.vb or k in self.dv
        k = (i, j - 1)
        return k in self.vb or k in self.dv

    def route(self, a, b):
        X, Y = self.X, self.Y
        nx, ny = len(X), len(Y)
        dst = {}
        for px, py, _, c in self.ports(b):
            v = (self.xi[px], self.yi[py])
            if v not in self.corner:
                dst[v] = min(c, dst.get(v, 99))
        dist, prev, heap, n = {}, {}, [], 0
        for px, py, _, c in self.ports(a):
            v = (self.xi[px], self.yi[py])
            if v not in self.corner and v not in dst:
                s = (v[0], v[1], 4)
                if c < dist.get(s, 1 << 60):
                    dist[s] = c
                    heapq.heappush(heap, (c, n, s))
                    n += 1
        found = None
        while heap:
            cost, _, s = heapq.heappop(heap)
            if cost > dist.get(s, 1 << 60):
                continue
            i, j, d = s
            if d != 4 and (i, j) in dst:
                found = s
                break
            for nd, (di, dj) in enumerate(self.DIRS):
                if d != 4 and nd == self.OPP[d]:
                    continue
                if (i, j) in self.through and d != 4 and nd != d:
                    continue
                ni, nj = i + di, j + dj
                if not (0 <= ni < nx and 0 <= nj < ny) or self._blocked(i, j, nd) or (ni, nj) in self.corner:
                    continue
                c = cost + abs(X[ni] - X[i]) + abs(Y[nj] - Y[j])
                if d != 4 and nd != d:
                    c += BEND
                if (ni, nj) in self.through:
                    c += CROSS
                t = (ni, nj, nd)
                if c < dist.get(t, 1 << 60):
                    dist[t] = c
                    prev[t] = s
                    heapq.heappush(heap, (c, n, t))
                    n += 1
        if found is None:
            return None
        chain = [found]
        while chain[-1] in prev:
            chain.append(prev[chain[-1]])
        chain.reverse()
        verts = [(s[0], s[1]) for s in chain]
        dirs = [s[2] for s in chain]
        pts = [[X[verts[0][0]], Y[verts[0][1]]]]
        for k in range(1, len(verts)):
            if k < len(verts) - 1 and dirs[k] == dirs[k + 1]:
                self.through.add(verts[k])
            else:
                self.corner.add(verts[k])
                pts.append([X[verts[k][0]], Y[verts[k][1]]])
        self.corner.add(verts[0])
        self.corner_pts += [tuple(p) for p in pts]
        self._mark(pts)
        return pts


def _gap_tracks(lo, hi, k):
    return [lo + round((hi - lo) * t / (k + 1)) for t in range(1, k + 1)]


def _place_labels(edges_out, boxes, W, H):
    """Each label on the piece of its route where it touches no box and no other label; nudged beside the
    line when needed. Returns names of edges that got no room."""
    rects = {b: (x, y, x + w, y + h) for b, (x, y, w, h) in boxes.items()}
    placed, failed = [], []
    all_segs = [(k, p, q) for k, e in enumerate(edges_out) for p, q in zip(e["points"], e["points"][1:])]
    for k, e in enumerate(edges_out):
        e["lb"] = None
        if not e["label"] or len(e["points"]) < 2:
            continue
        w, h = text_width(e["label"], 12) + 14, LABEL_H
        segs = sorted(zip(e["points"], e["points"][1:]),
                      key=lambda s: (-(abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1])), s[0], s[1]))
        best = None
        for si, (p, q) in enumerate(segs):
            horiz = p[1] == q[1]
            a, b = sorted((p[0], q[0]) if horiz else (p[1], q[1]))
            mid = (a + b) // 2
            step = max(8, (b - a) // 40)
            spots = sorted(set(range(a, b + 1, step)) | {mid}, key=lambda t: (abs(t - mid), t))
            for t in spots:
                cx, cy = (t, p[1]) if horiz else (p[0], t)
                shifts = [(0, 0, 0)]
                shifts += ([(0, -(h // 2 + 6), 4), (0, h // 2 + 6, 4)] if horiz else
                           [(-(w // 2 + 8), 0, 4), (w // 2 + 8, 0, 4)])
                for dx, dy, pen in shifts:
                    r = (cx + dx - w // 2, cy + dy - h // 2, cx + dx - w // 2 + w, cy + dy - h // 2 + h)
                    if r[0] < 0 or r[1] < 0 or r[2] > W or r[3] > H:
                        continue
                    inf = (r[0] - 2, r[1] - 2, r[2] + 2, r[3] + 2)
                    if any(_overlap_area(inf, bx) for bx in rects.values()):
                        continue
                    if any(_overlap_area(inf, o) for o in placed):
                        continue
                    under = sum(1 for kk, s1, s2 in all_segs if kk != k and _hits(s1, s2, r))
                    over = max(0, w - (b - a)) if horiz else 0
                    score = under * 12 + pen + over * 0.1 + abs(t - mid) * 0.02 + (3 if not horiz else 0) + si
                    if best is None or score < best[0]:
                        best = (score, r)
        if best:
            r = best[1]
            e["lb"] = [r[0], r[1], r[2] - r[0], r[3] - r[1]]
            placed.append(r)
        else:
            failed.append(f"{e['from']} -> {e['to']}")
    return failed


def _layout_once(nodes, edges, layers, extra):
    by = {n["id"]: n for n in nodes}
    size = {i: _box_size(by[i]) for i in by}
    row_of = {i: r for r, row in enumerate(layers) for i in row}
    R = len(layers)
    cnt = [0] * (R + 1)
    for e in edges:
        ra, rb = sorted((row_of[e["from"]], row_of[e["to"]]))
        if ra == rb:
            cnt[ra] += 1
            cnt[ra + 1] += 1
        else:
            for g in range(ra + 1, rb + 1):
                cnt[g] += 1
    tracks = [min(10, max(2, c + 1)) + 2 * extra for c in cnt]
    tracks[0], tracks[R] = 2 + extra, 2 + extra
    tc = 3 + 2 * extra
    colgap = LANE_W * (tc + 1)
    tm = 4 + 2 * extra
    marg_x = LANE_W * (tm + 1)
    # across: start centred, then pull each box toward the middle of the boxes it joins
    left = {}
    for row in layers:
        total = sum(size[i][0] for i in row) + colgap * (len(row) - 1)
        x = -total / 2
        for i in row:
            left[i] = x
            x += size[i][0] + colgap
    nb = {i: [] for i in by}
    for e in edges:
        nb[e["from"]].append(e["to"])
        nb[e["to"]].append(e["from"])
    for sweep in range(8):
        for r in (range(R) if sweep % 2 == 0 else range(R - 1, -1, -1)):
            row = layers[r]
            des = []
            for i in row:
                ref = [left[j] + size[j][0] / 2 for j in nb[i] if row_of[j] != r]
                des.append(sum(ref) / len(ref) - size[i][0] / 2 if ref else left[i])
            for i, x in zip(row, _spread(des, [size[i][0] for i in row], colgap)):
                left[i] = x
    shift = marg_x - min(left.values())
    xpos = {i: int(round(left[i] + shift)) for i in by}
    right = max(xpos[i] + size[i][0] for i in by)
    W = right + marg_x
    # down: rows are stacked, each gap sized by the lines that must pass through it
    ypos, gap_y, y = {}, [], 0
    rows_y = []
    for r, row in enumerate(layers):
        gap_y.append(y)
        y += LANE_H * (tracks[r] + 1)
        rh = max(size[i][1] for i in row)
        rows_y.append((y, y + rh))
        for i in row:
            ypos[i] = y + (rh - size[i][1]) // 2
        y += rh
    gap_y.append(y)
    y += LANE_H * (tracks[R] + 1)
    H = y
    boxes = {i: (xpos[i], ypos[i], size[i][0], size[i][1]) for i in by}
    xs = [0, W]
    ys = [0, H]
    for r, row in enumerate(layers):
        ordered = sorted(row, key=lambda i: xpos[i])
        for a, b in zip(ordered, ordered[1:]):
            xs += _gap_tracks(xpos[a] + size[a][0], xpos[b], tc)
    xs += _gap_tracks(0, marg_x, tm) + _gap_tracks(right, W, tm)
    for i, (x, yy, w, h) in boxes.items():
        for f, _ in PORT_F:
            xs.append(x + round(w * f / 1000))
            ys.append(yy + round(h * f / 1000))
        xs += [x, x + w]
        ys += [yy, yy + h]
    for g in range(R + 1):
        lo = gap_y[g] if g == 0 else rows_y[g - 1][1]
        hi = rows_y[g][0] if g < R else H
        ys += _gap_tracks(lo, hi, tracks[g])
    router = _Router(boxes, xs, ys)
    order = sorted(range(len(edges)), key=lambda k: (abs(row_of[edges[k]["from"]] - row_of[edges[k]["to"]]),
                                                    edges[k]["from"], edges[k]["to"]))
    routes = {}
    for k in order:
        a, b = edges[k]["from"], edges[k]["to"]
        routes[k] = router.straight(a, b) or router.route(a, b)
    out_edges = [{"from": e["from"], "to": e["to"], "label": e.get("label", ""), "points": routes[k] or [], "lb": None}
                 for k, e in enumerate(edges)]
    failed = _place_labels(out_edges, boxes, W, H)
    out_nodes = []
    for i in sorted(by):
        w, h, name, typ, drill = size[i]
        out_nodes.append({"id": i, "kind": by[i]["kind"], "x": xpos[i], "y": ypos[i], "w": w, "h": h,
                          "name": name, "type": typ, "drill": drill})
    return {"w": W, "h": H, "nodes": out_nodes, "edges": out_edges}, len(failed) + sum(1 for r in routes.values() if not r)


def layout(level):
    """Place every box and route every edge of one level. Deterministic. Tries a roomier grid when the
    first one leaves an edge unrouted, a label without room or a gate fault."""
    nodes, edges = level["nodes"], level["edges"]
    pairs = [(e["from"], e["to"]) for e in edges]
    layers = _order(_layers(nodes, edges), pairs)
    best = None
    for extra in range(3):
        lay, bad = _layout_once(nodes, edges, layers, extra)
        score = bad + len(check(lay))
        if best is None or score < best[0]:
            best = (score, lay)
        if score == 0:
            break
    return best[1]


def problems(model):
    """Every fault: the model rules first; when the model is sound, the gate on each laid-out level."""
    errs = validate(model)
    if errs:
        return errs
    out = []
    for lv in model["levels"]:
        rules = _rule_faults(lv["nodes"], lv["edges"])
        faults = rules or check(layout(lv))
        out += [f"level '{lv['id']}': {m}" for m in faults]
    return out


# ---------------------------------------------------------------- pages

def _ordered(model):
    return sorted(range(len(model["levels"])), key=lambda i: (model["levels"][i]["level"], i))


def _page_data(model):
    levels, order = {}, []
    for idx in _ordered(model):
        lv = model["levels"][idx]
        lay = layout(lv)
        info = {n["id"]: n for n in lv["nodes"]}
        nodes = []
        for n in lay["nodes"]:
            src = info[n["id"]]
            d = {"id": n["id"], "k": n["kind"], "x": n["x"], "y": n["y"], "w": n["w"], "h": n["h"],
                 "t": n["name"], "s": n["type"], "name": src["name"], "type": src["type"],
                 "d": src["purpose"], "srcs": src["sources"]}
            if src.get("drill_to"):
                d["to"] = src["drill_to"]
            for key in ("built", "planned", "open", "screens"):
                if key in src:
                    d[key] = src[key]
            nodes.append(d)
        edges = [{"a": e["from"], "b": e["to"], "l": e["label"], "p": e["points"], "lb": e["lb"]}
                 for e in lay["edges"]]
        levels[lv["id"]] = {"title": lv["title"], "level": lv["level"], "parent": lv.get("parent"),
                            "w": lay["w"], "h": lay["h"], "nodes": nodes, "edges": edges}
        order.append(lv["id"])
    return {"project": model["project"], "depth": model["depth"], "last": dict(model["last_checked"]),
            "order": order, "levels": levels}


def screen_files(model):
    return sorted({x["file"] for lv in model["levels"] for n in lv["nodes"] for x in n.get("screens", [])})


def load_screens(model, folder, link):
    """{file: what the page loads}. Every screenshot must be a picture inside the docs folder."""
    out, errs = {}, []
    for rel in screen_files(model):
        try:
            p = THEME.asset(folder, rel, THEME.IMAGES, 2 * 1024 * 1024)
        except ValueError as e:
            errs.append(f"screens: {e}")
            continue
        out[rel] = p.relative_to(Path(folder).resolve()).as_posix() if link else THEME.data_uri(p, THEME.IMAGES)
    if errs:
        raise ValueError("\n".join(errs))
    return out


THEME_VARS = {"bg": "bg", "ink": "fg", "muted": "dim", "panel": "card", "line": "bd", "brand": "brand",
              "accent": "accent", "link": "sys-link", "person": "person", "system": "sys", "container": "cont",
              "component": "comp", "external": "ext", "store": "store"}


def _embed(obj):
    s = json.dumps(obj, ensure_ascii=True, separators=(",", ":"))
    return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Architecture of @@TITLE@@</title>
<style>
:root{--bg:#fff;--fg:#1a1a1a;--dim:#5a6270;--line:#8a93a0;--card:#f6f8fa;--bd:#d0d7de;--person:#08427b;--sys:#1168bd;--cont:#438dd5;--comp:#85bbf0;--ext:#8c8c8c;--store:#438dd5;--accent:#e8590c;--sys-link:var(--sys)}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--dim:#9aa4b2;--line:#7d8590;--card:#161b22;--bd:#30363d}}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--fg)}
header{padding:.8rem 1.2rem;border-bottom:1px solid var(--bd);display:flex;gap:1rem;align-items:baseline;flex-wrap:wrap}
h1{font-size:1.05rem;margin:0}nav.crumbs{font-size:.95rem}nav.crumbs a{color:var(--sys-link);text-decoration:none}nav.crumbs a:hover{text-decoration:underline}
nav.crumbs span.sep{color:var(--dim);margin:0 .35rem}
.tabs{margin-left:auto;display:flex;gap:.4rem;flex-wrap:wrap}.tabs a{border:1px solid var(--bd);border-radius:6px;padding:.15rem .6rem;color:var(--fg);text-decoration:none;font-size:.85rem}
.tabs a[aria-current=true]{background:var(--sys);color:#fff;border-color:var(--sys)}
main{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:1rem;padding:1rem 1.2rem}
@media (max-width:900px){main{grid-template-columns:1fr}}
.stage{border:1px solid var(--bd);border-radius:8px;background:var(--card);padding:.5rem;overflow:auto}
svg{width:100%;height:auto;display:block}
.node{cursor:pointer}.node:focus{outline:none}.node:focus rect,.node:focus-visible rect{stroke:var(--accent);stroke-width:4}
.node rect{stroke-width:2;transition:filter .1s}.node:hover rect{filter:brightness(1.12)}
.node text{fill:#fff;pointer-events:none}.node .t{font-weight:700;font-size:15px}.node .s{font-size:12px;opacity:.92}
.node.sel rect{stroke:var(--accent);stroke-width:4}
.drill .badge{fill:#fff;stroke:none}.drill .bt{fill:var(--sys);font-size:11px;font-weight:700}
.edge{stroke:var(--line);stroke-width:1.8;fill:none}.arrow{fill:var(--line)}.elabel rect{fill:var(--card);stroke:var(--bd)}.elabel text{fill:var(--fg);font-size:12px}
aside{border:1px solid var(--bd);border-radius:8px;padding:1rem;background:var(--card);align-self:start}
aside h2{margin:.1rem 0 .3rem;font-size:1.05rem}aside .kind{color:var(--dim);font-size:.85rem;margin:0 0 .6rem}
aside .go{display:inline-block;margin:.5rem 0;padding:.35rem .8rem;border-radius:6px;background:var(--sys);color:#fff;text-decoration:none;font-weight:600}
aside h3{font-size:.9rem;margin:.9rem 0 .2rem}aside ul{margin:.2rem 0 .2rem 1.1rem;padding:0;font-size:.9rem}
.hint{color:var(--dim);font-size:.88rem}
.legend{display:flex;gap:1rem;flex-wrap:wrap;margin:.6rem 0 0;font-size:.82rem;color:var(--dim)}.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:.3rem;vertical-align:-1px}
footer{padding:0 1.2rem 1.2rem;color:var(--dim);font-size:.85rem}
header.brand{background:var(--brand);color:var(--brand-ink)}header.brand a,header.brand nav.crumbs a,header.brand .sep{color:inherit}
header.brand .tabs a{color:inherit;border-color:currentColor}header.brand .tabs a[aria-current=true]{background:var(--accent);color:#111;border-color:var(--accent)}
header img.logo{height:28px;align-self:center}
.about{flex-basis:100%;margin:0;font-size:.9rem;opacity:.85}
.kpis{display:flex;gap:1.4rem;flex-wrap:wrap;flex-basis:100%}.kpis b{display:block;font-size:1.4rem;line-height:1.1}.kpis span{font-size:.8rem;opacity:.85}
.node .barbg{fill:rgba(0,0,0,.28);stroke:none}.node .barfg{fill:#8ce99a;stroke:none}.node .bar-t{font-size:10px;font-weight:700}
.node.planned>rect:first-of-type{stroke-dasharray:7 5;stroke:var(--accent);opacity:.72}
.meter{height:8px;border-radius:4px;background:var(--bd);overflow:hidden}.meter span{display:block;height:100%;background:var(--accent)}
.shots{display:grid;grid-template-columns:repeat(2,1fr);gap:.5rem}
.shot{all:unset;cursor:zoom-in;border:1px solid var(--bd);border-radius:6px;overflow:hidden;background:var(--bg)}.shot:focus-visible{outline:3px solid var(--accent)}
.shot img{display:block;width:100%;aspect-ratio:16/10;object-fit:cover;object-position:top}.shot span{display:block;font-size:.75rem;padding:.2rem .4rem}
dialog{border:0;border-radius:8px;padding:.6rem;max-width:min(1200px,96vw);max-height:94vh;background:var(--bg);color:var(--fg)}
dialog::backdrop{background:rgba(0,0,0,.8)}dialog img{display:block;max-width:100%;margin-top:.5rem}
@@THEME@@
</style></head><body>
<header@@HEADCLASS@@>@@LOGO@@<h1>@@TITLE@@</h1><nav class="crumbs" id="crumbs" aria-label="Breadcrumb"></nav>
<div class="tabs" id="tabs" role="tablist" aria-label="Levels"></div>@@ABOUT@@</header>
<main><section><div class="stage"><svg id="svg" role="img" aria-label="Architecture diagram"></svg>
<noscript><p class="hint">This page draws its diagram with a script. README.md next to it has the same facts as text.</p></noscript></div>
<div class="legend"><span><i style="background:var(--person)"></i>Person</span><span><i style="background:var(--sys)"></i>System</span><span><i style="background:var(--cont)"></i>Container</span><span><i style="background:var(--comp)"></i>Component</span><span><i style="background:var(--ext)"></i>External</span><span><b style="color:var(--sys)">&#9656;</b> opens the next level</span></div></section>
<aside id="panel" aria-live="polite"></aside></main>
<dialog id="lb"><form method="dialog"><button autofocus>Close</button> <span id="lbt"></span></form><img id="lbi" alt=""></dialog>
<footer>Made from architecture.json by gen_arch.py. Last checked against commit @@COMMIT@@ on @@DATE@@. @@LOADS@@</footer>
<script type="application/json" id="data">@@DATA@@</script>
<script type="application/json" id="screens">@@SCREENS@@</script>
<script>
(function(){
"use strict";
var D=JSON.parse(document.getElementById("data").textContent),V=D.levels;
var SC=JSON.parse(document.getElementById("screens").textContent),INK=@@INK@@;
var lb=document.getElementById("lb");
var svg=document.getElementById("svg"),crumbs=document.getElementById("crumbs"),panel=document.getElementById("panel"),tabs=document.getElementById("tabs");
var NS=svg.namespaceURI;
var COL={person:"var(--person)",system:"var(--sys)",container:"var(--cont)",component:"var(--comp)",external:"var(--ext)",store:"var(--store)"};
var KIND={person:"Person",system:"Software system",container:"Container",component:"Component",external:"External system",store:"Data store"};
function esc(s){return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;")}
function el(n,a,p,t){var e=document.createElementNS(NS,n);for(var k in a)e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;if(p)p.appendChild(e);return e}
function trail(id){var o=[],v=id;while(v){o.unshift(v);v=V[v].parent}return o}
function show(id,sel){
 var v=V[id];
 while(svg.firstChild)svg.removeChild(svg.firstChild);
 svg.setAttribute("viewBox","0 0 "+v.w+" "+v.h);svg.style.minWidth=Math.min(v.w,720)+"px";
 v.edges.forEach(function(e){
  if(e.p.length<2)return;
  el("path",{"class":"edge",d:"M"+e.p.map(function(q){return q[0]+" "+q[1]}).join(" L")},svg);
  var n=e.p.length,a=e.p[n-2],b=e.p[n-1],dx=Math.sign(b[0]-a[0]),dy=Math.sign(b[1]-a[1]);
  el("polygon",{"class":"arrow",points:b[0]+","+b[1]+" "+(b[0]-10*dx-5*dy)+","+(b[1]-10*dy+5*dx)+" "+(b[0]-10*dx+5*dy)+","+(b[1]-10*dy-5*dx)},svg)});
 v.edges.forEach(function(e){
  if(!e.l||!e.lb)return;
  var g=el("g",{"class":"elabel"},svg);
  el("rect",{x:e.lb[0],y:e.lb[1],width:e.lb[2],height:e.lb[3],rx:4},g);
  el("text",{x:e.lb[0]+e.lb[2]/2,y:e.lb[1]+e.lb[3]/2+4,"text-anchor":"middle"},g,e.l)});
 v.nodes.forEach(function(n){
  var g=el("g",{"class":"node"+(n.to?" drill":"")+(sel===n.id?" sel":""),tabindex:0,role:"button","aria-label":n.name+", "+n.type+(n.to?". Press Enter to open the next level.":". Press Enter for details.")},svg);
  el("rect",{x:n.x,y:n.y,width:n.w,height:n.h,rx:n.k==="person"?30:8,fill:COL[n.k],stroke:n.k==="external"?"#6b6b6b":"rgba(0,0,0,.25)"},g);
  if(n.planned)g.classList.add("planned");
  var bar=n.built==null?0:16;
  var tx=INK[n.k]||(n.k==="component"?"#0b2a4a":"#fff"),nt=n.t.length,ns=n.s.length,hh=nt*18+ns*15+(n.to?22:0)+bar,y=n.y+(n.h-hh)/2,i;
  if(bar){var by=y+nt*18+ns*15+5,bw=Math.min(n.w-24,120),bx=n.x+(n.w-bw-30)/2;
   el("rect",{"class":"barbg",x:bx,y:by,width:bw,height:7,rx:3},g);el("rect",{"class":"barfg",x:bx,y:by,width:bw*n.built/100,height:7,rx:3},g);
   el("text",{"class":"bar-t",x:bx+bw+5,y:by+7,style:"fill:"+tx},g,n.built+"%")}
  for(i=0;i<nt;i++)el("text",{x:n.x+n.w/2,y:y+14+i*18,"text-anchor":"middle","class":"t",style:"fill:"+tx},g,n.t[i]);
  for(i=0;i<ns;i++)el("text",{x:n.x+n.w/2,y:y+nt*18+12+i*15,"text-anchor":"middle","class":"s",style:"fill:"+tx},g,n.s[i]);
  if(n.to){el("rect",{"class":"badge",x:n.x+n.w/2-48,y:y+hh-19,width:96,height:18,rx:9},g);el("text",{"class":"bt",x:n.x+n.w/2,y:y+hh-6,"text-anchor":"middle"},g,"drill down \\u25b8")}
  g.addEventListener("click",function(){pick(id,n.id)});
  g.addEventListener("dblclick",function(){if(n.to)go(n.to)});
  g.addEventListener("keydown",function(ev){
   if(ev.key==="Enter"){ev.preventDefault();if(n.to)go(n.to);else pick(id,n.id)}
   if(ev.key===" "){ev.preventDefault();pick(id,n.id)}})});
 crumbs.innerHTML=trail(id).map(function(x,i,a){return i<a.length-1?'<a href="#'+esc(x)+'">'+esc(V[x].title)+'</a><span class="sep">/</span>':"<strong>"+esc(V[x].title)+"</strong>"}).join("");
 tabs.innerHTML=D.order.map(function(k){return '<a href="#'+esc(k)+'" role="tab"'+(k===id?' aria-current="true"':"")+">"+esc(V[k].level+" "+V[k].title)+"</a>"}).join("");
 document.title=V[id].title+" - "+D.project;
 pick(id,sel||null)}
function pick(vid,nid){
 var v=V[vid],n=null,i;
 for(i=0;i<v.nodes.length;i++)if(v.nodes[i].id===nid)n=v.nodes[i];
 var gs=svg.querySelectorAll(".node");
 for(i=0;i<gs.length;i++)gs[i].classList.toggle("sel",!!n&&v.nodes[i].id===nid);
 var last='<h3>Last checked</h3><p class="hint">against commit <code>'+esc(D.last.commit)+"</code> on "+esc(D.last.date)+"</p>";
 if(!n){panel.innerHTML="<h2>"+esc(v.title)+'</h2><p class="hint">Level '+esc(v.level)+" of "+esc(D.depth)+". Click a box for what it is and where it comes from. Boxes with <b style=\\"color:var(--sys)\\">drill down &#9656;</b> open the next level. Use Tab and Enter from the keyboard; the browser Back button goes up a level.</p>"+last;return}
 panel.innerHTML="<h2>"+esc(n.name)+'</h2><p class="kind">'+esc(KIND[n.k])+" &middot; "+esc(n.type)+"</p><p>"+esc(n.d)+"</p>"
  +(n.planned?"<p><strong>Planned, not built.</strong></p>":"")
  +(n.built!=null?'<p>Built: <strong>'+esc(n.built)+'%</strong></p><div class="meter"><span style="width:'+Number(n.built)+'%"></span></div>':"")
  +(n.to?'<a class="go" href="#'+esc(n.to)+'">Open '+esc(V[n.to].title)+" &#9656;</a>":"")
  +(n.screens&&n.screens.length?'<h3>Screens</h3><div class="shots">'+n.screens.map(function(x){return '<button type="button" class="shot" data-f="'+esc(x.file)+'" data-c="'+esc(x.caption)+'"><img loading="lazy" src="'+esc(SC[x.file])+'" alt=""><span>'+esc(x.caption)+"</span></button>"}).join("")+"</div>":"")
  +(n.open&&n.open.length?"<h3>Open points</h3><ul>"+n.open.map(function(s){return "<li>"+esc(s)+"</li>"}).join("")+"</ul>":"")
  +"<h3>Sources</h3><ul>"+(n.srcs.length?n.srcs.map(function(s){return "<li><code>"+esc(s)+"</code></li>"}).join(""):"<li>none listed</li>")+"</ul>"+last}
function go(id){location.hash=id}
var started=false;
function route(){var h="";try{h=decodeURIComponent((location.hash||"").slice(1))}catch(e){}
 show(Object.prototype.hasOwnProperty.call(V,h)?h:D.order[0]);
 if(started){var f=svg.querySelector(".node");if(f)f.focus()}
 started=true}
panel.addEventListener("click",function(ev){var b=ev.target.closest(".shot");if(!b)return;
 var f=b.getAttribute("data-f");document.getElementById("lbi").src=SC[f];document.getElementById("lbi").alt=b.getAttribute("data-c");
 document.getElementById("lbt").textContent=b.getAttribute("data-c");lb.showModal()});
addEventListener("hashchange",route);
addEventListener("keydown",function(ev){if(ev.key==="Escape"&&!lb.open){var h="";try{h=decodeURIComponent((location.hash||"").slice(1))}catch(e){}var p=Object.prototype.hasOwnProperty.call(V,h)&&V[h].parent;if(p)go(p)}});
route();
})();
</script></body></html>
"""


def render_html(model, theme=None, screens=None, linked=False):
    data = _page_data(model)
    theme = theme or {"name": "", "logo": "", "colors": {}, "heading": "", "body": "", "font_css": ""}
    screens = screens if screens is not None else {f: f for f in screen_files(model)}
    colors = theme["colors"]
    ink = {k: THEME.ink_on(colors[k]) for k in KINDS if k in colors}
    about = (f'<p class="about">{html.escape(model["intro"])}</p>' if model.get("intro") else "")
    if model.get("kpis"):
        about += '<div class="kpis">' + "".join(
            f'<div><b>{html.escape(k["value"])}</b><span>{html.escape(k["label"])}</span></div>'
            for k in model["kpis"]) + "</div>"
    vals = {"TITLE": html.escape(theme["name"] or model["project"], quote=True),
            "COMMIT": html.escape(model["last_checked"]["commit"]), "DATE": html.escape(model["last_checked"]["date"]),
            "DATA": _embed(data), "SCREENS": _embed(screens), "INK": _embed(ink),
            "THEME": THEME.css(theme, THEME_VARS), "HEADCLASS": ' class="brand"' if "brand" in colors else "",
            "LOGO": f'<img class="logo" src="{theme["logo"]}" alt="">' if theme["logo"] else "", "ABOUT": about,
            "LOADS": ("Screenshots load from the files next to this page." if linked and screens
                      else "Nothing is loaded from outside this file.")}
    return re.sub(r"@@(TITLE|COMMIT|DATE|DATA|SCREENS|INK|THEME|HEADCLASS|LOGO|ABOUT|LOADS)@@",
                  lambda m: vals[m.group(1)], PAGE)


LEVEL_TEXT = {1: "System context: the system, the people who use it and the other systems it talks to.",
              2: "Containers: the separately running or deployable parts and how they talk to each other.",
              3: "Components: the main building blocks inside one container.",
              4: "Code: the classes or functions inside one component."}


def _md(s):
    s = " ".join(str(s).split())
    for a, b in (("\\", "\\\\"), ("*", "\\*"), ("`", "\\`"), ("<", "&lt;"), (">", "&gt;"), ("](", "]\\(")):
        s = s.replace(a, b)
    return s


def render_readme(model):
    lc = model["last_checked"]
    last = f"Last checked against commit {lc['commit']} on {lc['date']}"
    levels = [model["levels"][i] for i in _ordered(model)]
    title = {lv["id"]: f"Level {lv['level']}: {lv['title']}" for lv in levels}
    out = [f"# {_md(model['project'])}: architecture", "",
           "This folder holds the architecture of the project in the C4 style: a few levels, each one zooming in "
           "on a box of the level above. `index.html` is the diagram page. This file says the same in words.", "",
           f"Depth: {model['depth']} (levels 1 to {model['depth']}).", "", last, "",
           "## How to open the diagrams", "",
           "- Double-click `index.html` to open it in your browser. Click a box to see what it is and where it "
           "comes from. A box marked `drill down` opens the next level; the browser Back button goes up again.",
           "- Or serve the folder and open the address it prints: run `python3 -m http.server` in this folder.",
           "- GitHub shows the source of an HTML file, not the page. Open the file from your own computer or serve it.",
           "- Nothing is loaded from the internet; the page is one file.", "",
           "A claim the code could not prove is marked [UNVERIFIED].", "",
           "## Index", ""]
    out += [f"- {_md(title[lv['id']])}" for lv in levels]
    out.append("")
    for lv in levels:
        names = {n["id"]: n["name"] for n in lv["nodes"]}
        out += [f"## {_md(title[lv['id']])}", "", LEVEL_TEXT[lv["level"]], "", "Parts:", ""]
        for n in lv["nodes"]:
            line = f"- **{_md(n['name'])}** ({_md(n['kind'])}, {_md(n['type'])}): {_md(n['purpose'])}"
            if n.get("planned"):
                line += " Planned, not built."
            if "built" in n:
                line += f" Built: {n['built']}%."
            if n.get("open"):
                line += " Open: " + "; ".join(_md(x) for x in n["open"]) + "."
            if n.get("drill_to"):
                line += f" Opens: {_md(title[n['drill_to']])}."
            out.append(line)
        if lv["edges"]:
            out += ["", "Connections:", ""]
            for e in lv["edges"]:
                out.append(f"- {_md(names[e['from']])} to {_md(names[e['to']])}" + (f": {_md(e['label'])}" if e["label"] else ""))
        srcs = sorted({s for n in lv["nodes"] for s in n["sources"]})
        out += ["", "Sources:", ""]
        out += [f"- `{s.replace(chr(96), chr(39))}`" for s in srcs] or ["- none listed"]
        out += ["", last, ""]
    return "\n".join(out)


# ---------------------------------------------------------------- command line

def _fail(msgs):
    for m in msgs:
        print(f"gen_arch: {m}", file=sys.stderr)
    return 1


def main(argv):
    usage = "usage: python3 gen_arch.py <docs folder> [--theme theme.json] [--link-screens]"
    args, theme_file, link = list(argv), None, False
    if "--link-screens" in args:
        args.remove("--link-screens")
        link = True
    if "--theme" in args:
        i = args.index("--theme")
        if i + 1 >= len(args):
            return _fail([usage])
        theme_file = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        return _fail([usage])
    folder = Path(args[0])
    src = folder / "architecture.json"
    if not folder.is_dir():
        return _fail([f"no such folder: {folder}"])
    if not src.is_file():
        return _fail([f"no architecture.json in {folder}; write the model first"])
    try:
        model = json.loads(src.read_text(encoding="utf-8"))
    except (ValueError, OSError, RecursionError) as e:
        return _fail([f"{src} is not valid JSON: {str(e)[:120]}"])
    msgs = problems(model)
    if msgs:
        return _fail(msgs)
    try:
        theme, screens = THEME.load(folder, theme_file), load_screens(model, folder, link)
    except ValueError as e:
        return _fail(str(e).split("\n"))
    page, readme = render_html(model, theme, screens, link), render_readme(model)
    cross = sum(count_crossings(layout(lv)) for lv in model["levels"])
    with open(folder / "index.html", "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    with open(folder / "README.md", "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)
    nodes = sum(len(lv["nodes"]) for lv in model["levels"])
    edges = sum(len(lv["edges"]) for lv in model["levels"])
    print(f"gen_arch: {len(model['levels'])} levels, {nodes} nodes, {edges} edges, {cross} edge crossings; "
          f"wrote {folder / 'index.html'} and {folder / 'README.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
