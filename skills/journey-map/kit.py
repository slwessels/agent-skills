"""Shared parts of the diagram skills: project styling, local pictures, model checks, page pieces.
Standard library only, no network. The same file is in each diagram skill, so each folder works alone.

theme.json (all keys optional):
{"name": "Project name shown in the header",
 "logo": "logo.svg",
 "mode": "light" or "dark",
 "dark": {"bg": "#000000"},      (optional: surface colours used only in dark mode)
 "colors": {"bg": "#ffffff", "ink": "#14181f", "muted": "#5a6270", "panel": "#f6f8fa", "line": "#d0d7de",
            "brand": "#0b2545", "accent": "#e8590c", "link": "#1168bd", "person": "#08427b", "system": "#1168bd",
            "container": "#438dd5", "component": "#85bbf0", "external": "#8c8c8c", "store": "#438dd5"},
 "fonts": {"heading": "Inter, system-ui, sans-serif", "body": "Inter, system-ui, sans-serif",
           "files": [{"family": "Inter", "file": "inter.woff2", "weight": "400"}]}}
Logo and font paths are relative to the folder that holds theme.json. They are embedded in the page.
"""
import base64
import datetime
import hashlib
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


def _lum(color):
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def mix(a, b, t):
    """Colour a moved the share t (0 to 1) of the way to colour b."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}" for i in (1, 3, 5))


def readable(color, back, ratio=4.5):
    """The colour, moved towards black or white only as far as it takes to read on this background."""
    end = ink_on(back) if ink_on(back) == "#ffffff" else "#000000"
    for step in range(21):
        c = mix(color, end, step / 20)
        if contrast(c, back) >= ratio:
            return c
    return end


def palette(theme):
    """Every colour a page uses, worked out from the few the theme gives, so that text is always readable."""
    c, dark = theme.get("colors", {}), theme.get("mode") == "dark"
    brand = c.get("brand", "#0b1a45")
    accent = c.get("accent", "#ffb224")
    own = dict(theme.get("dark", {})) if dark else {k: c[k] for k in ("bg", "ink", "muted", "panel", "line") if k in c}
    if dark:
        base = brand if _lum(brand) < 0.2 else mix(brand, "#000000", 0.7)
        bg = own.get("bg", mix(base, "#05070d", 0.72))
        panel = own.get("panel", mix(base, "#0b0f1a", 0.48))
        ink = own.get("ink", "#eef2fb")
        deep = mix(base, "#0b0f1a", 0.22)
    else:
        bg = own.get("bg", "#f5f7fb")
        panel = own.get("panel", "#ffffff" if _lum(bg) > 0.4 else bg)
        ink = own.get("ink", ink_on(panel) if "panel" in own or "bg" in own else "#0b1330")
        deep = brand
    ink = readable(ink, panel, 7)
    muted = readable(own.get("muted", mix(ink, panel, 0.3)), panel)
    line = own.get("line", mix(panel, ink, 0.16))
    link = readable(c.get("link", "#1456c8"), panel)
    deep_ink = ink_on(deep)
    p = {"bg": bg, "panel": panel, "ink": ink, "muted": muted, "line": line, "link": link,
         "brand": brand, "brand-ink": ink_on(brand), "accent": accent, "accent-ink": ink_on(accent),
         "deep": deep, "deep-ink": deep_ink, "deep-card": mix(deep, deep_ink, 0.06),
         "deep-line": mix(deep, deep_ink, 0.22), "deep-muted": mix(deep_ink, deep, 0.25),
         "hl": readable(accent, deep), "edge": readable(mix(ink, panel, 0.4), panel, 3),
         "mark": readable(accent, panel, 3), "bar": mix(deep, link, 0.45),
         "soft": mix(panel, accent, 0.16 if dark else 0.14), "head": deep}
    p["bar-ink"] = ink_on(p["bar"])
    kinds = {"person": c.get("person", "#1b4fb8"), "system": c.get("system", brand),
             "container": c.get("container", mix(brand, "#1168bd", 0.35)),
             "component": c.get("component", mix(panel, accent, 0.18)),
             "external": c.get("external", "#6b7090"), "store": c.get("store", mix(brand, "#0f766e", 0.55))}
    kinds.update(group=kinds["component"], table=kinds["store"])
    for k, v in kinds.items():
        p[k] = v
        p[k + "-ink"] = ink_on(v)
        p[k + "-edge"] = v if contrast(v, panel) >= 2 else p["mark"]
    return p


def css(theme):
    """The page's colour variables and the theme's fonts."""
    p = palette(theme)
    out = theme.get("font_css", "") + ":root{color-scheme:" + theme.get("mode", "light") + ";"
    out += ";".join(f"--{k}:{v}" for k, v in p.items()) + "}"
    if theme.get("body"):
        out += f"body{{font-family:{theme['body']}}}svg text{{font-family:{theme['body']}}}"
    if theme.get("heading"):
        out += f"h1,h2,h3,h4,svg .nm{{font-family:{theme['heading']}}}"
    return out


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
    out = {"name": "", "logo": "", "colors": {}, "heading": "", "body": "", "font_css": "", "mode": "light", "dark": {}}
    path = Path(explicit) if explicit else Path(folder) / "theme.json"
    if not path.is_file():
        if explicit:
            raise ValueError(f"no theme file: {path}")
        return out
    try:
        t = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError, RecursionError) as e:
        raise ValueError(f"{path} is not valid JSON: {str(e)[:120]}")
    if not isinstance(t, dict) or set(t) - {"name", "logo", "colors", "fonts", "mode", "dark"}:
        raise ValueError("theme: the keys are name, logo, colors, fonts, mode, dark")
    root = path.parent
    name = t.get("name", "")
    if not isinstance(name, str) or len(name) > 60:
        raise ValueError("theme: 'name' must be text of at most 60 characters")
    out["name"] = name
    for key in ("colors", "dark"):
        colors = t.get(key, {})
        if not isinstance(colors, dict):
            raise ValueError(f"theme: '{key}' must be an object")
        for k, v in colors.items():
            if k not in COLOR_KEYS or not isinstance(v, str) or not HEX.match(v):
                raise ValueError(f"theme: colour '{k}' must be one of {', '.join(COLOR_KEYS)} written as #rrggbb")
        out[key] = dict(colors)
    mode = t.get("mode", "light")
    if mode not in ("light", "dark"):
        raise ValueError("theme: 'mode' must be light or dark")
    out["mode"] = mode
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


# ---------------------------------------------------------------- model checks and page pieces

ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
SUB_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$")  # a part of a capability, such as 3.2
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


class Check:
    """Collects one message per fault."""

    def __init__(self):
        self.errs = []

    def add(self, where, msg):
        self.errs.append(f"{where}: {msg}")

    def obj(self, d, where, required, optional=(), progress=()):
        if not isinstance(d, dict):
            self.add(where, "must be an object")
            return {}
        for k in d:
            if k in progress:
                self.add(where, f"'{k}' is progress, not reference: move it to progress.json (build-progress skill, --split)")
            elif k not in required and k not in optional:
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

    def screen(self, x, where, optional=()):
        x = self.obj(x, where, ("file", "caption"), optional)
        self.text(x, "file", where, 160)
        self.text(x, "caption", where, 80)
        self.text(x, "step", where, 90)
        self.text(x, "no_step", where, 120)

    def links(self, d, where):
        for i, x in enumerate(self.items(d, "links", where, 6)):
            x = self.obj(x, f"links[{i}]", ("label", "href"))
            self.text(x, "label", f"links[{i}]", 40)
            h = x.get("href", "")
            if not (isinstance(h, str) and (h.startswith("https://") or re.match(r"^[A-Za-z0-9_./#-]+$", h))
                    and not h.startswith("//")):
                self.add(f"links[{i}]", "'href' must be a relative path or start with https://")


PROGRESS_WORDS = re.compile(
    r"\b(not (?:yet )?(?:built|implemented|started)|to be built|TODO|TBD|stand-?ins?|fake[ds]?|legacy|deprecated|"
    r"migrat(?:e|ed|ing|ion) (?:from|to|off)|move[ds]? to \w*script|\d+% (?:built|tested|done|complete)|"
    r"phase \d|work package|unverified|coming soon)\b", re.I)


def leftovers(model):
    """Text in a reference model that reads like progress or history. Warnings only: a person decides."""
    out = []

    def walk(v, where):
        if isinstance(v, dict):
            for k, x in v.items():
                if k not in ("sources", "file", "href", "last_checked"):
                    walk(x, f"{where}.{k}" if where else k)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{where}[{i}]")
        elif isinstance(v, str):
            m = PROGRESS_WORDS.search(v)
            if m:
                out.append(f"{where}: '{m.group(0)}' reads like progress or history: {v[:90]}")
    walk(model, "")
    return out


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


BASE_CSS = """*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:4.2rem}
body{margin:0;font:15px/1.5 Inter,"Segoe UI",system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--ink);overflow-wrap:break-word}
a{color:var(--link)}button{font:inherit;color:inherit}h1,h2,h3,h4{line-height:1.2}
:focus-visible{outline:3px solid var(--mark);outline-offset:2px}
header{background:var(--deep);color:var(--deep-ink);padding:2rem 4vw 1.5rem;border-bottom:4px solid var(--accent)}
header a{color:var(--hl)}header img.logo{height:34px;display:block;margin-bottom:.7rem}
.kicker{color:var(--hl);font-weight:800;letter-spacing:.08em;text-transform:uppercase;font-size:.8rem}
h1{font-size:clamp(1.6rem,3.6vw,2.2rem);margin:.3rem 0 .5rem}header p{max-width:80ch;margin:.3rem 0;color:var(--deep-muted)}
.kpis{display:flex;gap:.8rem;flex-wrap:wrap;margin-top:1.1rem}.kpis:empty{display:none}
.kpis div{background:var(--deep-card);border:1px solid var(--deep-line);border-radius:14px;padding:.6rem 1.1rem;font-size:.82rem;color:var(--deep-muted)}
.kpis b{display:block;font-size:1.7rem;line-height:1.15;color:var(--hl);font-variant-numeric:tabular-nums}
nav.bar{position:sticky;top:0;z-index:5;background:var(--bar);color:var(--bar-ink);padding:.45rem 4vw;display:flex;gap:.4rem;flex-wrap:nowrap;align-items:center;overflow-x:auto}
nav.bar a,nav.bar button{flex:none;background:transparent;color:var(--bar-ink);border:1px solid transparent;border-radius:8px;padding:.4rem .75rem;min-height:40px;display:inline-flex;align-items:center;cursor:pointer;font-weight:600;font-size:.88rem;text-decoration:none;white-space:nowrap}
nav.bar a:hover,nav.bar button:hover{border-color:var(--bar-ink)}
nav.bar [aria-pressed=true],nav.bar [aria-current]{background:var(--accent);color:var(--accent-ink)}
main{padding:1rem 4vw 3rem;max-width:1600px;margin:0 auto}main h2{font-size:1.4rem;margin:1.6rem 0 .7rem}
footer{padding:1rem 4vw 2rem;color:var(--muted);font-size:.85rem}
.table{overflow-x:auto}table{width:100%;border-collapse:collapse;background:var(--panel);border-radius:12px;overflow:hidden}
th,td{padding:.55rem .75rem;border-top:1px solid var(--line);text-align:left;vertical-align:top;font-size:.88rem}
th{background:var(--head);color:var(--hl);border:0;font-size:.74rem;text-transform:uppercase;letter-spacing:.05em}
tr:target td{background:var(--soft)}code{font-size:.85em;overflow-wrap:anywhere}
.chips{display:flex;gap:.3rem;flex-wrap:wrap;align-items:center}.chip{display:inline-block;font-size:.72rem;font-weight:700;border:1px solid var(--line);border-radius:20px;padding:.1rem .55rem;text-decoration:none;color:var(--ink);background:var(--panel)}
a.chip{color:var(--link)}a.chip:hover{border-color:var(--link)}
.t-passed{background:#b2f2bb;color:#0b2b12;border-color:#b2f2bb}.t-failed{background:#ffc9d6;color:#4a0716;border-color:#ffc9d6}.t-written{background:var(--soft)}
.t-planned{border-style:dashed}.t-none{border:1px dashed #d1214f;color:var(--ink)}
.shot{all:unset;box-sizing:border-box;display:block;cursor:zoom-in;width:100%;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--bg);color:var(--ink)}
.shot:hover{border-color:var(--link);box-shadow:0 0 0 2px var(--link)}.shot:focus-visible{outline:3px solid var(--mark)}
.shot img{display:block;width:100%;aspect-ratio:16/10;object-fit:cover;object-position:top}.shot span{display:block;font-size:.74rem;padding:.25rem .5rem;line-height:1.3}
#lb{position:fixed;inset:0;z-index:50;background:rgba(3,5,14,.92);display:flex;flex-direction:column;padding:10px;gap:8px}#lb[hidden]{display:none}
#lb .lbbar{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap;color:#fff;max-width:1200px;width:100%;margin:0 auto}
#lb .lbt{flex:1 1 100%;font-size:.9rem}#lb button{background:#fff;color:#0b1330;border:0;border-radius:8px;padding:.4rem .9rem;min-height:40px;font-weight:700;cursor:pointer}
#lb button:disabled{opacity:.4;cursor:default}#lbx{margin-left:auto}
#lb .lbs{flex:1;overflow:auto;max-width:1200px;width:100%;margin:0 auto}#lb img{display:block;max-width:100%;margin:0 auto;border-radius:8px}
body.lbopen{overflow:hidden}
nav.maps{position:sticky;top:0;z-index:6;background:var(--deep);color:var(--deep-ink);padding:.3rem 4vw;display:flex;gap:.3rem;overflow-x:auto;border-bottom:1px solid var(--deep-line)}
nav.maps a,nav.maps span{flex:none;display:inline-flex;align-items:center;min-height:40px;padding:.3rem .7rem;border-radius:8px;border:1px solid var(--deep-line);color:var(--deep-ink);font-weight:700;font-size:.84rem;text-decoration:none;white-space:nowrap}
nav.maps a:hover{border-color:var(--hl)}nav.maps [aria-current]{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.mapped nav.bar{top:49px}html.mapped{scroll-padding-top:7.4rem}
@media(max-width:640px){nav.maps{padding:.3rem 2vw;gap:.2rem}nav.maps a,nav.maps span{padding:.3rem .45rem;font-size:.76rem}.table table{min-width:540px}header{padding:1.3rem 4vw 1.1rem}.kpis div{padding:.4rem .7rem}.kpis b{font-size:1.25rem}main{padding:.7rem 3vw 2rem}th,td{padding:.45rem .5rem}}
"""

# Click a picture to see it whole; Previous and Next (or the arrow keys) walk the pictures of its group.
VIEWER = """<div id="lb" hidden role="dialog" aria-modal="true" aria-label="Screenshot"><div class="lbbar"><span class="lbt" id="lbt" aria-live="polite"></span>
<button type="button" id="lbp">&#8592; Previous</button><button type="button" id="lbn">Next &#8594;</button><button type="button" id="lbx">Close</button></div>
<div class="lbs" id="lbs"><img id="lbi" alt=""></div></div>
<script>
(function(){
"use strict";
var lb=document.getElementById("lb"),img=document.getElementById("lbi"),set=[],at=0,opener=null;
var P=JSON.parse(document.getElementById("pictures").textContent);
window.diagramPictures=P;
function fill(root){Array.prototype.forEach.call(root.querySelectorAll("img[data-f]"),function(i){if(!i.getAttribute("src"))i.src=P[i.getAttribute("data-f")]})}
window.diagramFill=fill;fill(document);
function show(i){at=Math.max(0,Math.min(set.length-1,i));var b=set[at];img.src=P[b.querySelector("img").getAttribute("data-f")];img.alt=b.getAttribute("data-c");
 document.getElementById("lbt").textContent=b.getAttribute("data-c")+"  ("+(at+1)+" of "+set.length+")";
 document.getElementById("lbp").disabled=at===0;document.getElementById("lbn").disabled=at===set.length-1;document.getElementById("lbs").scrollTop=0}
function shut(){if(lb.hidden)return;lb.hidden=true;document.body.classList.remove("lbopen");if(opener&&opener.isConnected)opener.focus()}
document.addEventListener("click",function(ev){var b=ev.target.closest&&ev.target.closest(".shot");if(!b)return;ev.preventDefault();opener=b;
 var g=b.getAttribute("data-g");set=Array.prototype.filter.call(document.querySelectorAll(".shot"),function(x){return x.getAttribute("data-g")===g});
 lb.hidden=false;document.body.classList.add("lbopen");show(set.indexOf(b));document.getElementById("lbx").focus()});
document.getElementById("lbx").addEventListener("click",shut);
document.getElementById("lbp").addEventListener("click",function(){show(at-1)});
document.getElementById("lbn").addEventListener("click",function(){show(at+1)});
lb.addEventListener("click",function(ev){if(ev.target===lb||ev.target.id==="lbs")shut()});
window.addEventListener("hashchange",shut);
document.addEventListener("keydown",function(ev){if(lb.hidden)return;
 if(ev.key==="Escape"){ev.preventDefault();ev.stopImmediatePropagation();shut()}
 else if(ev.key==="ArrowLeft")show(at-1);else if(ev.key==="ArrowRight")show(at+1);
 else if(ev.key==="Tab"){var f=Array.prototype.filter.call(lb.querySelectorAll("button"),function(b){return !b.disabled}),i=f.indexOf(document.activeElement);
  ev.preventDefault();f[(i+(ev.shiftKey?f.length-1:1))%f.length].focus()}},true);
})();
</script>"""


def shot(screens, x, group, caption=None):
    """A thumbnail. Its picture is filled in from the page's one copy, so a reused screen is embedded once."""
    c = esc(caption or x["caption"])
    return (f'<button type="button" class="shot" data-g="{esc(group)}" data-c="{c}">'
            f'<img data-f="{esc(x["file"])}" alt="{c}"><span>{c}</span></button>')


def embed(obj):
    """JSON that is safe inside a script element."""
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")


# ---------------------------------------------------------------- the four maps and how they reach each other

MAPS = (("architecture", "Architecture", "architecture.json"), ("capabilities", "Capabilities", "capability-map.json"),
        ("journeys", "Journeys", "journey-map.json"), ("progress", "Build progress", "progress.json"))
# The anchors each page has: a link to another map keeps your place when both pages have that kind of anchor.
ANCHORS = {"capabilities": ("cap-", "part-"), "journeys": ("s-",), "progress": ("cap-", "part-", "s-")}


def add_maps(trace, folder):
    """The trace with trace["maps"]: where each map is. Per map, the first of <docs>/maps.json, the trace
    file and a sibling folder that holds that map's model. `null` in maps.json leaves a map out."""
    docs = Path(folder).resolve().parent
    named, f = {}, docs / "maps.json"
    if f.is_file():
        try:
            named = json.loads(f.read_text(encoding="utf-8"))
            assert isinstance(named, dict) and set(named) <= {k for k, _, _ in MAPS}
            assert all(v is None or safe_href(v) for v in named.values())
        except (ValueError, OSError, RecursionError, AssertionError):
            raise ValueError(f"{f} takes architecture, capabilities, journeys and progress, each a relative "
                             "path, an https address or null")
    maps = {}
    for key, _, model in MAPS:
        href = named[key] if key in named else trace["pages"].get(key) or (
            f"../{key}/index.html" if (docs / key / model).is_file() else None)
        if href:
            maps[key] = href
    pages = {k: v for k, v in {**trace["pages"], **maps}.items() if named.get(k, "") is not None}
    return dict(trace, maps=maps, pages=pages)


def new_tab(href):
    """A published page sits in a frame, so an https link has to open its own tab."""
    return ' target="_blank" rel="noopener"' if href.startswith("https://") else ""


def map_bar(here, maps):
    """The switcher at the top of every map, or nothing when this is the only one."""
    if not any(k != here and maps.get(k) for k, _, _ in MAPS):
        return ""
    out = []
    for key, label, _ in MAPS:
        if key == here:
            out.append(f'<span aria-current="page">{label}</span>')
        elif maps.get(key):
            href = maps[key].split("#")[0]
            keep = "|".join(a for a in ANCHORS.get(key, ()) if a in ANCHORS.get(here, ()))
            data = f' data-keep="{keep}" data-base="{esc(href)}"' if keep else ""
            out.append(f'<a href="{esc(href)}"{new_tab(href)}{data}>{label}</a>')
    return '<nav class="maps" aria-label="Maps">' + "".join(out) + "</nav>"


# Keep your place: from a capability or a journey step, the same one on the page you switch to.
KEEP = """<script>
(function(){"use strict";
function keep(ev){var a=ev.target.closest&&ev.target.closest("nav.maps a[data-keep]");if(!a)return;var h=location.hash.slice(1);
 a.setAttribute("href",a.getAttribute("data-base")+(new RegExp("^("+a.getAttribute("data-keep")+")").test(h)?"#"+h:""))}
["click","auxclick","contextmenu"].forEach(function(t){document.addEventListener(t,keep,true)});
})();
</script>"""


def extra_links(model, maps):
    """The model's own header links, less any that only repeat the switcher."""
    mine = {h.split("#")[0] for h in maps.values()}
    links = [(x["label"], x["href"]) for x in model.get("links", []) if x["href"].split("#")[0] not in mine]
    if not links:
        return ""
    return "<p>" + " &middot; ".join(f'<a href="{esc(h)}"{new_tab(h)}>{esc(t)}</a>' for t, h in links) + "</p>"


# ---------------------------------------------------------------- screens: capability map <-> journey map

def _picture(folder, rel):
    try:
        return hashlib.sha256(asset(folder, rel, IMAGES, 2 * 1024 * 1024).read_bytes()).hexdigest()
    except (ValueError, OSError, TypeError):
        return None


def screen_links(folder, name, model):
    """The screens of the capability map and of the journey map, held to each other. A capability screen names
    the journey step that shows the same picture, and every picture on a journey is shown by a capability.
    Returns (faults, links, notes). links is None when the other map is not there to check against."""
    folder = Path(folder).resolve()
    from_caps = name == "capability-map.json"
    other = folder.parent / ("journeys/journey-map.json" if from_caps else "capabilities/capability-map.json")
    if not other.is_file():
        return [], None, [f"no {other.name} beside this map, so its screens are not linked or checked"]
    try:
        theirs = json.loads(other.read_text(encoding="utf-8"))
        cap, cap_dir, journeys, journey_dir = ((model, folder, theirs, other.parent) if from_caps
                                               else (theirs, other.parent, model, folder))
        faults, notes, steps = [], [], {}
        for j in journeys["journeys"]:
            for phase in j["phases"]:
                for s in phase["steps"]:
                    key, pictures = f'{j["id"]}.{s["id"]}', {}
                    for x in s.get("screens", []):
                        pic = _picture(journey_dir, x["file"])
                        if pic is None:
                            faults.append(f"journey step '{key}': picture '{x['file']}' cannot be read")
                        else:
                            pictures[pic] = x["file"]
                    steps[key] = (s["name"], pictures)
        owners = []
        for layer in cap["layers"]:
            for c in layer["capabilities"]:
                owners += [("cap-" + c["id"], c["name"], x) for x in c.get("screens", [])]
                for p in c["parts"]:
                    owners += [("part-" + p["id"], f'{p["id"]} {p["name"]}', x) for x in p.get("screens", [])]
        shown = {}
        for at, owner, x in owners:
            pic, label = _picture(cap_dir, x["file"]), f"capability screen '{x['file']}' on '{owner}'"
            step = x.get("step")
            if pic is None:
                faults.append(f"{label}: the picture cannot be read")
            elif step:
                if step not in steps:
                    faults.append(f"{label}: journey step '{step}' does not exist")
                elif pic not in steps[step][1]:
                    faults.append(f"{label}: journey step '{step}' does not show this picture")
                else:
                    shown.setdefault(pic, []).append((anchor(at), owner))
            elif x.get("no_step"):
                notes.append(f"{label} is on no journey: {x['no_step']}")
            else:
                faults.append(f"{label}: names no journey step ('step', or 'no_step' saying why it is on none)")
        for key, (_, pictures) in steps.items():
            for pic, file in pictures.items():
                if pic not in shown:
                    faults.append(f"journey step '{key}' screen '{file}': no capability shows it; add it to its "
                                  f"part with \"step\": \"{key}\"")
    except (KeyError, TypeError, AttributeError, ValueError, OSError, RecursionError):
        return [f"{other}: cannot read it to check the screen links; fix that map first"], None, []
    return faults, {"steps": {k: v[0] for k, v in steps.items()}, "shown": shown, "picture": _picture}, notes


def page(title, theme, header, nav, body, foot, css_extra, screens, script="", here="", maps=None):
    """A whole self-contained page. `header`, `nav`, `body`, `foot`, `script` are trusted HTML built with esc()."""
    logo = f'<img class="logo" src="{theme["logo"]}" alt="">' if theme.get("logo") else ""
    bar = f'<nav class="bar" id="bar" aria-label="Sections">{nav}</nav>' if nav is not None else ""
    switch = map_bar(here, maps or {})
    mapped = ' class="mapped"' if switch else ""
    return (f'<!doctype html><html lang="en"{mapped}><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{esc(title)}</title><style>{css(theme)}{BASE_CSS}{css_extra}'
            f'</style></head><body{mapped}>{switch}<header>{logo}{header}</header>{bar}<main>{body}</main>'
            f'<footer>{foot}</footer><script type="application/json" id="pictures">{embed(screens)}</script>'
            f'{VIEWER}{KEEP if switch else ""}{script}</body></html>\n')


# ---------------------------------------------------------------- traceability (trace.json from the traceability skill)

STATES = {"passed": "Passed", "failed": "Failed", "written": "Test written", "planned": "Test planned", "none": "No test"}


def load_trace(path):
    """The resolved traceability file, or an empty one when no path is given. Raises ValueError."""
    empty = {"pages": {}, "capabilities": {}, "requirements": {}, "steps": {}, "tests": []}
    if not path:
        return empty
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"no trace file: {p}; run the traceability check first")
    try:
        t = json.loads(p.read_text(encoding="utf-8"))
        assert isinstance(t, dict) and all(isinstance(t.get(k), type(v)) for k, v in empty.items())
        for href in t["pages"].values():
            assert safe_href(href)
    except (ValueError, OSError, RecursionError, AssertionError, AttributeError):
        raise ValueError(f"{p} is not a trace.json written by the traceability check")
    return t


def safe_href(h):
    return isinstance(h, str) and (h.startswith("https://") or bool(re.match(r"^[A-Za-z0-9_./#-]+$", h))
                                   and not h.startswith("//"))


def anchor(name):
    """An id for a link: some hosts only pass letters, digits and hyphens after the '#'."""
    return re.sub(r"[^A-Za-z0-9-]", "-", str(name))


def page_link(trace, page_key, anchor_name, label, cls="chip"):
    """A link into another map, or plain text when the registry gives no address for that map."""
    href = trace["pages"].get(page_key)
    if not href:
        return f'<span class="{cls}">{esc(label)}</span>'
    mark = quote(anchor_name, safe=".-_:") if page_key == "architecture" else anchor(anchor_name)
    return (f'<a class="{cls}" href="{esc(href.split("#")[0])}#{mark}"{new_tab(href)}>'
            f'{esc(label)}</a>')


def state_chip(state):
    return f'<span class="chip t-{state if state in STATES else "none"}">{STATES.get(state, "No test")}</span>'


def write(folder, page_html, readme):
    """Both files, or neither: the text is encoded before any file is opened."""
    try:
        data = [("index.html", page_html.encode("utf-8")), ("README.md", readme.encode("utf-8"))]
    except UnicodeEncodeError:
        raise ValueError("the model or theme holds a character that cannot be written (a lone surrogate)")
    for name, raw in data:
        (Path(folder) / name).write_bytes(raw)


def options(argv):
    """<docs folder> [--theme file] [--trace file] [--link-screens] as (folder, theme, trace, link), else None."""
    args, opt, link = list(argv), {"--theme": None, "--trace": None}, False
    if "--link-screens" in args:
        args.remove("--link-screens")
        link = True
    for flag in opt:
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                return None
            opt[flag] = args[i + 1]
            del args[i:i + 2]
    if len(args) != 1 or args[0].startswith("--"):
        return None
    return Path(args[0]), opt["--theme"], opt["--trace"], link


def run(argv, model_name, problems, render, screen_files):
    """Command line shared by the page generators."""
    tool = Path(sys.argv[0]).stem

    def fail(msgs):
        for m in msgs:
            print(f"{tool}: {m}", file=sys.stderr)
        return 1
    usage = (f"usage: python3 {tool}.py <docs folder> [--theme theme.json] [--trace trace.json] [--link-screens] "
             "[--check]")
    check_only = "--check" in argv
    got = options([a for a in argv if a != "--check"])
    if not got:
        return fail([usage])
    folder, theme_file, trace_file, link = got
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
    faults, links, notes = screen_links(folder, model_name, model)
    if faults:
        return fail(faults)
    for note in notes if screen_files(model) else []:
        print(f"{tool}: check {note}", file=sys.stderr)
    if check_only:
        print(f"{tool}: the model is sound{' and its screen links hold' if links else ''}; nothing written")
        return 0
    try:
        theme, screens = load(folder, theme_file), load_screens(screen_files(model), folder, link)
        trace = dict(add_maps(load_trace(trace_file), folder), screens=links)
    except ValueError as e:
        return fail(str(e).split("\n"))
    page_html, readme, summary = render(model, theme, screens, folder, trace)
    try:
        write(folder, page_html, readme)
    except ValueError as e:
        return fail([str(e)])
    for line in leftovers(model):
        print(f"{tool}: check {line}", file=sys.stderr)
    print(f"{tool}: {summary}; wrote {folder / 'index.html'} and {folder / 'README.md'}")
    return 0
