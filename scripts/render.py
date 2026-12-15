#!/usr/bin/env python3
"""Render every card of the profile as animated SVGs that build themselves out of squares.

Reads profile.toml, data/stats.json and data/portrait.json; writes dist/*.svg and README.md.
Standard library only, so it runs on a bare GitHub Actions runner.
"""
import datetime as dt
import hashlib
import html
import json
import math
import random
import textwrap
import tomllib
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
W = 860
CW = 0.6  # JetBrains Mono advance width, in em
CYCLE = 12  # seconds: build, hold, clear, build again

THEMES = {
    "dark": {
        "card": "#0a0c10", "stroke": "#1f242c", "tile": "#0f1318", "text": "#e6edf3", "soft": "#c9d1d9",
        "dim": "#7d8590", "faint": "#2a3038", "grid": "#12161b", "ghost": "#0e1116", "red": "#ff3b47", "red2": "#d01b28",
        "ramp": ["#161b22", "#4a0b11", "#8a121c", "#d01b28", "#ff3b47"],
        "portrait": ["#3a080d", "#5e0c14", "#8c121d", "#c01a27", "#f02a37", "#ff6b75"],
        "langs": ["#ff3b47", "#e6edf3", "#ff8a92", "#a3121c", "#5e0c14", "#3d444d"],
        "scan": "#ffffff", "scan_op": 0.16,
    },
    "light": {
        "card": "#ffffff", "stroke": "#d0d7de", "tile": "#f6f8fa", "text": "#1f2328", "soft": "#3b434b",
        "dim": "#656d76", "faint": "#d8dee4", "grid": "#f0f2f4", "ghost": "#f5f6f8", "red": "#cf222e", "red2": "#a40e26",
        "ramp": ["#ebedf0", "#ffc2c6", "#ff7a84", "#e5303c", "#a40e19"],
        "portrait": ["#7a0a12", "#a8101c", "#d42734", "#ee5a64", "#f8949b", "#fdc9cd"],
        "langs": ["#cf222e", "#1f2328", "#ff8a92", "#82071e", "#ffc2c6", "#afb8c1"],
        "scan": "#000000", "scan_op": 0.08,
    },
}

GLYPHS = {  # 5x7 pixel font
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", ".#.#.", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", ".#.#.", "..#..", ".#.#.", ".#.#.", "#...#"],
    "Y": ["#...#", ".#.#.", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}


def esc(s):
    return html.escape(str(s), quote=True)


def tw(s, size):
    return len(s) * size * CW


def luminance(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


FONTS = {w: (ROOT / "fonts" / f"jbm-{w}.woff2.b64").read_text().strip() for w in (400, 800)}
ICONS = json.loads((ROOT / "scripts" / "icons.json").read_text())


class Doc:
    """One SVG card. Squares get class p (pop), text gets class f (fade)."""

    def __init__(self, w, h, theme, title, card=True):
        self.w, self.h, self.T, self.title = w, h, THEMES[theme], title
        self.parts, self.defs, self.css, self.delays = [], [], [], set()
        if card:
            self.add(f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{self.T["card"]}" '
                     f'stroke="{self.T["stroke"]}"/>')

    def add(self, s):
        self.parts.append(s)

    def d(self, sec):
        q = max(0, round(sec / 0.05))
        self.delays.add(q)
        return f"d{q}"

    def sq(self, x, y, s, fill, delay, rx=None, extra=""):
        rx = round(s * 0.18, 2) if rx is None else rx
        return (f'<rect class="p {self.d(delay)}" x="{x:.1f}" y="{y:.1f}" width="{s:.1f}" height="{s:.1f}" '
                f'rx="{rx}" fill="{fill}"{extra}/>')

    def text(self, x, y, s, size=13, fill=None, bold=False, anchor=None, delay=None, extra=""):
        cls = "t" + (" b" if bold else "") + (f" f {self.d(delay)}" if delay is not None else "")
        a = f' text-anchor="{anchor}"' if anchor else ""
        return (f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" font-size="{size}" '
                f'fill="{fill or self.T["text"]}"{a}{extra}>{esc(s)}</text>')

    def header(self, y, label, cmd=None):
        T = self.T
        self.add(f'<rect x="24" y="{y - 10}" width="10" height="10" rx="2" fill="{T["red"]}"/>')
        self.add(self.text(42, y, label, 15, bold=True))
        if cmd:
            self.add(self.text(42 + tw(label, 15) + 12, y, cmd, 12.5, fill=T["dim"]))

    def render(self):
        T = self.T
        delays = "".join(f".d{q}{{animation-delay:{q * 0.05:.2f}s}}" for q in sorted(self.delays))
        style = (
            f"@font-face{{font-family:JBM;font-weight:400;src:url(data:font/woff2;base64,{FONTS[400]}) format('woff2')}}"
            f"@font-face{{font-family:JBM;font-weight:800;src:url(data:font/woff2;base64,{FONTS[800]}) format('woff2')}}"
            ".t{font-family:JBM,ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace;font-weight:400}"
            ".b{font-weight:800}"
            f".p{{transform-box:fill-box;transform-origin:center;animation:pop {CYCLE}s cubic-bezier(.2,.9,.25,1.2) infinite both}}"
            f".f{{animation:fade {CYCLE}s ease infinite both}}"
            "@keyframes pop{0%{opacity:0;transform:scale(.2)}3.5%{opacity:1;transform:scale(1)}"
            "80%{opacity:1;transform:scale(1)}84%,100%{opacity:0;transform:scale(.2)}}"
            "@keyframes fade{0%{opacity:0}4%{opacity:1}80%{opacity:1}84%,100%{opacity:0}}"
            ".blink{animation:blink 1.1s steps(1) infinite}@keyframes blink{50%{opacity:0}}"
            + "".join(self.css) + delays +
            "@media (prefers-reduced-motion:reduce){.p,.f,.blink,.scan,.grow,.pulse{animation:none!important}"
            ".scan{opacity:0}}"
        )
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(self.title)}">'
                f"<title>{esc(self.title)}</title><style>{style}</style>{defs}{''.join(self.parts)}</svg>")


# ---------------------------------------------------------------- sections

def hero(theme, cfg, portrait):
    h = cfg["hero"]
    doc = Doc(W, 280, theme, f"{h['name']}: {h['tagline']}")
    T = doc.T
    rng = random.Random("hero")

    # portrait, built from data/portrait.json
    px, py, box = 20, 20, 240
    doc.add(f'<rect x="{px}" y="{py}" width="{box}" height="{box}" rx="8" fill="{T["tile"]}" stroke="{T["stroke"]}"/>')
    if portrait:
        n = portrait["size"]
        cell = box / n
        s = cell * 0.82
        doc.defs.append(f'<pattern id="pg" x="{px}" y="{py}" width="{cell}" height="{cell}" patternUnits="userSpaceOnUse">'
                        f'<rect width="{s:.2f}" height="{s:.2f}" rx=".8" fill="{T["grid"]}"/></pattern>')
        doc.add(f'<rect x="{px + 4}" y="{py + 4}" width="{box - 8}" height="{box - 8}" fill="url(#pg)"/>')
        for x, y, lv in portrait["cells"]:
            doc.add(doc.sq(px + x * cell, py + y * cell, s, T["portrait"][lv], rng.uniform(0, 1.6), rx=0.9))
    else:  # no photo yet: initials in squares
        initials = "".join(w[0] for w in cfg.get("full_name", h["name"]).split()[:2]).upper() or h["name"][:2]
        cell = 16
        gw = len(initials) * 6 - 1
        ox, oy = px + (box - gw * cell) / 2, py + (box - 7 * cell) / 2
        for i, ch in enumerate(initials):
            for r, row in enumerate(GLYPHS.get(ch, GLYPHS[" "])):
                for c, bit in enumerate(row):
                    if bit == "#":
                        doc.add(doc.sq(ox + (i * 6 + c) * cell, oy + r * cell, cell - 3, T["red"], rng.uniform(0, 1.4)))

    # name in squares
    name = h["name"].upper()
    cols = len(name) * 6 - 1
    nx, ny = 290, 30
    cell = min(23.0, (W - nx - 24) / cols)
    s = cell * 0.86
    doc.defs.append(f'<pattern id="ng" x="{nx}" y="{ny}" width="{cell}" height="{cell}" patternUnits="userSpaceOnUse">'
                    f'<rect width="{s:.2f}" height="{s:.2f}" rx="2" fill="{T["ghost"]}"/></pattern>')
    doc.add(f'<rect x="{nx}" y="{ny}" width="{cols * cell:.1f}" height="{7 * cell:.1f}" fill="url(#ng)"/>')
    for i, ch in enumerate(name):
        for r, row in enumerate(GLYPHS.get(ch, GLYPHS[" "])):
            for c, bit in enumerate(row):
                if bit != "#":
                    continue
                col = i * 6 + c
                fill = T["red"] if rng.random() < 0.78 else T["red2"]
                doc.add(doc.sq(nx + col * cell, ny + r * cell, s, fill, col / cols * 1.3 + rng.uniform(0, 0.25), rx=2.5))

    ty = ny + 7 * cell + 36
    doc.add(doc.text(nx, ty, h["tagline"], 15, bold=True, delay=1.3))
    doc.add(f'<rect class="blink" x="{nx + tw(h["tagline"], 15) + 6:.1f}" y="{ty - 13}" width="9" height="16" fill="{T["red"]}"/>')
    mx = nx
    for i, m in enumerate(h.get("meta", [])):
        doc.add(f'<rect class="p {doc.d(1.5 + i * 0.12)}" x="{mx:.1f}" y="{ty + 19}" width="7" height="7" rx="1.5" fill="{T["red"]}"/>')
        doc.add(doc.text(mx + 13, ty + 26, m, 12, fill=T["dim"], delay=1.5 + i * 0.12))
        mx += 13 + tw(m, 12) + 22
    return doc


def rel_date(s, today):
    parts = [int(p) for p in str(s).split("-")]
    if len(parts) == 1:
        return str(parts[0])
    if len(parts) == 2:
        return dt.date(parts[0], parts[1], 1).strftime("%b %Y")
    d = dt.date(*parts)
    age = (today - d).days
    if age <= 0:
        return "today"
    if age == 1:
        return "yesterday"
    if age < 7:
        return "this week"
    if age < 14:
        return "last week"
    return d.strftime("%b %Y")


def about(theme, cfg, today):
    rows = cfg["about"]
    step, y0 = 30, 74
    hgt = y0 + step * (len(rows) - 1) + 30
    doc = Doc(W, hgt, theme, "about: " + "; ".join(r["msg"] for r in rows))
    T = doc.T
    doc.header(34, "about", "git log --graph")
    gx = 34
    top, bottom = y0 - 4, y0 + step * (len(rows) - 1) - 4
    doc.css.append(".grow{transform-box:fill-box;transform-origin:top;"
                   f"animation:grow {CYCLE}s cubic-bezier(.3,.7,.3,1) infinite both}}"
                   "@keyframes grow{0%{transform:scaleY(0)}14%{transform:scaleY(1)}80%{transform:scaleY(1)}"
                   "84%,100%{transform:scaleY(0)}}")
    doc.add(f'<rect class="grow" x="{gx - 1}" y="{top}" width="2.5" height="{bottom - top}" fill="{T["red"]}"/>')
    for i, r in enumerate(rows):
        y = y0 + i * step
        delay = 0.15 + i * 0.2
        sha = hashlib.sha1(r["msg"].encode()).hexdigest()[:7]
        if i == 0:
            doc.add(f'<rect class="p {doc.d(delay)}" x="{gx - 5.5}" y="{y - 9.5}" width="11" height="11" rx="2.5" '
                    f'fill="{T["card"]}" stroke="{T["red"]}" stroke-width="2"/>')
        else:
            doc.add(doc.sq(gx - 5, y - 9, 10, T["red"], delay, rx=2))
        x = 58
        doc.add(doc.text(x, y, sha, 12.5, fill=T["dim"], delay=delay))
        x += tw(sha, 12.5) + 10
        if i == 0:
            ref = "(HEAD -> main)"
            doc.add(doc.text(x, y, ref, 12.5, fill=T["red"], bold=True, delay=delay))
            x += tw(ref, 12.5) + 10
        doc.add(doc.text(x, y, r["msg"], 13, bold=True, delay=delay + 0.05))
        doc.add(doc.text(W - 24, y, rel_date(r["date"], today), 11, fill=T["dim"], anchor="end", delay=delay + 0.1))
    return doc


def icon(doc, key, x, y, size, bg):
    ic = ICONS[key]
    color = ic["color"]
    if color and contrast(color, bg) < 1.5:
        color = doc.T["text"]
    body = f'<g fill="{color}">{ic["body"]}</g>' if color else ic["body"]
    return f'<svg x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" viewBox="{ic["vb"]}">{body}</svg>'


def stack(theme, cfg):
    items = cfg["stack"]
    cols = 8
    rows = math.ceil(len(items) / cols)
    tile_w, tile_h, gap = (W - 48 - (cols - 1) * 10) / cols, 80, 10
    hgt = 58 + rows * (tile_h + gap) + 14
    doc = Doc(W, hgt, theme, "stack: " + ", ".join(i[0] for i in items))
    T = doc.T
    doc.header(34, "stack", f"ls ~/stack | wc -l   {len(items)}")
    for k, (label, key) in enumerate(items):
        r, c = divmod(k, cols)
        x, y = 24 + c * (tile_w + gap), 56 + r * (tile_h + gap)
        delay = 0.1 + k * 0.08
        size = 30
        label_size = 11.5 if tw(label, 11.5) < tile_w - 10 else 10
        doc.add(f'<g class="p {doc.d(delay)}">'
                f'<rect x="{x:.1f}" y="{y}" width="{tile_w:.1f}" height="{tile_h}" rx="8" fill="{T["tile"]}" stroke="{T["stroke"]}"/>'
                + icon(doc, key, x + (tile_w - size) / 2, y + 13, size, T["tile"])
                + doc.text(x + tile_w / 2, y + 64, label, label_size, bold=True, anchor="middle")
                + "</g>")
    return doc


def fmt(n):
    return f"{n:,}"


def stats_card(theme, stats):
    t = stats["totals"]
    names = [("commits", t["commits"]), ("PRs", t["prs"]), ("issues", t["issues"]),
             ("stars", t["stars"]), ("repos", t["repos"])]
    langs = stats["languages"]
    doc = Doc(W, 292, theme, "stats: " + ", ".join(f"{v} {k}" for k, v in names)
              + "; languages: " + ", ".join(f"{l['name']} {l['pct']}%" for l in langs))
    T = doc.T
    doc.header(34, "stats", "gh api graphql")

    # bars, one slab per step
    bw, base, slab = 50, 250, 9
    gap = (406 - 5 * bw) / 4
    top = max(1, max(v for _, v in names))
    for i, (label, v) in enumerate(names):
        x = 24 + i * (bw + gap)
        n = 0 if v <= 0 else max(1, round(16 * math.sqrt(v / top)))
        for j in range(max(n, 1)):
            y = base - (j + 1) * slab
            fill = T["faint"] if n == 0 else (T["ramp"][3] if j < n * 0.45 else T["red"])
            doc.add(f'<rect class="p {doc.d(0.1 + i * 0.12 + j * 0.05)}" x="{x}" y="{y}" width="{bw}" '
                    f'height="{slab - 2}" rx="1.5" fill="{fill}"/>')
        doc.add(doc.text(x + bw / 2, base - max(n, 1) * slab - 8, fmt(v), 13, bold=True, anchor="middle",
                         delay=0.3 + i * 0.12 + n * 0.05))
        doc.add(doc.text(x + bw / 2, base + 20, label, 11.5, fill=T["dim"], anchor="middle"))

    # languages, 10x10 squares = 100%
    lx, ly = 470, 64
    doc.add(f'<rect x="{lx}" y="{ly - 8}" width="8" height="8" rx="1.5" fill="{T["red"]}"/>')
    doc.add(doc.text(lx + 14, ly, "languages", 12.5, bold=True))
    raw = [l["pct"] for l in langs]
    counts = [int(p) for p in raw]
    for idx in sorted(range(len(raw)), key=lambda i: -(raw[i] - int(raw[i])))[: max(0, 100 - sum(counts))]:
        counts[idx] += 1
    cells = [i for i, c in enumerate(counts) for _ in range(c)][:100]
    cells += [-1] * (100 - len(cells))
    rng = random.Random("langs")
    gs, gy = 14, ly + 16
    for k, li in enumerate(cells):
        r, c = divmod(k, 10)
        fill = T["faint"] if li < 0 else T["langs"][min(li, len(T["langs"]) - 1)]
        doc.add(doc.sq(lx + c * gs, gy + r * gs, gs - 2.5, fill, 0.4 + (c + r) * 0.06 + rng.uniform(0, 0.25), rx=2))
    for i, l in enumerate(langs):
        y = gy + 10 + i * 22
        doc.add(f'<rect class="p {doc.d(0.8 + i * 0.1)}" x="640" y="{y - 9}" width="10" height="10" rx="2" '
                f'fill="{T["langs"][min(i, len(T["langs"]) - 1)]}"/>')
        doc.add(doc.text(658, y, l["name"], 12, bold=True, delay=0.8 + i * 0.1))
        doc.add(doc.text(W - 24, y, f"{l['pct']:.1f}%", 11.5, fill=T["dim"], anchor="end", delay=0.8 + i * 0.1))
    if not langs:
        doc.add(doc.text(640, gy + 10, "no public code yet", 12, fill=T["dim"]))
    return doc


def span(st):
    if not st or not st.get("start"):
        return "none yet"
    a = dt.date.fromisoformat(st["start"])
    b = dt.date.fromisoformat(st["end"])
    return f"{a:%b} {a.day} - {b:%b} {b.day}"


def streak(theme, stats):
    weeks = stats["weeks"]
    cell, x0, y0 = 11, 58, 78
    gw = len(weeks) * cell
    doc = Doc(W, 178, theme, f"streak: {stats['contributions']} contributions in the last year, "
                             f"current streak {stats['current_streak']['days']} days, "
                             f"longest {stats['longest_streak']['days']} days")
    T = doc.T
    doc.header(34, "streak", "contributions, last 12 months")
    for r, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        doc.add(doc.text(24, y0 + r * cell + 8, lab, 9.5, fill=T["dim"]))
    last_m, last_c = None, -9
    rng = random.Random("streak")
    for c, wk in enumerate(weeks):
        first = dt.date.fromisoformat(wk[0]["d"])
        if first.month != last_m and c - last_c >= 3 and (first.day <= 7 or c == 0):
            if c > 0 or first.day <= 7:
                doc.add(doc.text(x0 + c * cell, y0 - 8, first.strftime("%b"), 9.5, fill=T["dim"]))
                last_c = c
            last_m = first.month
        for day in wk:
            r = (dt.date.fromisoformat(day["d"]).weekday() + 1) % 7  # Sunday first, like GitHub
            fill = T["ramp"][day["l"]]
            doc.add(doc.sq(x0 + c * cell, y0 + r * cell, cell - 2, fill, c / len(weeks) * 1.5 + rng.uniform(0, 0.12), rx=1.8))
    # bright band that sweeps across while the grid holds
    doc.css.append(f".scan{{animation:scan {CYCLE}s linear infinite both;animation-delay:2.2s}}"
                   "@keyframes scan{0%{opacity:0;transform:translateX(0)}2%{opacity:1}"
                   f"46%{{opacity:1;transform:translateX({gw - 3 * cell}px)}}48%,100%{{opacity:0;transform:translateX({gw - 3 * cell}px)}}}}")
    doc.add(f'<rect class="scan" x="{x0 - 1}" y="{y0 - 1}" width="{3 * cell}" height="{7 * cell}" rx="3" '
            f'fill="{T["scan"]}" fill-opacity="{T["scan_op"]}"/>')

    sx = x0 + gw + 28
    cur, lon = stats["current_streak"], stats["longest_streak"]
    blocks = [(fmt(stats["contributions"]), "contributions, last year", T["red"]),
              (f"{cur['days']} day{'s' if cur['days'] != 1 else ''}", f"current  {span(cur)}", T["text"]),
              (f"{lon['days']} day{'s' if lon['days'] != 1 else ''}", f"longest  {span(lon)}", T["text"])]
    for i, (big, small, col) in enumerate(blocks):
        y = y0 + 12 + i * 32
        doc.add(doc.text(sx, y, big, 16 if i == 0 else 14, fill=col, bold=True, delay=1.6 + i * 0.15))
        doc.add(doc.text(sx, y + 13, small, 9.5, fill=T["dim"], delay=1.6 + i * 0.15))
    return doc


def section_title(theme, label, cmd):
    doc = Doc(W, 52, theme, label, card=False)
    doc.header(34, label, cmd)
    return doc


def project_card(theme, cfg, p, idx):
    w, h = 425, 168
    doc = Doc(w, h, theme, f"{p['repo']}: {p['desc']}")
    T = doc.T
    base = 0.15 + idx * 0.25
    # repo book icon
    doc.add(f'<g class="f {doc.d(base)}" fill="none" stroke="{T["dim"]}" stroke-width="1.6">'
            f'<rect x="20" y="22" width="12" height="15" rx="2"/><path d="M20 33h12M24 37v4l2-1.4 2 1.4v-4"/></g>')
    doc.add(doc.text(40, 35, p["repo"], 15, fill=T["red"], bold=True, delay=base))
    bx = 40 + tw(p["repo"], 15) + 10
    doc.add(f'<g class="f {doc.d(base + 0.1)}"><rect x="{bx:.1f}" y="21" width="52" height="18" rx="9" fill="none" '
            f'stroke="{T["stroke"]}"/>' + doc.text(bx + 26, 34, "Public", 10.5, fill=T["dim"], anchor="middle") + "</g>")
    doc.css.append(".pulse{animation:pulse 1.8s ease-in-out infinite}@keyframes pulse{0%,100%{opacity:.25}50%{opacity:1}}")
    for k in range(3):
        doc.add(f'<rect class="pulse" style="animation-delay:{k * 0.3:.1f}s" x="{w - 50 + k * 10}" y="25" '
                f'width="7" height="7" rx="1.5" fill="{T["red"]}"/>')
    lines = textwrap.wrap(p["desc"], int((w - 40) / (12 * CW)))[:3]
    for i, line in enumerate(lines):
        doc.add(doc.text(20, 66 + i * 19, line, 12, fill=T["soft"], delay=base + 0.25 + i * 0.1))
    y = h - 24
    doc.add(f'<circle class="p {doc.d(base + 0.6)}" cx="25" cy="{y - 4}" r="5" fill="{T["red"]}"/>')
    doc.add(doc.text(36, y, p["lang"], 12, bold=True, delay=base + 0.6))
    x = 36 + tw(p["lang"], 12) + 16
    for tag in p.get("tags", []):
        doc.add(doc.text(x, y, tag, 11, fill=T["dim"], bold=True, delay=base + 0.7))
        x += tw(tag, 11) + 14
    return doc


def link_card(theme, link, idx):
    w, h = 210, 62
    doc = Doc(w, h, theme, link["label"])
    T = doc.T
    size, label = 20, link["label"]
    lw = tw(label, 14)
    x = (w - size - 10 - lw) / 2
    base = 0.2 + idx * 0.15
    doc.add(f'<g class="p {doc.d(base)}">' + icon(doc, link["icon"], x, 18, size, T["card"]) + "</g>")
    doc.add(doc.text(x + size + 10, 34, label, 14, bold=True, delay=base))
    n = int(lw // 6)
    for k in range(n):
        doc.add(doc.sq(x + size + 10 + k * 6, 42, 4, T["red"], base + 0.3 + k * 0.04, rx=0.8))
    return doc


def footer(theme, stats, today):
    doc = Doc(W, 132, theme, "git push origin main: everything up-to-date")
    T = doc.T
    doc.add(doc.text(24, 38, "$", 15, fill=T["red"], bold=True))
    doc.add(doc.text(42, 38, "git push origin main", 15, bold=True))
    n = stats["contributions"]
    doc.add(doc.text(24, 64, f"Writing objects: 100% ({fmt(n)}/{fmt(n)}), done.", 12.5, fill=T["soft"], delay=1.9))
    count = 52
    for k in range(count):
        doc.add(doc.sq(24 + k * 12, 78, 9, T["red"], 0.2 + k * 0.032, rx=1.5))
    doc.add(doc.text(W - 24, 87, "Everything up-to-date", 11.5, fill=T["red"], anchor="end", delay=2.1))
    note = ("preview numbers, first sync pending" if stats.get("sample")
            else f"synced {today:%b} {today.day}, {today.year} · rebuilt daily by GitHub Actions")
    doc.add(doc.text(24, 114, note, 10, fill=T["dim"]))
    return doc


# ---------------------------------------------------------------- readme

def picture(cfg, name, alt, width="100%", version=""):
    base = f"https://raw.githubusercontent.com/{cfg['login']}/{cfg['login']}/main/dist"
    q = f"?v={version}" if version else ""
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{base}/{name}-dark.svg{q}">'
            f'<img alt="{esc(alt)}" src="{base}/{name}-light.svg{q}" width="{width}"></picture>')


def readme(cfg, docs, version):
    login = cfg["login"]
    alt = {k: d.title for k, d in docs.items()}
    out = ['<!-- Generated by scripts/render.py from profile.toml. Edit profile.toml, not this file. -->', ""]
    for key in ("hero", "about", "stack", "stats", "streak", "projects"):
        out += [picture(cfg, key, alt[key], version=version), ""]
    cards = []
    for i, p in enumerate(cfg["projects"]):
        cards.append(f'<a href="https://github.com/{login}/{p["repo"]}">'
                     + picture(cfg, f"project-{i + 1}", alt[f"project-{i + 1}"], "49%", version) + "</a>")
    for i in range(0, len(cards), 2):
        out += ["<p>" + "\n".join(cards[i:i + 2]) + "</p>", ""]
    links = [f'<a href="{esc(l["url"])}">' + picture(cfg, f"link-{i + 1}", l["label"], "24%", version) + "</a>"
             for i, l in enumerate(cfg["links"])]
    out += ["<p>" + "\n".join(links) + "</p>", ""]
    out += [picture(cfg, "footer", alt["footer"], version=version), ""]
    return "\n".join(out)


def main():
    cfg = tomllib.loads((ROOT / "profile.toml").read_text())
    stats = json.loads((ROOT / "data" / "stats.json").read_text())
    pfile = ROOT / "data" / "portrait.json"
    portrait = json.loads(pfile.read_text()) if pfile.exists() else None
    today = dt.datetime.now(ZoneInfo(cfg.get("timezone", "UTC"))).date()

    DIST.mkdir(exist_ok=True)
    titles = {}
    for theme in THEMES:
        docs = {
            "hero": hero(theme, cfg, portrait),
            "about": about(theme, cfg, today),
            "stack": stack(theme, cfg),
            "stats": stats_card(theme, stats),
            "streak": streak(theme, stats),
            "projects": section_title(theme, "projects", "gh repo list --pinned"),
            "footer": footer(theme, stats, today),
        }
        for i, p in enumerate(cfg["projects"]):
            docs[f"project-{i + 1}"] = project_card(theme, cfg, p, i)
        for i, l in enumerate(cfg["links"]):
            docs[f"link-{i + 1}"] = link_card(theme, l, i)
        for name, doc in docs.items():
            (DIST / f"{name}-{theme}.svg").write_text(doc.render())
        titles = docs
    (ROOT / "README.md").write_text(readme(cfg, titles, today.strftime("%Y%m%d")))
    print(f"rendered {len(titles) * 2} svgs for {today}")


if __name__ == "__main__":
    main()
