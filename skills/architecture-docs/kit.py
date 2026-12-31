"""Shared parts of the diagram skills: project styling, local pictures, model checks, page pieces.
Standard library only, no network. The same file is in each diagram skill, so each folder works alone.

theme.json (all keys optional):
{"name": "Project name shown in the header",
 "logo": "logo.svg",
 "colors": {"bg": "#ffffff", "ink": "#14181f", "muted": "#5a6270", "panel": "#f6f8fa", "line": "#d0d7de",
            "brand": "#0b2545", "accent": "#e8590c", "link": "#1168bd", "person": "#08427b", "system": "#1168bd",
            "container": "#438dd5", "component": "#85bbf0", "external": "#8c8c8c", "store": "#438dd5"},
 "fonts": {"heading": "Inter, system-ui, sans-serif", "body": "Inter, system-ui, sans-serif",
           "files": [{"family": "Inter", "file": "inter.woff2", "weight": "400"}]}}
Logo and font paths are relative to the folder that holds theme.json. They are embedded in the page.
"""
import base64
import datetime
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

COLOR_KEYS = ("bg", "ink", "muted", "panel", "line", "brand", "accent", "link",
              "person", "system", "container", "component", "external", "store")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_NAME = r"(?:'[A-Za-z0-9 \-]+'|[A-Za-z0-9 \-]+)"
FONT = re.compile(rf"^(?=.{{1,120}}$)\s*{_NAME}(?:\s*,\s*{_NAME})*\s*$")  # a CSS font list, quotes paired
FAMILY = re.compile(r"^[A-Za-z0-9 \-]{1,60}$")
SURFACE = ("bg", "ink", "muted", "panel", "line")
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
          ".svg": "image/svg+xml"}
FONTS = {".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf"}


def asset(root, rel, types, max_bytes):
    """Path of a local file inside root with an allowed type, else ValueError."""
    if not isinstance(rel, str) or not rel.strip():
        raise ValueError("a file path must be non-empty text")
    if re.match(r"^([A-Za-z]:|[\\/])", rel):
        raise ValueError(f"'{rel}' must be a path relative to the folder")
    base = Path(root).resolve()
    p = (base / rel).resolve()
    if base not in p.parents:
        raise ValueError(f"'{rel}' is outside {base.name}/")
    if p.suffix.lower() not in types:
        raise ValueError(f"'{rel}': type must be one of {', '.join(sorted(types))}")
    if not p.is_file():
        raise ValueError(f"'{rel}' does not exist")
    if p.stat().st_size > max_bytes:
        raise ValueError(f"'{rel}' is larger than {max_bytes // 1024} KB")
    return p


def data_uri(path, types):
    return f"data:{types[path.suffix.lower()]};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def ink_on(color):
    """Black or white, whichever reads better on this background."""
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#111111" if lum > 0.179 else "#ffffff"


def complete(colors):
    """A theme that sets one surface or text colour gets all of them, so it never mixes with a page's defaults."""
    if not set(colors) & set(SURFACE):
        return dict(colors)
    c = dict(colors)
    back = c.get("bg") or c.get("panel") or (ink_on(c["ink"]) if "ink" in c else "#ffffff")
    c.setdefault("bg", back)
    c.setdefault("panel", back)
    c.setdefault("ink", ink_on(c["panel"]))
    c.setdefault("muted", c["ink"])
    c.setdefault("line", "#8a93a0")
    return c


def is_date(value):
    """True for a real calendar date written as 2026-01-31."""
    if not (isinstance(value, str) and DATE.match(value)):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def load(folder, explicit=None):
    """The theme for a docs folder: the file given, else <folder>/theme.json, else no theme.
    Returns {"name", "logo", "colors", "heading", "body", "font_css"}; raises ValueError."""
    out = {"name": "", "logo": "", "colors": {}, "heading": "", "body": "", "font_css": ""}
    path = Path(explicit) if explicit else Path(folder) / "theme.json"
    if not path.is_file():
        if explicit:
            raise ValueError(f"no theme file: {path}")
        return out
    try:
        t = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError, RecursionError) as e:
        raise ValueError(f"{path} is not valid JSON: {str(e)[:120]}")
    if not isinstance(t, dict) or set(t) - {"name", "logo", "colors", "fonts"}:
        raise ValueError("theme: the keys are name, logo, colors, fonts")
    root = path.parent
    name = t.get("name", "")
    if not isinstance(name, str) or len(name) > 60:
        raise ValueError("theme: 'name' must be text of at most 60 characters")
    out["name"] = name
    colors = t.get("colors", {})
    if not isinstance(colors, dict):
        raise ValueError("theme: 'colors' must be an object")
    for k, v in colors.items():
        if k not in COLOR_KEYS or not isinstance(v, str) or not HEX.match(v):
            raise ValueError(f"theme: colour '{k}' must be one of {', '.join(COLOR_KEYS)} written as #rrggbb")
    out["colors"] = complete(colors)
    if t.get("logo"):
        out["logo"] = data_uri(asset(root, t["logo"], IMAGES, 512 * 1024), IMAGES)
    fonts = t.get("fonts", {})
    if not isinstance(fonts, dict) or set(fonts) - {"heading", "body", "files"}:
        raise ValueError("theme: 'fonts' takes heading, body and files")
    for k in ("heading", "body"):
        v = fonts.get(k, "")
        if v and not (isinstance(v, str) and FONT.match(v)):
            raise ValueError(f"theme: font '{k}' must be a plain CSS font list")
        out[k] = v
    files = fonts.get("files", [])
    if not isinstance(files, list) or not all(isinstance(f, dict) for f in files):
        raise ValueError("theme: 'fonts.files' must be a list of objects")
    for f in files:
        fam, weight = str(f.get("family", "")), str(f.get("weight", "400"))
        if not FAMILY.match(fam) or not re.match(r"^[1-9]00$", weight):
            raise ValueError("theme: each font file needs a family and a weight from 100 to 900")
        uri = data_uri(asset(root, f.get("file"), FONTS, 1024 * 1024), FONTS)
        out["font_css"] += f"@font-face{{font-family:'{fam}';font-weight:{weight};src:url({uri})}}"
    return out


def css(theme, names):
    """CSS that applies the theme. `names` maps theme colour keys to the page's CSS variables."""
    c = theme["colors"]
    decls = [f"--{var}:{c[key]}" for key, var in names.items() if key in c]
    if "brand" in c:
        decls.append(f"--brand-ink:{ink_on(c['brand'])}")
    if "accent" in c:
        decls.append(f"--accent-ink:{ink_on(c['accent'])}")
    if "system" in c and "system" in names:
        decls.append(f"--sys-ink:{ink_on(c['system'])}")
    out = theme["font_css"]
    if decls:
        out += ":root{" + ";".join(decls) + "}"
    if theme["body"]:
        out += f"body{{font-family:{theme['body']}}}svg text{{font-family:{theme['body']}}}"
    if theme["heading"]:
        out += f"h1,h2,h3{{font-family:{theme['heading']}}}"
    return out


# ---------------------------------------------------------------- model checks and page pieces

ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
NO_THEME = {"name": "", "logo": "", "colors": {}, "heading": "", "body": "", "font_css": ""}


class Check:
    """Collects one message per fault."""

    def __init__(self):
        self.errs = []

    def add(self, where, msg):
        self.errs.append(f"{where}: {msg}")

    def obj(self, d, where, required, optional=()):
        if not isinstance(d, dict):
            self.add(where, "must be an object")
            return {}
        for k in d:
            if k not in required and k not in optional:
                self.add(where, f"unknown key '{k}'")
        for k in required:
            if k not in d:
                self.add(where, f"missing key '{k}'")
        return d

    def text(self, d, key, where, maxlen):
        if key in d:
            v = d[key]
            if not isinstance(v, str) or not v.strip() or CTRL.search(v) or len(v) > maxlen:
                self.add(where, f"'{key}' must be text of 1 to {maxlen} characters")

    def items(self, d, key, where, maxn, minn=0):
        v = d.get(key, [])
        if not isinstance(v, list) or not minn <= len(v) <= maxn:
            if key in d or minn:
                self.add(where, f"'{key}' must be a list of {minn} to {maxn} items")
            return []
        return v

    def lines(self, d, key, where, maxn, maxlen):
        for x in self.items(d, key, where, maxn):
            if not isinstance(x, str) or not x.strip() or CTRL.search(x) or len(x) > maxlen:
                self.add(where, f"'{key}' holds lines of 1 to {maxlen} characters")
                return

    def screen(self, x, where):
        x = self.obj(x, where, ("file", "caption"))
        self.text(x, "file", where, 160)
        self.text(x, "caption", where, 80)

    def links(self, d, where):
        for i, x in enumerate(self.items(d, "links", where, 6)):
            x = self.obj(x, f"links[{i}]", ("label", "href"))
            self.text(x, "label", f"links[{i}]", 40)
            h = x.get("href", "")
            if not (isinstance(h, str) and (h.startswith("https://") or re.match(r"^[A-Za-z0-9_./#-]+$", h))
                    and not h.startswith("//")):
                self.add(f"links[{i}]", "'href' must be a relative path or start with https://")


def esc(s):
    return html.escape(str(s), quote=True)


def md(s):
    s = " ".join(str(s).split())
    for a, b in (("\\", "\\\\"), ("*", "\\*"), ("`", "\\`"), ("|", "\\|"), ("<", "&lt;"), (">", "&gt;"), ("](", "]\\(")):
        s = s.replace(a, b)
    return s


def load_screens(files, folder, link=False):
    """{file: what the page loads}. Every screenshot must be a picture inside the docs folder."""
    out, errs = {}, []
    for rel in sorted(set(files)):
        try:
            p = asset(folder, rel, IMAGES, 2 * 1024 * 1024)
        except ValueError as e:
            errs.append(f"screens: {e}")
            continue
        out[rel] = quote(p.relative_to(Path(folder).resolve()).as_posix()) if link else data_uri(p, IMAGES)
    if errs:
        raise ValueError("\n".join(errs))
    return out


BASE_CSS = """*{box-sizing:border-box}html{scroll-behavior:smooth}
:root{--bg:#f6f8fa;--ink:#14181f;--muted:#5a6270;--panel:#ffffff;--line:#d0d7de;--brand:#0b2545;--brand-ink:#ffffff;--accent:#e8590c;--accent-ink:#111111;--link:#1168bd}
body{margin:0;font:15px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--ink)}a{color:var(--link)}
header{background:var(--brand);color:var(--brand-ink);padding:2rem 5vw 1.6rem}header a{color:inherit}header p{max-width:80ch;margin:.3rem 0}
header img.logo{height:32px;display:block;margin-bottom:.6rem}h1{margin:.1rem 0 .4rem;font-size:1.9rem}h2{margin:2rem 0 .8rem;font-size:1.35rem}h3{margin:0;font-size:1.1rem}
nav{position:sticky;top:0;z-index:5;background:var(--panel);border-bottom:2px solid var(--accent);padding:.6rem 5vw;display:flex;gap:1.3rem;flex-wrap:wrap;font-weight:600;font-size:.9rem}
nav a{color:var(--ink);text-decoration:none}main{padding:.5rem 5vw 3rem;max-width:1500px}footer{padding:1rem 5vw 2rem;color:var(--muted);font-size:.85rem}
.kpis{display:flex;gap:.8rem;flex-wrap:wrap;margin-top:1rem}.kpis div{border:1px solid currentColor;border-radius:10px;padding:.5rem 1rem}.kpis b{display:block;font-size:1.5rem}
.table{overflow-x:auto}table{width:100%;border-collapse:collapse;background:var(--panel)}th,td{padding:.5rem .7rem;border-bottom:1px solid var(--line);text-align:left;vertical-align:top;font-size:.9rem}
th{background:var(--brand);color:var(--brand-ink);font-size:.75rem;text-transform:uppercase;letter-spacing:.04em}
.shot{all:unset;cursor:zoom-in;display:block;border:1px solid var(--line);border-radius:8px;overflow:hidden;background:var(--panel)}.shot:focus-visible{outline:3px solid var(--accent)}
.shot img{display:block;width:100%;aspect-ratio:16/10;object-fit:cover;object-position:top}.shot span{display:block;font-size:.75rem;padding:.25rem .5rem;color:var(--ink)}
dialog{border:0;border-radius:8px;padding:.6rem;max-width:min(1200px,96vw);max-height:94vh;background:var(--panel);color:var(--ink)}
dialog::backdrop{background:rgba(0,0,0,.82)}dialog img{display:block;max-width:100%;margin-top:.5rem}dialog button{font:inherit;cursor:pointer}
"""

# Click a picture to see it whole; Previous and Next (or the arrow keys) walk the pictures of its group.
VIEWER = """<dialog id="lb" aria-label="Screenshot"><button type="button" id="lbx">Close</button> <button type="button" id="lbp">&#8592; Previous</button>
<button type="button" id="lbn">Next &#8594;</button> <strong id="lbt"></strong><img id="lbi" alt=""></dialog>
<script>
(function(){
"use strict";
var lb=document.getElementById("lb"),set=[],at=0;
var P=JSON.parse(document.getElementById("pictures").textContent);
Array.prototype.forEach.call(document.querySelectorAll("img[data-f]"),function(i){i.src=P[i.getAttribute("data-f")]});
function open(i){at=(i+set.length)%set.length;var b=set[at],img=document.getElementById("lbi");
 img.src=b.querySelector("img").src;img.alt=b.getAttribute("data-c");document.getElementById("lbt").textContent=b.getAttribute("data-c");
 if(!lb.open)lb.showModal()}
document.addEventListener("click",function(ev){var b=ev.target.closest&&ev.target.closest(".shot");if(!b)return;
 set=Array.prototype.slice.call(document.querySelectorAll('.shot[data-g="'+b.getAttribute("data-g")+'"]'));open(set.indexOf(b))});
document.getElementById("lbx").addEventListener("click",function(){lb.close()});
document.getElementById("lbp").addEventListener("click",function(){open(at-1)});
document.getElementById("lbn").addEventListener("click",function(){open(at+1)});
document.addEventListener("keydown",function(ev){if(!lb.open)return;if(ev.key==="ArrowLeft")open(at-1);if(ev.key==="ArrowRight")open(at+1)});
})();
</script>"""


def shot(screens, x, group, caption=None):
    """A thumbnail. Its picture is filled in from the page's one copy, so a reused screen is embedded once."""
    c = esc(caption or x["caption"])
    return (f'<button type="button" class="shot" data-g="{esc(group)}" data-c="{c}">'
            f'<img data-f="{esc(x["file"])}" alt=""><span>{c}</span></button>')


def page(title, theme, header, nav, body, foot, css_extra, screens):
    """A whole self-contained page. `header`, `nav`, `body`, `foot` are trusted HTML built with esc()."""
    logo = f'<img class="logo" src="{theme["logo"]}" alt="">' if theme["logo"] else ""
    styled = css(theme, {"bg": "bg", "ink": "ink", "muted": "muted", "panel": "panel", "line": "line",
                         "brand": "brand", "accent": "accent", "link": "link"})
    pictures = json.dumps(screens, ensure_ascii=True).replace("<", "\\u003c")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{esc(title)}</title><style>{BASE_CSS}{css_extra}{styled}'
            f'</style></head><body><header>{logo}{header}</header><nav>{nav}</nav><main>{body}</main>'
            f'<footer>{foot}</footer><script type="application/json" id="pictures">{pictures}</script>{VIEWER}</body></html>\n')


def write(folder, page_html, readme):
    """Both files, or neither: the text is encoded before any file is opened."""
    try:
        data = [("index.html", page_html.encode("utf-8")), ("README.md", readme.encode("utf-8"))]
    except UnicodeEncodeError:
        raise ValueError("the model or theme holds a character that cannot be written (a lone surrogate)")
    for name, raw in data:
        (Path(folder) / name).write_bytes(raw)


def run(argv, model_name, problems, render, screen_files):
    """Command line shared by the page generators: <docs folder> [--theme file] [--link-screens]."""
    tool = Path(sys.argv[0]).stem

    def fail(msgs):
        for m in msgs:
            print(f"{tool}: {m}", file=sys.stderr)
        return 1
    usage = f"usage: python3 {tool}.py <docs folder> [--theme theme.json] [--link-screens]"
    args, theme_file, link = list(argv), None, False
    if "--link-screens" in args:
        args.remove("--link-screens")
        link = True
    if "--theme" in args:
        i = args.index("--theme")
        if i + 1 >= len(args):
            return fail([usage])
        theme_file = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        return fail([usage])
    folder = Path(args[0])
    src = folder / model_name
    if not src.is_file():
        return fail([f"no {model_name} in {folder}; write the model first"])
    try:
        model = json.loads(src.read_text(encoding="utf-8"))
    except (ValueError, OSError, RecursionError) as e:
        return fail([f"{src} is not valid JSON: {str(e)[:120]}"])
    msgs = problems(model)
    if msgs:
        return fail(msgs)
    try:
        theme, screens = load(folder, theme_file), load_screens(screen_files(model), folder, link)
    except ValueError as e:
        return fail(str(e).split("\n"))
    page_html, readme, summary = render(model, theme, screens, folder)
    try:
        write(folder, page_html, readme)
    except ValueError as e:
        return fail([str(e)])
    print(f"{tool}: {summary}; wrote {folder / 'index.html'} and {folder / 'README.md'}")
    return 0
