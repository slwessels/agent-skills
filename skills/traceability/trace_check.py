#!/usr/bin/env python3
"""Traceability check: capability -> requirement -> test (standard library only, no network, runs no test).

Usage: python3 trace_check.py <docs/traceability> [--tests <folder>]... [--capabilities <capability-map.json>]
                              [--journeys <journey-map.json>] [--progress <progress.json>] [--results <playwright.json>]
                              [--stubs <new.spec.ts>] [--check]

Reads <folder>/registry.json (requirements and stated skips), the capability and journey models, the build status
in progress.json when there is one (without it everything counts as built), and the test
files' tags (@cap:ID @req:ID @journey:ID.STEP). Writes <folder>/trace.json (the three page generators show it)
and <folder>/matrix.md. Exits 1 with one message per fault: a broken or orphaned reference, or a capability,
requirement or built journey step with no requirement or running test and no stated reason. A broken reference
writes nothing; a coverage gap still writes, so the pages can show it. --check writes nothing and also fails when
the two written files are out of date. --stubs writes a Playwright skeleton for built steps that have no test.
"""
import json
import re
import sys
from pathlib import Path

ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$")
TAG = re.compile(r"@(cap|req|journey)[:\-]([A-Za-z0-9](?:[A-Za-z0-9_.\-]*[A-Za-z0-9])?)")
TEST_FILE = re.compile(r"\.(spec|test)\.[cm]?[jt]sx?$")
CALL = re.compile(r"(?<![\w.$])(test\.describe|describe|test|it)((?:\.(?:skip|fixme|only|fail|parallel|serial))*)\s*\(")
SKIP_DIRS = {"node_modules", "dist", "build", ".git", "coverage", "test-results", "playwright-report"}
DEFAULT_PAGES = {"capabilities": "../capabilities/index.html", "journeys": "../journeys/index.html",
                 "architecture": "../architecture/index.html"}


# ---------------------------------------------------------------- reading tests

def blank(src):
    """Two copies of a script, same length: without comments, and also with the insides of strings blanked."""
    code, bare, i, n, last = list(src), list(src), 0, len(src), "("

    def wipe(copy, a, b):
        for k in range(a, min(b, n)):
            if copy[k] != "\n":
                copy[k] = " "
    while i < n:
        c, two = src[i], src[i:i + 2]
        if two == "//":
            j = src.find("\n", i)
            j = n if j < 0 else j
            wipe(code, i, j), wipe(bare, i, j)
        elif two == "/*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            wipe(code, i, j), wipe(bare, i, j)
        elif c in "'\"`" or (c == "/" and last in "(,=:[!&|?{};+-*<>~^%"):
            j, cls = i + 1, False
            while j < n and (src[j] != c or cls) and not (c != "`" and src[j] == "\n"):
                if c == "/" and src[j] in "[]":
                    cls = src[j] == "["
                j += 2 if src[j] == "\\" else 1
            wipe(bare, i + 1, j)
            j += 1
            last = "a"
        else:
            j = i + 1
            if not c.isspace():
                last = c
        i = j
    return "".join(code), "".join(bare)


def closing(bare, opening):
    depth = 0
    for i in range(opening, len(bare)):
        if bare[i] == "(":
            depth += 1
        elif bare[i] == ")":
            depth -= 1
            if not depth:
                return i
    return len(bare)


def read_tests(src, name):
    """Every test in one file: its line, title, tags (its own and its describe blocks') and whether it runs."""
    code, bare = blank(src)
    groups, found = [], []
    for m in CALL.finditer(bare):
        start, end = m.end() - 1, closing(bare, m.end() - 1)
        args = code[start + 1:end]
        title = re.match(r"\s*(['\"`])((?:\\.|(?!\1).)*)\1", args, re.S)
        group = m.group(1).endswith("describe")
        off = ".skip" in m.group(2) or ".fixme" in m.group(2)
        if not title:
            # test.skip() or test.fixme(true, 'why') inside a test body: that test does not run
            if off and found and start < found[-1]["end"] and re.match(r"\s*(\)|true\b)", code[start + 1:end + 1]):
                found[-1]["off"] = True
            continue
        body = re.search(r"=>|\bfunction\b", bare[start + 1:end])
        head = args[:body.start()] if body else args
        item = {"start": start, "end": end, "off": off, "tags": sorted({f"@{a}:{b}" for a, b in TAG.findall(head)})}
        if group:
            groups.append(item)
            continue
        inside = [g for g in groups if g["start"] < start < g["end"]]
        item.update(file=name, line=src.count("\n", 0, m.start()) + 1, title=title.group(2)[:160],
                    tags=sorted(set(item["tags"]).union(*[g["tags"] for g in inside])),
                    off=off or any(g["off"] for g in inside) or not body)
        found.append(item)
    return found


def find_tests(folders, errs):
    out = []
    for folder in folders:
        root = Path(folder)
        if not root.is_dir():
            errs.append(f"tests: no such folder: {folder}")
            continue
        for p in sorted(root.rglob("*")):
            if p.is_file() and TEST_FILE.search(p.name) and not SKIP_DIRS & set(p.relative_to(root).parts[:-1]):
                name = (Path(root.name) / p.relative_to(root)).as_posix()
                for t in read_tests(p.read_text(encoding="utf-8", errors="replace"), name):
                    out.append({"file": t["file"], "line": t["line"], "title": t["title"], "tags": t["tags"],
                                "state": "planned" if t["off"] else "written"})
    return out


def apply_results(tests, path):
    """Marks tests passed or failed from Playwright's JSON report."""
    seen = {}

    def walk(suite):
        for spec in suite.get("specs", []):
            states = [t.get("status") for t in spec.get("tests", [])]
            state = "failed" if "unexpected" in states else \
                "passed" if any(s in ("expected", "flaky") for s in states) else "planned"
            seen[(Path(spec.get("file", "")).name, spec.get("line"))] = state
        for child in suite.get("suites", []):
            walk(child)
    for s in json.loads(Path(path).read_text(encoding="utf-8")).get("suites", []):
        walk(s)
    for t in tests:
        t["state"] = seen.get((Path(t["file"]).name, t["line"]), t["state"])


# ---------------------------------------------------------------- reading the models

def load(path, what, errs):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(d, dict):
            return d
        errs.append(f"{what}: {path} must hold one object")
    except (ValueError, OSError, RecursionError) as e:
        errs.append(f"{what}: cannot read {path}: {str(e)[:100]}")
    return {}


def capabilities_of(model, errs):
    """{id: {name, part, parent}} from a capability map model or an inline list."""
    out = {}
    caps = model if isinstance(model, list) else [c for layer in model.get("layers", []) for c in layer.get("capabilities", [])]
    for c in caps:
        for item, parent in [(c, None)] + [(p, c.get("id")) for p in c.get("parts", []) if p.get("id")]:
            i = item.get("id")
            if not (isinstance(i, str) and ID.match(i)):
                errs.append(f"capability '{i}': bad or missing id")
            elif i in out:
                errs.append(f"capability '{i}': duplicate id")
            else:
                out[i] = {"name": str(item.get("name", i)), "part": parent is not None, "parent": parent}
    return out


def apply_progress(data, caps, steps):
    """Marks what is not built yet, from progress.json, so no running test is asked of it."""
    for key, v in data.get("steps", {}).items():
        if key in steps:
            steps[key]["status"] = v.get("status", "built")
    for key, v in data.get("parts", {}).items():
        if key in caps:
            caps[key]["built"] = v.get("built")
    for cid, c in caps.items():
        below = [v.get("built") for v in caps.values() if v["parent"] == cid]
        if below and all(b == 0 for b in below):
            c["built"] = 0


def steps_of(model, errs):
    """{journey.step: {name, status, journey, action}} from a journey map model or an inline list."""
    out, seen = {}, set()
    for j in model if isinstance(model, list) else model.get("journeys", []):
        jid = j.get("id")
        if jid in seen or not (isinstance(jid, str) and ID.match(jid)) or "." in jid:
            errs.append(f"journey '{jid}': duplicate or bad id (no dots)")
            continue
        seen.add(jid)
        for s in [s for p in j.get("phases", []) for s in p.get("steps", [])] or j.get("steps", []):
            key = f"{jid}.{s.get('id')}"
            if key in out:
                errs.append(f"step '{key}': duplicate id")
            out[key] = {"name": str(s.get("name", key)), "status": s.get("status", "built"), "journey": str(j.get("name", jid)),
                        "action": str(s.get("action", ""))}
    return out


# ---------------------------------------------------------------- the check

def check(reg, caps, steps, tests):
    """(broken, gaps, trace). Broken references stop the run; gaps are written and reported."""
    broken, gaps = [], []
    reqs, skips = {}, {}
    for r in reg.get("requirements", []):
        if not isinstance(r, dict) or not (isinstance(r.get("id"), str) and ID.match(r["id"])):
            broken.append(f"requirement {str(r)[:60]}: needs an 'id'")
            continue
        rid = r["id"]
        if set(r) - {"id", "text", "capability", "steps", "source"} or not isinstance(r.get("text"), str) or not r["text"].strip():
            broken.append(f"requirement '{rid}': keys are id, text, capability, steps, source; 'text' is needed")
        if rid in reqs:
            broken.append(f"requirement '{rid}': duplicate id")
        if r.get("capability") not in caps:
            broken.append(f"requirement '{rid}': capability '{r.get('capability')}' does not exist")
        for s in r.get("steps", []):
            if s not in steps:
                broken.append(f"requirement '{rid}': journey step '{s}' does not exist")
        reqs[rid] = r
    for s in reg.get("skips", []):
        if not isinstance(s, dict) or set(s) != {"id", "reason"} or not str(s.get("reason", "")).strip():
            broken.append(f"skip {str(s)[:60]}: needs exactly 'id' and a 'reason'")
        elif s["id"] not in caps and s["id"] not in reqs and s["id"] not in steps:
            broken.append(f"skip '{s['id']}': nothing has this id")
        else:
            skips[s["id"]] = str(s["reason"])
    journeys = {k.split(".", 1)[0] for k in steps}
    known = {"cap": set(caps), "req": set(reqs), "journey": set(steps) | journeys}
    for t in tests:
        where = f"test {t['file']}:{t['line']}"
        if not t["tags"]:
            broken.append(f"{where}: no @cap, @req or @journey tag, so it traces to nothing")
        for tag in t["tags"]:
            kind, _, ident = tag[1:].partition(":")
            if ident not in known[kind]:
                broken.append(f"{where}: {tag} names nothing that exists")
    if broken:
        return broken, gaps, None

    tagged = {}
    for i, t in enumerate(tests):
        for tag in t["tags"]:
            tagged.setdefault(tag, []).append(i)

    def state(ids):
        found = {tests[i]["state"] for i in ids}
        return next((s for s in ("failed", "passed", "written", "planned") if s in found), "none")

    def runs(ids):
        return any(tests[i]["state"] != "planned" for i in ids)

    trace = {"pages": {}, "capabilities": {}, "requirements": {}, "steps": {}, "tests": tests}
    for rid, r in reqs.items():
        ids = tagged.get(f"@req:{rid}", [])
        trace["requirements"][rid] = {"text": r["text"], "cap": r["capability"], "steps": r.get("steps", []),
                                      "tests": ids, "state": state(ids), "skip": skips.get(rid, "")}
        if not runs(ids) and rid not in skips and caps[r["capability"]].get("built") != 0:
            gaps.append(f"requirement '{rid}': no running test and no skip reason")
    for cid, c in caps.items():
        below = [k for k, v in caps.items() if v["parent"] == cid]
        family = [cid] + below
        mine = [r for r in reqs if reqs[r]["capability"] == cid]
        ids = sorted({i for k in family for i in tagged.get(f"@cap:{k}", [])}
                     | {i for r in reqs if reqs[r]["capability"] in family for i in tagged.get(f"@req:{r}", [])})
        trace["capabilities"][cid] = {"name": c["name"], "part": c["part"], "parent": c["parent"], "requirements": mine,
                                      "tests": ids, "state": state(ids), "skip": skips.get(cid) or skips.get(c["parent"], "")}
        if cid in skips or c["parent"] in skips or (below and not mine and not ids and all(k in skips or caps[k].get("built") == 0 for k in below)):
            continue
        if not mine and not any(reqs[r]["capability"] in below for r in reqs):
            gaps.append(f"capability '{cid}' ({c['name']}): no requirement and no skip reason")
        elif not runs(ids) and c.get("built") != 0:
            gaps.append(f"capability '{cid}' ({c['name']}): no running test and no skip reason")
    for key, s in steps.items():
        mine = [r for r in reqs if key in reqs[r].get("steps", [])]
        ids = sorted(set(tagged.get(f"@journey:{key}", [])) | {i for r in mine for i in tagged.get(f"@req:{r}", [])})
        cids = sorted({reqs[r]["capability"] for r in mine}
                      | {t.split(":", 1)[1] for i in ids for t in tests[i]["tags"] if t.startswith("@cap:")})
        trace["steps"][key] = {"name": s["name"], "requirements": mine, "caps": cids, "tests": ids, "state": state(ids)}
        if key not in skips:
            if not mine and not ids:
                gaps.append(f"step '{key}': no requirement or test names it and there is no skip reason")
            elif s["status"] in ("built", "partial") and not runs(ids):
                gaps.append(f"step '{key}': built, but no running test and no skip reason")
    return broken, gaps, trace


def matrix(trace, skips_note):
    def cell(s):
        return " ".join(str(s).split()).replace("|", "\\|").replace("<", "&lt;")
    words = {"passed": "passed", "failed": "FAILED", "written": "written", "planned": "planned only", "none": "NONE"}
    out = ["# Traceability matrix", "", "Made by trace_check.py. Do not edit.", "",
           "| Capability | Requirement | Journey steps | Tests | State |", "|---|---|---|---|---|"]
    for cid, c in trace["capabilities"].items():
        if not c["requirements"] and any(v["parent"] == cid for v in trace["capabilities"].values()):
            continue  # its parts have their own rows
        for rid in c["requirements"]:
            r = trace["requirements"][rid]
            files = "<br>".join(f"{cell(trace['tests'][i]['file'])}:{trace['tests'][i]['line']}" for i in r["tests"])
            note = f" (skipped: {cell(r['skip'])})" if r["skip"] else ""
            out.append(f"| {cell(cid)} {cell(c['name'])} | {cell(rid)} {cell(r['text'])} | {cell(', '.join(r['steps']))} "
                       f"| {files} | {words[r['state']]}{note} |")
        if not c["requirements"]:
            note = f" (skipped: {cell(c['skip'])})" if c["skip"] else ""
            out.append(f"| {cell(cid)} {cell(c['name'])} | none |  |  | {words[c['state']]}{note} |")
    return "\n".join(out + skips_note) + "\n"


def stubs(trace, steps):
    """A Playwright skeleton: one test.fixme for each built step with no test, so nothing passes until it is written."""
    q = lambda s: json.dumps(" ".join(s.split()))
    note = lambda s: " ".join(s.split()).replace("*/", "* /")
    out = ["import { test, expect } from '@playwright/test';", "",
           "// Made from the journey map. Write each test, then change test.fixme to test.", ""]
    journeys, count = {}, 0
    for key, s in steps.items():
        if s["status"] in ("built", "partial") and not trace["steps"][key]["tests"]:
            journeys.setdefault((key.split(".")[0], s["journey"]), []).append((key, s))
    for (jid, name), items in journeys.items():
        out.append(f"test.describe({q(name + ' journey')}, () => {{")
        for key, s in items:
            st = trace["steps"][key]
            tags = [f"@journey:{key}"] + [f"@req:{r}" for r in st["requirements"]] + [f"@cap:{c}" for c in st["caps"]]
            out.append(f"  test.fixme({q(s['name'])}, {{ tag: {json.dumps(tags)} }}, async ({{ page }}) => {{")
            if s["action"]:
                out.append(f"    // Do: {note(s['action'])}")
            out += [f"    // Check: {note(trace['requirements'][r]['text'])}" for r in st["requirements"]]
            out.append("  });")
            count += 1
        out += ["});", ""]
    return "\n".join(out), count


def main(argv):
    def fail(msgs):
        for m in msgs:
            print(f"trace_check: {m}", file=sys.stderr)
        return 1
    usage = __doc__.split("Usage: ")[1].split("\n\n")[0]
    args, opt, tests_dirs, only_check = list(argv), {}, [], False
    folder = None
    while args:
        a = args.pop(0)
        if a == "--check":
            only_check = True
        elif a in ("--tests", "--capabilities", "--journeys", "--progress", "--results", "--stubs"):
            if not args:
                return fail([usage])
            v = args.pop(0)
            tests_dirs.append(v) if a == "--tests" else opt.update({a[2:]: v})
        elif folder is None and not a.startswith("--"):
            folder = Path(a)
        else:
            return fail([usage])
    if folder is None:
        return fail([usage])
    errs = []
    reg = load(folder / "registry.json", "registry", errs)
    if errs:
        return fail(errs)
    models = {}
    for key, default, reader in (("capabilities", "capability-map.json", capabilities_of), ("journeys", "journey-map.json", steps_of)):
        path = Path(opt.get(key) or folder.parent / key / default)
        src = reg[key] if isinstance(reg.get(key), list) and key not in opt else \
            load(path, key, errs) if key in opt or path.is_file() else None
        try:
            models[key] = reader(src, errs) if src is not None else {}
        except (AttributeError, TypeError, KeyError):
            errs.append(f"{key}: the model does not have the expected shape")
    if not errs and not models["capabilities"]:
        errs.append("no capabilities: give --capabilities or write the capability map first")
    tests = find_tests(tests_dirs, errs)
    progress = Path(opt.get("progress") or folder.parent / "progress" / "progress.json")
    if "progress" in opt or progress.is_file():
        data = load(progress, "progress", errs)
        try:
            apply_progress(data, models["capabilities"], models["journeys"])
        except (AttributeError, TypeError, KeyError):
            errs.append("progress: the file does not have the expected shape")
    if errs:
        return fail(errs)
    if "results" in opt:
        try:
            apply_results(tests, opt["results"])
        except (ValueError, OSError, AttributeError) as e:
            return fail([f"results: not a Playwright JSON report: {str(e)[:100]}"])
    try:
        broken, gaps, trace = check(reg, models["capabilities"], models["journeys"], tests)
    except (AttributeError, TypeError, KeyError):
        return fail(["registry: 'requirements' and 'skips' must be lists of objects"])
    if broken:
        return fail(broken)
    pages = reg.get("pages", {})
    for k, v in DEFAULT_PAGES.items():
        if isinstance(pages, dict) and k not in pages and (folder / v).parent.is_dir():
            trace["pages"][k] = v
        elif isinstance(pages, dict) and isinstance(pages.get(k), str):
            trace["pages"][k] = pages[k]
    extra = sorted(set(reg) - {"project", "pages", "requirements", "skips", "capabilities", "journeys"})
    note = ["", f"Registry sections not checked: {', '.join(extra)}."] if extra else []
    written = {"trace.json": json.dumps(trace, indent=1, sort_keys=True) + "\n", "matrix.md": matrix(trace, note)}
    if "stubs" in opt:
        target = Path(opt["stubs"])
        text, count = stubs(trace, models["journeys"])
        if only_check or target.exists():
            return fail([f"stubs: {target} exists or --check was given; nothing is overwritten"])
        if count:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        print(f"trace_check: {count} test skeletons" + (f" in {target}" if count else ""))
    if only_check:
        gaps += [f"{n} is out of date: run without --check and commit it" for n, t in written.items()
                 if not (folder / n).is_file() or (folder / n).read_text(encoding="utf-8") != t]
    else:
        for n, t in written.items():
            (folder / n).write_text(t, encoding="utf-8")
    ran = sum(1 for t in tests if t["state"] != "planned")
    print(f"trace_check: {len(trace['capabilities'])} capabilities and parts, {len(trace['requirements'])} requirements, "
          f"{len(trace['steps'])} journey steps, {len(tests)} tests ({ran} running), {len(gaps)} gaps")
    return fail(gaps) if gaps else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
