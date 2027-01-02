"""Database schema drill-down (standard library only, no network).

A data store node may name a schema file that tbls wrote (`tbls out -t json`). From it, this adds the store's
level 3 view (one box per table group) and a level 4 view per group (one box and one column list per table), so
that nobody types the tables by hand and the page cannot drift from the file.
"""
import json
import re

MAX_BYTES = 5 * 1024 * 1024
MAX_GROUP, MAX_GROUPS = 12, 12
CONTROL = re.compile(r"[\x00-\x1f\x7f]+")


def _clean(value, limit):
    text = CONTROL.sub(" ", str(value or "")).strip()
    return text if len(text) <= limit else text[:limit - 1] + "\u2026"


def _short(name):
    """`public.orders` is `orders`; other database schemas keep their prefix."""
    name = str(name)
    return name[7:] if name.startswith("public.") else name


def _slug(name, taken):
    base = re.sub(r"[^A-Za-z0-9_-]", "-", name)[:36].lstrip("-_") or "t"
    out, i = base, 2
    while out in taken:
        out, i = f"{base}-{i}", i + 1
    taken.add(out)
    return out


def read_schema(path):
    """The tables of a tbls JSON file, by short name. Only structure is kept: no defaults, no trigger bodies."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        tables = {}
        for t in raw["tables"]:
            name = _short(t["name"])
            cons = t.get("constraints") or []
            keys = {kind: [c.get("columns") or [] for c in cons if str(c.get("type", "")).upper() == kind]
                    for kind in ("PRIMARY KEY", "UNIQUE")}
            tables[name] = {
                "name": name, "view": "VIEW" in str(t.get("type", "")).upper(), "comment": _clean(t.get("comment"), 300),
                "cols": [{"name": str(c["name"]), "type": _clean(c.get("type"), 60), "null": bool(c.get("nullable")),
                          "note": _clean(c.get("comment"), 200),
                          "pk": any(str(c["name"]) in k for k in keys["PRIMARY KEY"]),
                          "uq": any([str(c["name"])] == k for k in keys["UNIQUE"])} for c in t.get("columns") or []],
                "checks": [_clean(c.get("def"), 240) for c in cons if str(c.get("type", "")).upper() == "CHECK"],
                "triggers": [_clean(x.get("name"), 80) for x in t.get("triggers") or []],
                "indexes": [_clean(f'{x.get("name")} ({", ".join(x.get("columns") or [])})', 160)
                            for x in t.get("indexes") or []],
                "refs": []}
        for r in raw.get("relations") or []:
            child, parent = _short(r["table"]), _short(r["parent_table"])
            if child in tables and parent in tables:
                tables[child]["refs"].append((list(map(str, r.get("columns") or [])), parent,
                                              list(map(str, r.get("parent_columns") or []))))
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError):
        raise ValueError(f"{path.name} is not a schema file written by 'tbls out -t json'")
    if not tables:
        raise ValueError(f"{path.name} holds no tables")
    return tables


def auto_groups(tables):
    """Groups for a schema that names none: tables that reference each other stay together."""
    near = {n: set() for n in tables}
    for name, t in tables.items():
        for _, parent, _ in t["refs"]:
            if parent != name:
                near[name].add(parent)
                near[parent].add(name)
    rank = lambda n: (-len(near[n]), n)
    left, groups, loose = set(tables), [], []
    while left:
        start = min(left, key=rank)
        group, queue = [], [start]
        while queue and len(group) < MAX_GROUP:
            n = queue.pop(0)
            if n in left:
                left.remove(n)
                group.append(n)
                queue += sorted(near[n] & left, key=rank)
        if len(group) > 2:
            groups.append({"name": _clean(f"{group[0]} and related", 40), "tables": group})
        else:
            loose += group
    for i in range(0, len(loose), MAX_GROUP):
        groups.append({"name": "Other tables" if i == 0 else f"Other tables {i // MAX_GROUP + 1}",
                       "tables": loose[i:i + MAX_GROUP]})
    return groups


def _grouping(given, tables, where):
    """The author's groups checked against the schema: every table once, none invented."""
    if not isinstance(given, list) or not all(
            isinstance(g, dict) and set(g) == {"name", "tables"} and isinstance(g["name"], str)
            and 0 < len(g["name"]) <= 40 and isinstance(g["tables"], list)
            and all(isinstance(x, str) for x in g["tables"]) and 0 < len(g["tables"]) <= MAX_GROUP for g in given):
        raise ValueError(f"{where}: 'groups' is a list of {{name, tables}} with 1 to {MAX_GROUP} tables each")
    seen, faults = set(), []
    for g in given:
        for x in map(_short, g["tables"]):
            if x not in tables:
                faults.append(f"{where}: group '{g['name']}' names table '{x}', which the schema does not have")
            elif x in seen:
                faults.append(f"{where}: table '{x}' is in two groups")
            seen.add(x)
    faults += [f"{where}: table '{x}' is in no group" for x in sorted(set(tables) - seen)]
    if faults:
        raise ValueError("\n".join(faults))
    return [{"name": g["name"], "tables": [_short(x) for x in g["tables"]]} for g in given]


def _count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _views(level_id, node, tables, groups, source, used):
    """(the levels to add, the column lists per group view) for one data store."""
    top = _slug(f"{node['id']}-schema", used)
    ids, boxes = set(), set()
    at = {}                      # table -> (view id, box id, group index)
    views = []
    for i, g in enumerate(groups):
        views.append(_slug(f"{node['id']}-g{i + 1}", used))
        for name in g["tables"]:
            at[name] = (views[i], _slug(name, ids), i)
    group_boxes = [_slug(g["name"], boxes) for g in groups]
    links = {}
    for name, t in tables.items():
        for _, parent, _ in t["refs"]:
            a, b = at[name][2], at[parent][2]
            if a != b:
                links[(a, b)] = links.get((a, b), 0) + 1
    levels = [{"id": top, "title": _clean(f"{node.get('name', node['id'])} schema", 40), "level": 3, "parent": level_id,
               "nodes": [{"id": group_boxes[i], "kind": "component", "name": g["name"],
                          "type": _count(len(g["tables"]), "table"), "purpose": _clean(", ".join(g["tables"]), 600),
                          "sources": [source], "drill_to": views[i]} for i, g in enumerate(groups)],
               "edges": [{"from": group_boxes[a], "to": group_boxes[b], "label": _count(n, "foreign key")}
                         for (a, b), n in sorted(links.items())]}]
    cards = {}
    for i, g in enumerate(groups):
        nodes, edges, own = [], {}, []
        for name in g["tables"]:
            t, box = tables[name], at[name][1]
            nodes.append({"id": box, "kind": "store", "name": _clean(name, 40),
                          "type": _count(len(t["cols"]), "column"),
                          "purpose": t["comment"] or f"{'View' if t['view'] else 'Table'} {name}.", "sources": [source]})
            for cols, parent, _ in t["refs"]:
                if parent != name and at[parent][2] == i:
                    edges.setdefault((box, at[parent][1]), []).extend(cols)
            cols = []
            for c in t["cols"]:
                to = next(((p, pc[cc.index(c["name"])] if c["name"] in cc and len(pc) == len(cc) else "")
                           for cc, p, pc in t["refs"] if c["name"] in cc), None)
                col = dict(c)
                if to:
                    col["fk"] = {"name": f"{to[0]}.{to[1]}".rstrip("."), "to": f"#{at[to[0]][0]}:{at[to[0]][1]}"}
                cols.append(col)
            users = sorted({n for n, other in tables.items() if any(p == name for _, p, _ in other["refs"])})
            own.append({"id": box, "name": name, "view": t["view"], "comment": t["comment"], "cols": cols,
                        "checks": t["checks"], "triggers": t["triggers"], "indexes": t["indexes"],
                        "used": [{"name": n, "to": f"#{at[n][0]}:{at[n][1]}"} for n in users]})
        levels.append({"id": views[i], "title": _clean(g["name"], 40), "level": 4, "parent": top, "nodes": nodes,
                       "edges": [{"from": a, "to": b,
                                  "label": f"by {cc[0]}" if len(cc) == 1 and len(cc[0]) <= 36 else "refers to"}
                                 for (a, b), cc in sorted(edges.items())]})
        cards[views[i]] = own
    return top, levels, cards


def expand(model, folder, asset):
    """(model with the schema views added, {view id: column lists}, ids of the added views). A model that names
    no schema, or is not shaped like a model, comes back as it is. Raises ValueError with every fault."""
    if not (isinstance(model, dict) and isinstance(model.get("levels"), list)):
        return model, {}, set()
    wanted = [(lv, n) for lv in model["levels"] if isinstance(lv, dict) and isinstance(lv.get("nodes"), list)
              for n in lv["nodes"] if isinstance(n, dict) and ("schema" in n or "groups" in n)]
    if not wanted:
        return model, {}, set()
    used = {lv.get("id") for lv in model["levels"] if isinstance(lv, dict) and isinstance(lv.get("id"), str)}
    faults, added, cards, opened = [], [], {}, {}
    for lv, node in wanted:
        where = f"level '{lv.get('id')}', node '{node.get('id')}'"
        if not (node.get("kind") == "store" and lv.get("level") == 2 and isinstance(node.get("schema"), str)
                and isinstance(node.get("id"), str)):
            faults.append(f"{where}: 'schema' (with optional 'groups') belongs on a level 2 data store")
            continue
        if "drill_to" in node:
            faults.append(f"{where}: give 'schema' or 'drill_to', not both; the schema draws the views below")
            continue
        if model.get("depth") not in (3, 4):
            faults.append(f"{where}: 'schema' needs depth 3 (table groups) or 4 (tables and columns)")
            continue
        try:
            path = asset(folder, node["schema"], {".json": "application/json"}, MAX_BYTES)
            tables = read_schema(path)
            groups = _grouping(node["groups"], tables, where) if "groups" in node else auto_groups(tables)
            if len(groups) > MAX_GROUPS:
                raise ValueError(f"{where}: {len(groups)} table groups; the limit is {MAX_GROUPS}. Name 'groups'")
        except ValueError as e:
            faults += str(e).split("\n") if str(e).startswith(where) else [f"{where}: {e}"]
            continue
        top, levels, own = _views(lv["id"], node, tables, groups, _clean(node["schema"], 120), used)
        if model["depth"] == 3:      # the groups only: the level below is the tables
            levels, own = levels[:1], {}
            levels[0]["nodes"] = [{k: v for k, v in n.items() if k != "drill_to"} for n in levels[0]["nodes"]]
        opened[(lv["id"], node["id"])] = top
        added += levels
        cards.update(own)
    if faults:
        raise ValueError("\n".join(faults))
    levels = [dict(lv, nodes=[dict(n, drill_to=opened[(lv["id"], n["id"])])
                              if isinstance(n, dict) and (lv.get("id"), n.get("id")) in opened else n
                              for n in lv["nodes"]])
              if isinstance(lv, dict) and isinstance(lv.get("nodes"), list) else lv for lv in model["levels"]]
    return dict(model, levels=levels + added), cards, {lv["id"] for lv in added}
