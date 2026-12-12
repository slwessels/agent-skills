#!/usr/bin/env python3
"""Process and journey diagram generator (standard library only, no network).

Usage: python3 gen_flow.py generate|check|spec <folder>

Reads <folder>/flow.json (a model with no coordinates). `check` validates the model and the layout and
writes nothing. `generate` also writes <folder>/index.html (one self-contained page: swimlane process,
user journey with wireframes, state view). `spec` writes <folder>/spec.md. Exit 1 with one line per
problem and nothing written if the model or the layout breaks a rule. The same model gives the same bytes.
"""
import heapq
import html
import json
import re
import sys
from pathlib import Path

ACTOR_KINDS = ("customer", "back office", "system", "third party")
STEP_KINDS = ("start", "step", "decision", "end")
BLOCK_TYPES = ("heading", "text", "input", "button", "list", "image", "link")
FEELINGS = ("good", "okay", "bad")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
COORD_KEYS = {"x", "y", "w", "h", "width", "height", "points", "position", "pos", "left", "top", "coords",
              "coordinates"}
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
LIMITS = {"actors": 8, "lanes": 8, "steps": 40, "stages": 8, "jsteps": 16, "statuses": 14, "moves": 30,
          "blocks": 10}


# ---------------------------------------------------------------- text helpers

def wrap(text, width):
    """Greedy word wrap; words longer than the width are cut."""
    lines, cur = [], ""
    for word in text.split():
        while len(word) > width:
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(word[:width])
            word = word[width:]
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- model check

def _keys(d, required, optional, where, errs):
    for k in d:
        if k in COORD_KEYS:
            errs.append(f"{where}: '{k}' is a coordinate; the model holds no coordinates, the script places everything")
        elif k not in required and k not in optional:
            errs.append(f"{where}: unknown key '{k}'")
    for k in required:
        if k not in d:
            errs.append(f"{where}: missing key '{k}'")


def _text(d, key, where, errs, maxlen, required=True):
    """Return d[key] when it is clean text, else None (and say why)."""
    if key not in d:
        return None
    v = d[key]
    if not isinstance(v, str):
        errs.append(f"{where}: '{key}' must be text")
    elif not v.strip():
        if required:
            errs.append(f"{where}: '{key}' must not be empty")
    elif CTRL.search(v) or "\n" in v:
        errs.append(f"{where}: '{key}' has a control character or line break")
    elif len(v) > maxlen:
        errs.append(f"{where}: '{key}' is {len(v)} characters; the limit is {maxlen}")
    else:
        return v
    return None


def _list(d, key, where, errs, limit):
    v = d.get(key)
    if key in d and not isinstance(v, list):
        errs.append(f"{where}: '{key}' must be a list")
        return []
    v = v or []
    if len(v) > limit:
        errs.append(f"{where}: '{key}' has {len(v)} items; the limit is {limit}")
    return [x for x in v if isinstance(x, dict) or errs.append(f"{where}: every item of '{key}' must be an object")]


def _in(x, coll):
    """x is a text id that is in coll (a list or dict where an id belongs is just 'not in')."""
    return isinstance(x, str) and x in coll


def _ids(items, what, errs):
    """Check id format and uniqueness; return the set of good ids."""
    seen = set()
    for it in items:
        i = it.get("id")
        if not isinstance(i, str) or not ID_RE.match(i):
            errs.append(f"{what} id {i!r} is not valid (letters, digits, - and _, up to 40 characters)")
        elif i in seen:
            errs.append(f"duplicate {what} id '{i}'")
        else:
            seen.add(i)
    return seen


def validate(m):
    """One message per fault; [] when the model is sound."""
    if not isinstance(m, dict):
        return ["flow.json must hold one object"]
    errs = []
    _keys(m, ("project", "actors", "lanes", "steps", "journey", "states"), ("summary", "never"), "model", errs)
    _text(m, "project", "model", errs, 60)
    _text(m, "summary", "model", errs, 300)
    nv = m.get("never", [])
    if not isinstance(nv, list) or not all(isinstance(x, str) and x.strip() and len(x) <= 200 for x in nv):
        errs.append("model: 'never' must be a list of short texts")
    actors = _list(m, "actors", "model", errs, LIMITS["actors"])
    lanes = _list(m, "lanes", "model", errs, LIMITS["lanes"])
    steps = _list(m, "steps", "model", errs, LIMITS["steps"])
    if not actors:
        errs.append("model: at least one actor is needed")
    for a in actors:
        w = f"actor '{a.get('id')}'"
        _keys(a, ("id", "name", "kind"), (), w, errs)
        _text(a, "name", w, errs, 30)
        if "kind" in a and a["kind"] not in ACTOR_KINDS:
            errs.append(f"{w}: 'kind' must be one of {', '.join(ACTOR_KINDS)}")
    actor_ids = _ids(actors, "actor", errs)
    for ln in lanes:
        w = f"lane '{ln.get('id')}'"
        _keys(ln, ("id", "name", "actor"), (), w, errs)
        _text(ln, "name", w, errs, 30)
        if "actor" in ln and not _in(ln["actor"], actor_ids):
            errs.append(f"{w}: no actor '{ln['actor']}'; every lane needs an actor")
    lane_ids = _ids(lanes, "lane", errs)
    step_ids = _ids(steps, "step", errs)
    starts = ends = 0
    for s in steps:
        w = f"step '{s.get('id')}'"
        _keys(s, ("id", "kind", "lane", "label"), ("data_in", "data_out", "next", "unknown"), w, errs)
        kind = s.get("kind")
        if "kind" in s and kind not in STEP_KINDS:
            errs.append(f"{w}: 'kind' must be one of {', '.join(STEP_KINDS)}")
        starts += kind == "start"
        ends += kind == "end"
        if "lane" in s and not _in(s["lane"], lane_ids):
            errs.append(f"{w}: no lane '{s['lane']}'")
        lab = _text(s, "label", w, errs, 54)
        if lab and len(wrap(lab, 15 if kind == "decision" else 19)) > 3:
            errs.append(f"{w}: label does not fit its box (3 short lines); shorten it")
        for k in ("data_in", "data_out", "unknown"):
            _text(s, k, w, errs, 200)
        nxt = s.get("next", [])
        if not isinstance(nxt, list) or not all(isinstance(b, dict) for b in nxt):
            errs.append(f"{w}: 'next' must be a list of branches")
            continue
        if kind == "end" and nxt:
            errs.append(f"{w}: an end has no next step")
        elif kind in ("start", "step") and len(nxt) != 1:
            errs.append(f"{w}: a {kind} needs exactly one next step (it has {len(nxt)}); use a decision to branch")
        elif kind == "decision":
            if len(nxt) < 2:
                errs.append(f"{w}: a decision needs at least two branches (it has {len(nxt)})")
            labs = [b.get("label") for b in nxt]
            if len({x for x in labs if isinstance(x, str)}) != len([x for x in labs if isinstance(x, str)]):
                errs.append(f"{w}: two branches have the same label")
        for b in nxt:
            _keys(b, ("to",), ("label",), f"{w} branch", errs)
            if not _in(b.get("to"), step_ids):
                errs.append(f"{w}: branch goes to '{b.get('to')}', which is not a step")
            if b.get("to") == s.get("id"):
                errs.append(f"{w}: a step cannot lead to itself")
            if kind == "decision":
                if not isinstance(b.get("label"), str) or not b["label"].strip():
                    errs.append(f"{w}: every decision branch needs a label")
            if "label" in b:
                _text(b, "label", f"{w} branch", errs, 24, required=kind == "decision")
    if not starts:
        errs.append("model: no step of kind 'start'")
    if not ends:
        errs.append("model: no step of kind 'end'")
    errs += _reachability(steps, step_ids)
    jour, stages, jsteps = _journey_check(m, step_ids, errs)
    _states_check(m, errs)
    return errs


def _reachability(steps, ids):
    """Every step must be reachable from a start and able to reach an end (bad references are ignored here)."""
    steps = [s for s in steps if _in(s.get("id"), ids)]
    out = {s["id"]: [b["to"] for b in s["next"] if isinstance(b, dict) and _in(b.get("to"), ids)]
           if isinstance(s.get("next"), list) else [] for s in steps}
    back = {i: [] for i in out}
    for a, bs in out.items():
        for b in bs:
            back[b].append(a)

    def reach(roots, adj):
        seen, todo = set(roots), list(roots)
        while todo:
            for n in adj[todo.pop()]:
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        return seen

    fwd = reach([s["id"] for s in steps if s.get("kind") == "start"], out)
    can_end = reach([s["id"] for s in steps if s.get("kind") == "end"], back)
    errs = []
    for s in steps:
        if s["id"] not in fwd:
            errs.append(f"step '{s['id']}' cannot be reached from a start")
        elif s["id"] not in can_end:
            errs.append(f"step '{s['id']}' cannot reach an end")
    return errs


def _journey_check(m, step_ids, errs):
    j = m.get("journey")
    if not isinstance(j, dict):
        if "journey" in m:
            errs.append("journey: must be an object")
        return None, [], []
    _keys(j, ("stages",), (), "journey", errs)
    stages = _list(j, "stages", "journey", errs, LIMITS["stages"])
    if not stages:
        errs.append("journey: at least one stage is needed")
    _ids(stages, "stage", errs)
    jsteps = []
    for st in stages:
        w = f"stage '{st.get('id')}'"
        _keys(st, ("id", "name", "steps"), (), w, errs)
        _text(st, "name", w, errs, 30)
        sub = _list(st, "steps", w, errs, LIMITS["jsteps"])
        if not sub:
            errs.append(f"{w}: a stage needs at least one step")
        jsteps += sub
    if len(jsteps) > LIMITS["jsteps"]:
        errs.append(f"journey: {len(jsteps)} steps; the limit is {LIMITS['jsteps']}")
    _ids(jsteps, "journey step", errs)
    for s in jsteps:
        w = f"journey step '{s.get('id')}'"
        _keys(s, ("id", "label", "touchpoint", "wireframe", "goal", "pain"), ("feeling", "triggers", "unknown"),
              w, errs)
        for k, n in (("label", 40), ("touchpoint", 40), ("goal", 100), ("pain", 100), ("unknown", 200)):
            _text(s, k, w, errs, n)
        if "feeling" in s and s["feeling"] not in FEELINGS:
            errs.append(f"{w}: 'feeling' must be one of {', '.join(FEELINGS)}")
        trig = s.get("triggers", [])
        if not isinstance(trig, list):
            errs.append(f"{w}: 'triggers' must be a list of process step ids")
            trig = []
        for t in trig:
            if not _in(t, step_ids):
                errs.append(f"{w}: triggers process step '{t}', which does not exist")
        blocks = _list(s, "wireframe", w, errs, LIMITS["blocks"])
        if "wireframe" in s and not blocks:
            errs.append(f"{w}: the wireframe needs at least one block")
        for b in blocks:
            _keys(b, ("type", "label"), (), f"{w} wireframe block", errs)
            if "type" in b and b["type"] not in BLOCK_TYPES:
                errs.append(f"{w}: wireframe block type must be one of {', '.join(BLOCK_TYPES)}")
            _text(b, "label", f"{w} wireframe block", errs, 40)
    return j, stages, jsteps


def _states_check(m, errs):
    st = m.get("states")
    if not isinstance(st, dict):
        if "states" in m:
            errs.append("states: must be an object")
        return
    _keys(st, ("record", "statuses", "moves"), (), "states", errs)
    _text(st, "record", "states", errs, 40)
    sts = _list(st, "statuses", "states", errs, LIMITS["statuses"])
    mvs = _list(st, "moves", "states", errs, LIMITS["moves"])
    ids = _ids(sts, "status", errs)
    for s in sts:
        w = f"status '{s.get('id')}'"
        _keys(s, ("id", "name"), ("initial", "final", "unknown"), w, errs)
        n = _text(s, "name", w, errs, 38)
        if n and len(wrap(n, 19)) > 2:
            errs.append(f"{w}: name does not fit its box (2 short lines); shorten it")
        _text(s, "unknown", w, errs, 200)
        for f in ("initial", "final"):
            if f in s and not isinstance(s[f], bool):
                errs.append(f"{w}: '{f}' must be true or false")
    if not any(s.get("initial") is True for s in sts):
        errs.append("states: no status is marked initial")
    if not any(s.get("final") is True for s in sts):
        errs.append("states: no status is marked final")
    for mv in mvs:
        w = f"move {mv.get('from')} -> {mv.get('to')}"
        _keys(mv, ("from", "to", "label", "by"), ("unknown",), w, errs)
        _text(mv, "label", w, errs, 24)
        _text(mv, "by", w, errs, 40)
        _text(mv, "unknown", w, errs, 200)
        for e in ("from", "to"):
            if not _in(mv.get(e), ids):
                errs.append(f"{w}: '{mv.get(e)}' is not a status")
        if mv.get("from") == mv.get("to"):
            errs.append(f"{w}: a move cannot start and end in the same status")
    ins = {mv["to"] for mv in mvs if isinstance(mv.get("to"), str)}
    outs = {mv["from"] for mv in mvs if isinstance(mv.get("from"), str)}
    for s in sts:
        if not _in(s.get("id"), ids):
            continue
        if s["id"] not in ins and s.get("initial") is not True:
            errs.append(f"status '{s['id']}' has no way in (no move leads to it and it is not initial)")
        if s["id"] not in outs and s.get("final") is not True:
            errs.append(f"status '{s['id']}' has no way out (no move leaves it and it is not final)")


# ---------------------------------------------------------------- layout

G = 10            # routing grid, pixels
INFL = 20         # lines keep this far from boxes
COLW, SLOT, LABEL_W = 280, 120, 120
STEP_COST, BEND, PARALLEL, CROSS, PORT_USED = 10, 40, 60, 25, 80
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))   # right, down, left, up


def ranks(ids, pairs, roots):
    """Column of each node: longest path from a root, ignoring loop-back edges."""
    adj = {i: [] for i in ids}
    for a, b in pairs:
        adj[a].append(b)
    state, order, back = {}, [], set()

    def dfs(u):
        state[u] = 1
        for v in adj[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2
        order.append(u)

    for r in list(roots) + list(ids):
        if r not in state:
            dfs(r)
    rank = {i: 0 for i in ids}
    for u in reversed(order):
        for v in adj[u]:
            if (u, v) not in back and u != v:
                rank[v] = max(rank[v], rank[u] + 1)
    return rank


def _overlap(a, b):
    """Strict overlap of two (x, y, w, h) rectangles."""
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _seg_rect(p, q):
    return (min(p[0], q[0]), min(p[1], q[1]), abs(p[0] - q[0]), abs(p[1] - q[1]))


def _seg_hits(p, q, r):
    """Does segment p-q pass through the inside of rectangle r (touching the border is fine)?"""
    x, y, w, h = _seg_rect(p, q)
    return x < r[0] + r[2] and x + w > r[0] and y < r[1] + r[3] and y + h > r[1]


def _crosses(p, q, a, b):
    """Do two orthogonal segments cross or overlap?"""
    r1, r2 = _seg_rect(p, q), _seg_rect(a, b)
    return (r1[0] <= r2[0] + r2[2] and r2[0] <= r1[0] + r1[2] and r1[1] <= r2[1] + r2[3]
            and r2[1] <= r1[1] + r1[3])


class Router:
    def __init__(self, boxes, width, height, left):
        self.boxes, self.left, self.w, self.h = boxes, left, width, height
        self.blocked = set()
        for b in boxes.values():
            for gx in range((b["x"] - INFL) // G + 1, (b["x"] + b["w"] + INFL) // G):
                for gy in range((b["y"] - INFL) // G + 1, (b["y"] + b["h"] + INFL) // G):
                    self.blocked.add((gx, gy))
        self.used = {}
        self.ports_used = set()

    def free(self, gx, gy):
        return (self.left // G + 1 <= gx <= self.w // G - 1 and 1 <= gy <= self.h // G - 1
                and (gx, gy) not in self.blocked)

    def ports(self, bid):
        b = self.boxes[bid]
        cx, cy = b["x"] + b["w"] // 2, b["y"] + b["h"] // 2
        multi = b["kind"] in ("step", "state")
        ox = (-20, 0, 20) if multi else (0,)
        oy = (-40, 0, 40) if multi and b["w"] >= 160 else (0,)
        out = []
        for o in ox:
            out.append((bid, "r", o, (b["x"] + b["w"] + INFL, cy + o), 0, (b["x"] + b["w"], cy + o)))
            out.append((bid, "l", o, (b["x"] - INFL, cy + o), 2, (b["x"], cy + o)))
        for o in oy:
            out.append((bid, "b", o, (cx + o, b["y"] + b["h"] + INFL), 1, (cx + o, b["y"] + b["h"])))
            out.append((bid, "t", o, (cx + o, b["y"] - INFL), 3, (cx + o, b["y"])))
        return [p for p in out if self.free(p[3][0] // G, p[3][1] // G)]

    def route(self, a, b):
        srcs, dsts = self.ports(a), self.ports(b)
        targets = {(p[3][0] // G, p[3][1] // G): p for p in dsts}
        if not srcs or not targets:
            return None
        heap, best, par, n = [], {}, {}, 0

        def h(x, y):
            return min(abs(x - tx) + abs(y - ty) for tx, ty in targets) * STEP_COST

        for p in srcs:
            g = PORT_USED if p[:3] in self.ports_used else 0
            s = (p[3][0] // G, p[3][1] // G, p[4])
            if g < best.get(s, 1e9):
                best[s], par[s] = g, (None, p)
                n += 1
                heapq.heappush(heap, (g + h(s[0], s[1]), n, g, s))
        done = None
        while heap:
            _, _, g, s = heapq.heappop(heap)
            if s[2] == -1:
                done = s
                break
            if g > best.get(s, 1e9):
                continue
            x, y, d = s
            if (x, y) in targets:
                p = targets[(x, y)]
                extra = (0 if d == (p[4] + 2) % 4 else BEND) + (PORT_USED if p[:3] in self.ports_used else 0)
                fin = (x, y, -1)
                if g + extra < best.get(fin, 1e9):
                    best[fin], par[fin] = g + extra, (s, p)
                    n += 1
                    heapq.heappush(heap, (g + extra, n, g + extra, fin))
            for nd, (dx, dy) in enumerate(DIRS):
                if nd == (d + 2) % 4:
                    continue
                nx, ny = x + dx, y + dy
                if not self.free(nx, ny):
                    continue
                c = g + STEP_COST + (BEND if nd != d else 0)
                u = self.used.get((nx, ny))
                if u:
                    c += PARALLEL if (nd % 2) in u else CROSS
                t = (nx, ny, nd)
                if c < best.get(t, 1e9):
                    best[t], par[t] = c, (s, None)
                    n += 1
                    heapq.heappush(heap, (c + h(nx, ny), n, c, t))
        if done is None:
            return None
        cells, cur = [], par[done][0]
        dport, sport = par[done][1], None
        while cur is not None:
            cells.append((cur[0], cur[1]))
            prev, p = par[cur]
            if p is not None:
                sport = p
            cur = prev
        cells.reverse()
        for i, c in enumerate(cells):
            ori = self.used.setdefault(c, set())
            if i + 1 < len(cells):
                ori.add(0 if cells[i + 1][1] == c[1] else 1)
            if i:
                ori.add(0 if cells[i - 1][1] == c[1] else 1)
        self.ports_used.add(sport[:3])
        self.ports_used.add(dport[:3])
        pts = [sport[5]] + [(x * G, y * G) for x, y in cells] + [dport[5]]
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            a1, b1, c1 = out[-1], pts[i], pts[i + 1]
            if (a1[0] == b1[0] == c1[0]) or (a1[1] == b1[1] == c1[1]):
                continue
            out.append(b1)
        out.append(pts[-1])
        return out


def _foreign_hit(edges, ei, si, r):
    """Does label rectangle r touch any line segment other than segment si of edge ei (its own)?"""
    for oj, o in enumerate(edges):
        for sj in range(len(o["pts"]) - 1):
            if (oj != ei or sj != si) and _seg_hits(o["pts"][sj], o["pts"][sj + 1], r):
                return True
    return False


def place_labels(edges, boxes):
    """Put each edge label on a stretch of its own line that no other line and no box touches. Returns problems."""
    errs, placed = [], []
    boxr = [(b["x"] - 2, b["y"] - 2, b["w"] + 4, b["h"] + 4) for b in boxes.values()]
    ts = (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.15, 0.85, 0.1, 0.9)
    for ei, e in enumerate(edges):
        e["lab"], e["lab_seg"] = None, -1
        if not e["label"]:
            continue
        w, h = int(len(e["label"]) * 6.2) + 12, 18
        best = None
        for si in range(len(e["pts"]) - 1):
            p, q = e["pts"][si], e["pts"][si + 1]
            length = abs(p[0] - q[0]) + abs(p[1] - q[1])
            if length < 20:
                continue
            horiz = p[1] == q[1]
            for k, (t, mode) in enumerate((t, m) for t in ts for m in (0, 1, 2)):
                cx, cy = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                if mode == 0:
                    r = (int(cx - w / 2), int(cy - h / 2), w, h)
                elif horiz:
                    r = (int(cx - w / 2), int(cy - h - 3 if mode == 1 else cy + 3), w, h)
                else:
                    r = (int(cx + 4 if mode == 1 else cx - w - 4), int(cy - h / 2), w, h)
                if (r[0] < 0 or r[1] < 0 or any(_overlap(r, b) for b in boxr) or any(_overlap(r, o) for o in placed)
                        or _foreign_hit(edges, ei, si, r)):
                    continue
                pen = si * 6 + k * 4
                if best is None or pen < best[0]:
                    best = (pen, r, si)
        if best is None:
            errs.append(f"layout: no free place for the label '{e['label']}' on {e['from']} -> {e['to']}")
        else:
            e["lab"], e["lab_seg"] = best[1], best[2]
            placed.append(best[1])
    return errs


def verify(lay):
    """Independent self-check of a layout: boxes vs boxes, labels vs boxes, labels vs labels, labels vs lines,
    lines vs boxes. Returns problems."""
    errs, boxes = [], list(lay["boxes"].items())
    rects = {i: (b["x"], b["y"], b["w"], b["h"]) for i, b in boxes}
    for n, (i, a) in enumerate(rects.items()):
        if a[0] < 0 or a[1] < 0 or a[0] + a[2] > lay["w"] or a[1] + a[3] > lay["h"]:
            errs.append(f"layout: box '{i}' is outside the drawing")
        for j, b in list(rects.items())[n + 1:]:
            if _overlap(a, b):
                errs.append(f"layout: boxes '{i}' and '{j}' overlap")
    edges = lay["edges"]
    labs = [(ei, e, e["lab"]) for ei, e in enumerate(edges) if e.get("lab")]
    for n, (ei, e, r) in enumerate(labs):
        for i, a in rects.items():
            if _overlap(r, a):
                errs.append(f"layout: label '{e['label']}' crosses box '{i}'")
        for _, e2, r2 in labs[n + 1:]:
            if _overlap(r, r2):
                errs.append(f"layout: labels '{e['label']}' and '{e2['label']}' overlap")
        if _foreign_hit(edges, ei, e.get("lab_seg", -1), r):
            errs.append(f"layout: label '{e['label']}' is crossed by another line")
    for e in edges:
        for p, q in zip(e["pts"], e["pts"][1:]):
            for i, a in rects.items():
                if _seg_hits(p, q, a):
                    errs.append(f"layout: line {e['from']} -> {e['to']} passes through box '{i}'")
    return errs


def build_layout(nodes, edges, lanes, left):
    """nodes: id, kind, w, h, lane, lines, root; edges: from, to, label; lanes: id, name, sub."""
    lane_ix = {ln["id"]: i for i, ln in enumerate(lanes)}
    rank = ranks([n["id"] for n in nodes], [(e["from"], e["to"]) for e in edges],
                 [n["id"] for n in nodes if n["root"]])
    slots, cell = {}, {}
    for n in nodes:
        key = (lane_ix[n["lane"]], rank[n["id"]])
        cell[n["id"]] = (key[1], slots.get(key, 0))
        slots[key] = slots.get(key, 0) + 1
    most = {}
    for (li, _col), v in slots.items():
        most[li] = max(most.get(li, 1), v)
    heights = [most.get(i, 1) * SLOT + 20 for i in range(len(lanes))]
    tops = [sum(heights[:i]) for i in range(len(lanes))]
    ncols = max(rank.values()) + 1
    width, height = left + ncols * COLW + 40, sum(heights) + 20
    boxes = {}
    for n in nodes:
        col, slot = cell[n["id"]]
        cx, cy = left + col * COLW + COLW // 2, tops[lane_ix[n["lane"]]] + 10 + slot * SLOT + SLOT // 2
        boxes[n["id"]] = {"x": cx - n["w"] // 2, "y": cy - n["h"] // 2, "w": n["w"], "h": n["h"],
                          "kind": n["kind"], "lines": n["lines"]}
    router, out, errs = Router(boxes, width, height, left), [], []
    order = sorted(range(len(edges)), key=lambda i: (
        abs(boxes[edges[i]["from"]]["x"] - boxes[edges[i]["to"]]["x"])
        + abs(boxes[edges[i]["from"]]["y"] - boxes[edges[i]["to"]]["y"]), i))
    routed = {}
    for i in order:
        e = edges[i]
        pts = router.route(e["from"], e["to"])
        if pts is None:
            errs.append(f"layout: no route for the line {e['from']} -> {e['to']}")
            pts = [(0, 0), (0, 0)]
        routed[i] = {"from": e["from"], "to": e["to"], "label": e["label"], "pts": pts}
    out = [routed[i] for i in range(len(edges))]
    errs += place_labels(out, boxes)
    lay = {"w": width, "h": height, "boxes": boxes, "edges": out, "left": left,
           "lanes": [{"id": ln["id"], "name": ln["name"], "sub": ln.get("sub", ""), "top": tops[i],
                      "h": heights[i]} for i, ln in enumerate(lanes)]}
    lay["problems"] = errs + verify(lay)
    return lay


def process_layout(m):
    actor = {a["id"]: a for a in m["actors"]}
    lanes = [{"id": ln["id"], "name": ln["name"], "sub": actor[ln["actor"]]["kind"]} for ln in m["lanes"]]
    size = {"step": (160, 60), "decision": (180, 80), "start": (140, 60), "end": (140, 60)}
    nodes = []
    for s in m["steps"]:
        w, h = size[s["kind"]]
        nodes.append({"id": s["id"], "kind": s["kind"] if s["kind"] != "step" else "step", "w": w, "h": h,
                      "lane": s["lane"], "lines": wrap(s["label"], 15 if s["kind"] == "decision" else 19),
                      "root": s["kind"] == "start"})
    edges = [{"from": s["id"], "to": b["to"], "label": b.get("label", "")} for s in m["steps"]
             for b in s.get("next", [])]
    return build_layout(nodes, edges, lanes, LABEL_W)


def state_layout(m):
    st = m["states"]
    nodes = [{"id": s["id"], "kind": "state", "w": 160, "h": 60, "lane": "all", "lines": wrap(s["name"], 19),
              "root": bool(s.get("initial"))} for s in st["statuses"]]
    edges = [{"from": mv["from"], "to": mv["to"], "label": mv["label"]} for mv in st["moves"]]
    return build_layout(nodes, edges, [{"id": "all", "name": "", "sub": ""}], 0)


def all_problems(m):
    """Model problems, or (when sound) layout problems."""
    errs = validate(m)
    if errs:
        return errs, None, None
    pl, sl = process_layout(m), state_layout(m)
    return pl["problems"] + sl["problems"], pl, sl


# ---------------------------------------------------------------- html

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#e4e4e4;color:#262626;font:15px/1.45 "Segoe UI",Helvetica,Arial,sans-serif}
header{background:#d2d2d2;border-bottom:3px dashed #777;padding:10px 14px}
header h1{margin:0;font-size:1.25rem;overflow-wrap:anywhere}
header p{margin:4px 0 0;color:#444}
.stamp{display:inline-block;border:2px solid #555;padding:0 8px;margin-right:8px;font-weight:700;letter-spacing:2px;color:#555;transform:rotate(-3deg)}
nav{display:flex;flex-wrap:wrap;gap:6px;padding:10px 14px 0}
nav button{font:inherit;padding:6px 14px;border:2px dashed #777;border-bottom:0;background:#cfcfcf;color:#333;cursor:pointer}
nav button[aria-selected=true]{background:#f6f6f6;font-weight:700}
.layout{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;padding:0 14px 14px}
@media(min-width:900px){.layout{grid-template-columns:minmax(0,1fr) 320px}}
.views{min-width:0;background:#f6f6f6;border:2px dashed #777;padding:10px}
.views h2{margin:0 0 6px;font-size:1.05rem}
.views p.hint{margin:0 0 8px;color:#555}
.scroll{max-width:100%;overflow:auto;border:1px solid #bbb;background:#fff}
aside{min-width:0;background:#f6f6f6;border:2px dashed #777;padding:10px;overflow-wrap:anywhere}
@media(min-width:900px){aside{position:sticky;top:8px;align-self:start;max-height:calc(100vh - 16px);overflow:auto}}
aside h2{margin:0 0 6px;font-size:1.05rem}
.kv{margin:4px 0}
.tools{margin:0 0 6px}
.tools button{font:inherit;padding:3px 12px;margin-right:6px;border:2px dashed #777;background:#d6d6d6;color:#333;cursor:pointer}
.tools button[aria-pressed=true]{background:#f6f6f6;font-weight:700;border-style:solid}
.fit svg.dg{width:100%;height:auto;min-width:calc(var(--w)*0.82px)}
button.link{font:inherit;color:#222;background:#eee;border:1px dashed #666;padding:2px 8px;margin:2px 4px 2px 0;cursor:pointer;text-align:left;overflow-wrap:anywhere;max-width:100%}
button.link:hover{background:#ddd}
.warn{border-left:4px solid #555;background:#e8e8e8;padding:4px 8px;margin:6px 0}
svg text{font:12px Helvetica,Arial,sans-serif;fill:#222}
svg .lane{fill:#f7f7f7;stroke:#aaa;stroke-dasharray:6 4}
svg .lane.alt{fill:#eeeeee}
svg .lname{font-weight:700}
svg .lsub{fill:#666;font-size:11px}
svg .node{cursor:pointer;outline:none}
svg .node rect,svg .node polygon{fill:#fff;stroke:#555;stroke-width:1.5;stroke-dasharray:6 3}
svg .node.k-start rect,svg .node.k-end rect{fill:#d6d6d6;stroke-dasharray:none;stroke-width:2.5}
svg .node.k-state rect{fill:#f2f2f2}
svg .node:hover rect,svg .node:hover polygon,svg .node:focus rect,svg .node:focus polygon,svg .node.sel rect,svg .node.sel polygon{fill:#dcdcdc;stroke:#000;stroke-width:3;stroke-dasharray:none}
svg .edge{fill:none;stroke:#555;stroke-width:1.5}
svg .elab{fill:#fff;stroke:#999}
svg .etxt{font-size:11px;font-style:italic}
table.j{border-collapse:collapse;min-width:100%}
table.j th,table.j td{border:1px dashed #888;padding:6px;vertical-align:top;word-break:normal;overflow-wrap:normal;font-weight:400;text-align:left}
table.j th.rh{min-width:100px;background:#e6e6e6;font-weight:700}
table.j th.st{background:#d2d2d2;text-align:center;font-weight:700}
table.j td{min-width:160px;width:170px;background:#fafafa}
table.j .cardbtn,table.j button.link{word-break:normal;overflow-wrap:normal}
table.j .sel{background:#d8d8d8;outline:3px solid #000}
.cardbtn{display:block;width:100%;font:inherit;text-align:left;background:#fff;border:1px dashed #555;padding:6px;cursor:pointer;overflow-wrap:anywhere}
.cardbtn:hover{background:#e0e0e0}
.mini{display:block;height:34px;border:1px solid #666;margin-bottom:4px;background:repeating-linear-gradient(#fff 0 6px,#ccc 6px 9px);background-size:100% 100%}
.track{position:relative;height:42px;border-left:2px solid #999;margin-left:6px}
.dot{position:absolute;left:-7px;width:12px;height:12px;border-radius:50%;background:#444}
.dot.good{top:0}.dot.okay{top:15px}.dot.bad{top:30px}
.tl{margin-left:16px;font-size:.9rem}
.wf{border:2px solid #555;border-radius:6px;background:#fff;padding:8px;margin:8px 0;max-width:100%}
.wb{margin:6px 0;padding:6px 8px;border:1px dashed #888;background:#f2f2f2;overflow-wrap:anywhere}
.wb-heading{font-weight:700;font-size:1.05rem;border:0;border-bottom:2px solid #555;background:none}
.wb-text{border:0;background:repeating-linear-gradient(transparent 0 10px,#ddd 10px 12px)}
.wb-input{background:#fff;border:1px solid #666}
.wb-button{background:#999;color:#fff;text-align:center;border:1px solid #555}
.wb-list{border-left:4px solid #888}
.wb-image{min-height:60px;background:linear-gradient(to top right,transparent 48%,#aaa 49% 51%,transparent 52%),linear-gradient(to bottom right,transparent 48%,#aaa 49% 51%,transparent 52%)}
.wb-link{text-decoration:underline;border:0;background:none}
table.m{border-collapse:collapse;width:100%;margin-top:10px}
table.m th,table.m td{border:1px dashed #888;padding:4px 8px;text-align:left;overflow-wrap:anywhere}
"""

JS = r"""
(function(){
var D=JSON.parse(document.getElementById("flowdata").textContent),V=["p","j","s"],B=document.getElementById("pbody");
function $(s){return document.querySelector(s);}
function mk(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!==undefined)e.textContent=x;return e;}
function view(v){V.forEach(function(x){var on=x===v;$("#view-"+x).hidden=!on;$("#tab-"+x).setAttribute("aria-selected",on?"true":"false");});}
function kv(k,v){if(!v)return;var p=mk("p","kv");p.appendChild(mk("b",null,k+": "));p.appendChild(document.createTextNode(v));B.appendChild(p);}
function link(ref,t){var b=mk("button","link",t);b.type="button";b.setAttribute("data-go",ref);B.appendChild(b);}
function list(k,a,ref){if(!a.length)return;var p=mk("p","kv");p.appendChild(mk("b",null,k+":"));B.appendChild(p);a.forEach(function(x){link(ref(x),x.text);});}
function wire(bl){var w=mk("div","wf");bl.forEach(function(b){w.appendChild(mk("div","wb wb-"+b.type,b.label));});return w;}
function open(ref,jump){
  var k=ref.charAt(0),id=ref.slice(2),d=D[k][id];if(!d)return;
  B.textContent="";B.appendChild(mk("h2",null,d.title));
  if(k==="p"){kv("Kind",d.kind);kv("Lane",d.lane);kv("Data in",d.data_in);kv("Data out",d.data_out);
    list("Leads to",d.next,function(x){return "p:"+x.to;});list("Comes from",d.prev,function(x){return "p:"+x.to;});
    list("Journey steps that trigger it",d.journey,function(x){return "j:"+x.to;});
    if(d.unknown)B.appendChild(mk("p","warn","Open question: "+d.unknown));}
  if(k==="j"){kv("Stage",d.stage);kv("Goal",d.goal);kv("Pain point",d.pain);kv("Feeling",d.feeling);
    list("Triggers process step",d.triggers,function(x){return "p:"+x.to;});
    link("w:"+id,"Open the screen: "+d.touchpoint);
    if(d.unknown)B.appendChild(mk("p","warn","Open question: "+d.unknown));}
  if(k==="w"){kv("Step",d.step);B.appendChild(wire(d.blocks));B.appendChild(mk("p","kv","Draft wireframe: boxes and labels only, not a design."));link("j:"+id,"Back to the journey step");}
  if(k==="s"){kv("Start status",d.initial?"yes":"");kv("End status",d.final?"yes":"");
    list("Moves in",d.in,function(x){return "s:"+x.to;});list("Moves out",d.out,function(x){return "s:"+x.to;});
    if(d.unknown)B.appendChild(mk("p","warn","Open question: "+d.unknown));}
  document.querySelectorAll(".sel").forEach(function(e){e.classList.remove("sel");});
  var t=document.querySelectorAll('[data-ref="'+ref+'"]');
  for(var i=0;i<t.length;i++)t[i].classList.add("sel");
  if(jump){view(k==="p"?"p":k==="s"?"s":"j");if(t[0])t[0].scrollIntoView({block:"nearest",inline:"nearest"});}
  if(window.matchMedia("(max-width:899px)").matches){
    var bk=mk("button","link","Back to the diagram");bk.type="button";bk.setAttribute("data-back","1");B.appendChild(bk);
    document.querySelector("aside").scrollIntoView({block:"start"});}
}
document.addEventListener("click",function(e){
  if(e.target.closest("[data-back]")){var s=document.querySelector(".sel");if(s)s.scrollIntoView({block:"center"});else window.scrollTo(0,0);return;}
  var g=e.target.closest("[data-go]");if(g){open(g.getAttribute("data-go"),true);return;}
  var r=e.target.closest("[data-ref]");if(r)open(r.getAttribute("data-ref"),false);
  var t=e.target.closest("[data-tab]");if(t)view(t.getAttribute("data-tab"));
});
document.addEventListener("keydown",function(e){
  if(e.key!=="Enter"&&e.key!==" ")return;var r=e.target.closest&&e.target.closest("g[data-ref]");
  if(r){e.preventDefault();open(r.getAttribute("data-ref"),false);}
});
function fit(on){document.querySelectorAll(".fitbox").forEach(function(b){b.classList.toggle("fit",on);});
  document.querySelectorAll("[data-fit]").forEach(function(b){b.setAttribute("aria-pressed",(b.getAttribute("data-fit")==="1")===on?"true":"false");});}
document.addEventListener("click",function(e){var f=e.target.closest("[data-fit]");if(f)fit(f.getAttribute("data-fit")==="1");});
fit(window.matchMedia("(min-width:900px)").matches);
view("p");
})();
"""


def fit_tools():
    return ('<p class="tools" role="group" aria-label="Diagram size">'
            '<button type="button" data-fit="1" aria-pressed="false">Fit to width</button>'
            '<button type="button" data-fit="0" aria-pressed="true">Actual size</button></p>')


def esc(s):
    return html.escape(str(s), quote=True)


def svg_of(lay, prefix, title):
    w, h = lay["w"], lay["h"]
    o = [f'<svg class="dg" style="--w:{w}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
         f'role="group" aria-label="{esc(title)}">',
         '<defs><marker id="ar-%s" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
         'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#555"/></marker></defs>' % prefix]
    for i, ln in enumerate(lay["lanes"]):
        if lay["left"]:
            o.append(f'<rect class="lane{" alt" if i % 2 else ""}" x="0.5" y="{ln["top"]}" width="{w - 1}" '
                     f'height="{ln["h"]}"/>')
            nm = wrap(ln["name"], 14)
            y0 = ln["top"] + ln["h"] // 2 - (len(nm) * 14 + 16) // 2 + 11
            o.append('<text class="lname" x="8">' + "".join(
                f'<tspan x="8" y="{y0 + i * 14}">{esc(t)}</tspan>' for i, t in enumerate(nm)) + '</text>')
            o.append(f'<text class="lsub" x="8" y="{y0 + len(nm) * 14 + 2}">{esc(ln["sub"])}</text>')
    for e in lay["edges"]:
        pts = " ".join(f"{x},{y}" for x, y in e["pts"])
        o.append(f'<polyline class="edge" points="{pts}" marker-end="url(#ar-{prefix})"/>')
    for e in lay["edges"]:
        if e.get("lab"):
            x, y, lw, lh = e["lab"]
            o.append(f'<rect class="elab" x="{x}" y="{y}" width="{lw}" height="{lh}" rx="3"/>'
                     f'<text class="etxt" x="{x + lw // 2}" y="{y + 13}" text-anchor="middle">{esc(e["label"])}</text>')
    for bid, b in lay["boxes"].items():
        x, y, bw, bh, k = b["x"], b["y"], b["w"], b["h"], b["kind"]
        o.append(f'<g class="node k-{k}" tabindex="0" role="button" data-ref="{prefix}:{esc(bid)}" '
                 f'aria-label="{esc(" ".join(b["lines"]))}">')
        if k == "decision":
            o.append(f'<polygon points="{x + bw // 2},{y} {x + bw},{y + bh // 2} {x + bw // 2},{y + bh} '
                     f'{x},{y + bh // 2}"/>')
        else:
            rx = {"start": 30, "end": 30, "state": 14}.get(k, 4)
            o.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="{rx}"/>')
            if k == "end":
                o.append(f'<rect x="{x + 5}" y="{y + 5}" width="{bw - 10}" height="{bh - 10}" rx="25" '
                         f'style="stroke-width:1;fill:none"/>')
        n = len(b["lines"])
        for i, t in enumerate(b["lines"]):
            o.append(f'<text x="{x + bw // 2}" y="{y + bh // 2 - (n - 1) * 7 + i * 14 + 4}" '
                     f'text-anchor="middle">{esc(t)}</text>')
        o.append("</g>")
    o.append("</svg>")
    return "".join(o)


def details(m):
    steps = {s["id"]: s for s in m["steps"]}
    lane = {ln["id"]: ln["name"] for ln in m["lanes"]}
    jl = [s for st in m["journey"]["stages"] for s in st["steps"]]
    d = {"p": {}, "j": {}, "w": {}, "s": {}}
    prev = {i: [] for i in steps}
    for s in m["steps"]:
        for b in s.get("next", []):
            prev[b["to"]].append({"to": s["id"], "text": steps[s["id"]]["label"] + (f" ({b['label']})" if b.get("label") else "")})
    for s in m["steps"]:
        d["p"][s["id"]] = {
            "title": s["label"], "kind": s["kind"], "lane": lane[s["lane"]], "data_in": s.get("data_in", ""),
            "data_out": s.get("data_out", ""), "unknown": s.get("unknown", ""), "prev": prev[s["id"]],
            "next": [{"to": b["to"], "text": (f"{b['label']}: " if b.get("label") else "") + steps[b["to"]]["label"]}
                     for b in s.get("next", [])],
            "journey": [{"to": j["id"], "text": j["label"]} for j in jl if s["id"] in j.get("triggers", [])]}
    for st in m["journey"]["stages"]:
        for j in st["steps"]:
            d["j"][j["id"]] = {
                "title": j["label"], "stage": st["name"], "goal": j["goal"], "pain": j["pain"],
                "feeling": j.get("feeling", ""), "touchpoint": j["touchpoint"], "unknown": j.get("unknown", ""),
                "triggers": [{"to": t, "text": steps[t]["label"]} for t in j.get("triggers", [])]}
            d["w"][j["id"]] = {"title": j["touchpoint"], "step": j["label"], "blocks": j["wireframe"]}
    sts = {s["id"]: s for s in m["states"]["statuses"]}
    for s in m["states"]["statuses"]:
        mv = m["states"]["moves"]
        d["s"][s["id"]] = {
            "title": s["name"], "initial": bool(s.get("initial")), "final": bool(s.get("final")),
            "unknown": s.get("unknown", ""),
            "in": [{"to": x["from"], "text": f"{sts[x['from']]['name']}: {x['label']} (by {x['by']})"} for x in mv if x["to"] == s["id"]],
            "out": [{"to": x["to"], "text": f"{x['label']} (by {x['by']}) to {sts[x['to']]['name']}"} for x in mv if x["from"] == s["id"]]}
    return d


def journey_table(m):
    stages = m["journey"]["stages"]
    jl = [s for st in stages for s in st["steps"]]
    has_feel = any("feeling" in j for j in jl)
    steps = {s["id"]: s["label"] for s in m["steps"]}
    o = ['<table class="j"><tr><th class="rh">Stage</th>']
    for st in stages:
        o.append(f'<th class="st" colspan="{len(st["steps"])}">{esc(st["name"])}</th>')
    o.append('</tr><tr><th class="rh" scope="row">Step</th>')
    for j in jl:
        o.append(f'<td><button class="cardbtn" type="button" data-ref="j:{esc(j["id"])}">{esc(j["label"])}</button></td>')
    o.append('</tr><tr><th class="rh" scope="row">Screen or touchpoint</th>')
    for j in jl:
        o.append(f'<td><button class="cardbtn" type="button" data-ref="w:{esc(j["id"])}"><span class="mini"></span>'
                 f'{esc(j["touchpoint"])}</button></td>')
    for key, name in (("goal", "Goal"), ("pain", "Pain point")):
        o.append(f'</tr><tr><th class="rh" scope="row">{name}</th>')
        o += [f'<td>{esc(j[key])}</td>' for j in jl]
    if has_feel:
        o.append('</tr><tr><th class="rh" scope="row">Feeling</th>')
        for j in jl:
            f = j.get("feeling")
            mark = f'<div class="track"><span class="dot {f}"></span></div>' if f else ""
            o.append(f"<td>{mark}{esc(f) if f else 'not set'}</td>")
    o.append('</tr><tr><th class="rh" scope="row">Triggers (process)</th>')
    for j in jl:
        links = "".join(f'<button class="link" type="button" data-go="p:{esc(t)}">{esc(steps[t])}</button>'
                        for t in j.get("triggers", []))
        o.append(f"<td>{links or 'nothing'}</td>")
    o.append("</tr></table>")
    return "".join(o)


def render_html(m, pl, sl):
    moves = "".join(f"<tr><td>{esc(a['name'])}</td><td>{esc(mv['label'])}</td><td>{esc(b['name'])}</td>"
                    f"<td>{esc(mv['by'])}</td></tr>"
                    for mv in m["states"]["moves"]
                    for a in m["states"]["statuses"] if a["id"] == mv["from"]
                    for b in m["states"]["statuses"] if b["id"] == mv["to"])
    data = json.dumps(details(m), ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    proj = esc(m["project"])
    tabs = "".join(f'<button type="button" role="tab" id="tab-{k}" data-tab="{k}" aria-controls="view-{k}" '
                   f'aria-selected="{"true" if k == "p" else "false"}">{t}</button>'
                   for k, t in (("p", "Business process"), ("j", "User journey"), ("s", "States")))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{proj}: process, journey and states (draft)</title>
<style>{CSS}</style></head><body>
<header><h1><span class="stamp">DRAFT</span>{proj}</h1>
<p>First-draft diagrams. Nothing is built from them until the owner agrees. Click any box to see its details.</p></header>
<nav role="tablist" aria-label="Views">{tabs}</nav>
<main class="layout"><div class="views">
<section id="view-p" role="tabpanel" aria-labelledby="tab-p"><h2>Business process</h2>
<p class="hint">One lane per actor. Lines show hand-offs; every branch of a decision is labelled. Fit to width shrinks it a little; text never goes below about 9px, so a wide flow still scrolls inside its frame.</p>
{fit_tools()}<div class="scroll fitbox">{svg_of(pl, "p", "Business process")}</div></section>
<section id="view-j" role="tabpanel" aria-labelledby="tab-j"><h2>User journey</h2>
<p class="hint">Click a step for its details, or a screen to see its wireframe.</p>
<div class="scroll">{journey_table(m)}</div></section>
<section id="view-s" role="tabpanel" aria-labelledby="tab-s"><h2>States of one {esc(m["states"]["record"])}</h2>
<p class="hint">Each box is a status. Each line is a move; the table lists who or what makes it.</p>
{fit_tools()}<div class="scroll fitbox">{svg_of(sl, "s", "States")}</div>
<div class="scroll"><table class="m"><tr><th>From</th><th>Move</th><th>To</th><th>Who or what moves it</th></tr>{moves}</table></div></section>
</div>
<aside aria-live="polite"><div id="pbody"><h2>Details</h2><p>Click a step, a screen or a status. Links in this box jump between the views.</p></div></aside></main>
<noscript><p style="padding:0 14px">This page needs scripts on to switch views and open details.</p></noscript>
<script type="application/json" id="flowdata">{data}</script>
<script>{JS}</script></body></html>
"""


# ---------------------------------------------------------------- spec

def q(s):
    return f'"{s}"'


def end(s):
    s = s.rstrip()
    return s if s[-1:] in ".?!" else s + "."


def cell(s):
    """Text for a markdown table cell: the pipe is escaped so it cannot split the cell."""
    return str(s).replace("|", "\\|")


def render_spec(m):
    steps = {s["id"]: s for s in m["steps"]}
    lane = {ln["id"]: ln for ln in m["lanes"]}
    actor = {a["id"]: a["name"] for a in m["actors"]}
    sts = {s["id"]: s for s in m["states"]["statuses"]}
    inc = {i: [] for i in steps}
    for s in m["steps"]:
        for b in s.get("next", []):
            inc[b["to"]].append((s, b.get("label", "")))
    unknowns = []
    o = [f"# {m['project']}: spec", "",
         "Status: draft, made from the approved diagrams (flow.json). Author: the owner. "
         "Touches: the process, the journey screens and the record's statuses described below.", "",
         "## Brief", "",
         m.get("summary") or f"A process with {len(steps)} steps for {len(m['actors'])} actors, "
                              f"with a journey of {sum(len(s['steps']) for s in m['journey']['stages'])} steps.",
         "", "Actors: " + "; ".join(f"{a['name']} ({a['kind']})" for a in m["actors"]) + ".", "",
         "## Boundaries", "",
         "Always: follow the steps and branches below in order.",
         "Ask first: any change to a step, a branch or a status.",
         "Never: " + ("; ".join(m["never"]) if m.get("never") else "[NEEDS ANSWER: what must never happen? nothing was listed]"), "",
         "## Requirements", ""]
    for n, s in enumerate(m["steps"], 1):
        ln = lane[s["lane"]]
        who = ln["name"] if ln["name"] == actor[ln["actor"]] else f"{ln['name']} ({actor[ln['actor']]})"
        if s["kind"] == "start":
            given = "the process has not begun"
        else:
            parts = [f"{q(p['label'])} is done" if not lab else f"{q(p['label'])} was answered {q(lab)}"
                     for p, lab in inc[s["id"]]]
            given = " or ".join(parts)
        if s["kind"] == "decision":
            when = f"{who} decides: {s['label']}"
            then = "exactly one branch is taken: " + "; ".join(
                f"{q(b['label'])} leads to {q(steps[b['to']]['label'])}" for b in s["next"])
        elif s["kind"] == "end":
            when = f"the last step is done ({who})"
            then = f"the process ends: {s['label']}"
        else:
            when = f"{who} does this: {s['label']}"
            then = f"{q(steps[s['next'][0]['to']]['label'])} comes next"
        o += [f"### R{n}: {s['label']}", f"- Given: {end(given)}", f"- When: {end(when)}", f"- Then: {end(then)}"]
        if s.get("data_in"):
            o.append(f"- Needs: {end(s['data_in'])}")
        if s.get("data_out"):
            o.append(f"- Produces: {end(s['data_out'])}")
        o.append("")
        if s.get("unknown"):
            unknowns.append(f"R{n} {q(s['label'])}: {s['unknown']}")
    o += ["## Tests, one per decision branch", ""]
    t = 0
    for s in m["steps"]:
        if s["kind"] != "decision":
            continue
        for b in s["next"]:
            t += 1
            o += [f"### T{t}: {s['label']} -> {b['label']}",
                  f"- Given: the case has reached {q(s['label'])}.",
                  f"- When: the answer is {q(b['label'])}.",
                  f"- Then: the next step is {q(steps[b['to']]['label'])} ({lane[steps[b['to']]['lane']]['name']}) "
                  "and no other branch is taken.", ""]
    st = m["states"]
    o += [f"## Statuses of one {st['record']}", "", "| Status | Start or end | Moves in | Moves out |", "|---|---|---|---|"]
    for s in st["statuses"]:
        ins = "; ".join(f"{sts[x['from']]['name']} ({x['label']}, by {x['by']})" for x in st["moves"] if x["to"] == s["id"])
        outs = "; ".join(f"{sts[x['to']]['name']} ({x['label']}, by {x['by']})" for x in st["moves"] if x["from"] == s["id"])
        role = ", ".join(r for r, f in (("start", s.get("initial")), ("end", s.get("final"))) if f)
        o.append(f"| {cell(s['name'])} | {role or '-'} | {cell(ins) or '-'} | {cell(outs) or '-'} |")
        if s.get("unknown"):
            unknowns.append(f"Status {q(s['name'])}: {s['unknown']}")
    o += ["", "| From | To | What happens | Who or what moves it |", "|---|---|---|---|"]
    for x in st["moves"]:
        o.append(f"| {cell(sts[x['from']]['name'])} | {cell(sts[x['to']]['name'])} | {cell(x['label'])} | {cell(x['by'])} |")
        if x.get("unknown"):
            unknowns.append(f"Move {q(x['label'])}: {x['unknown']}")
    o += ["", "## Journey", ""]
    for g in m["journey"]["stages"]:
        o.append(f"### {g['name']}")
        for j in g["steps"]:
            trig = ", ".join(q(steps[x]["label"]) for x in j.get("triggers", [])) or "nothing"
            o.append(f"- {j['label']} (screen: {j['touchpoint']}). Goal: {end(j['goal'])} Pain: {end(j['pain'])} Triggers: {trig}.")
            if j.get("unknown"):
                unknowns.append(f"Journey step {q(j['label'])}: {j['unknown']}")
        o.append("")
    o += ["## Open questions", ""]
    o += [f"- [NEEDS ANSWER: {u}]" for u in unknowns] or ["- None marked in the model."]
    o += ["", "## Sign-off", "", "Approved by: ... on: ...", ""]
    return "\n".join(o)


# ---------------------------------------------------------------- main

def _fail(msgs):
    print(f"gen_flow: {len(msgs)} problem(s), nothing written", file=sys.stderr)
    for x in msgs:
        print(f"- {x}", file=sys.stderr)
    return 1


def _write(path, text):
    if path.is_symlink():
        raise OSError(f"{path} is a symbolic link; refusing to write through it")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(argv):
    if len(argv) != 2 or argv[0] not in ("generate", "check", "spec"):
        print("usage: python3 gen_flow.py generate|check|spec <folder>", file=sys.stderr)
        return 2
    cmd, folder = argv[0], Path(argv[1])
    src = folder / "flow.json"
    if not folder.is_dir():
        return _fail([f"no such folder: {folder}"])
    if not src.is_file():
        return _fail([f"no flow.json in {folder}; write the model first"])
    try:
        m = json.loads(src.read_text(encoding="utf-8"))
    except (ValueError, OSError, RecursionError) as e:
        return _fail([f"{src} is not valid JSON: {str(e)[:120]}"])
    if cmd == "spec":
        errs = validate(m)
        if errs:
            return _fail(errs)
        _write(folder / "spec.md", render_spec(m))
        print(f"gen_flow: wrote {folder / 'spec.md'}")
        return 0
    errs, pl, sl = all_problems(m)
    if errs:
        return _fail(errs)
    counts = (f"{len(m['steps'])} steps, {len(m['lanes'])} lanes, "
              f"{sum(len(s['steps']) for s in m['journey']['stages'])} journey steps, "
              f"{len(m['states']['statuses'])} statuses; no overlaps")
    if cmd == "check":
        print(f"gen_flow: model and layout are sound: {counts}")
        return 0
    _write(folder / "index.html", render_html(m, pl, sl))
    print(f"gen_flow: {counts}; wrote {folder / 'index.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
