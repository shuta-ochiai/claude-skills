#!/usr/bin/env python3
"""系統図(横 = 時期の列、縦 = 手法の系統のレーン)を inline SVG の <figure> として生成する。

論文・モデルを「名前 + 年・一言」の箱にして表のように並べ、原典が明記する関係を矢印でつなぐ。

使い方:
  python lineage_timeline.py spec.json > timeline.html     # <figure> 断片を出力
  python lineage_timeline.py --css > timeline.css          # 図用 CSS(ページのトークンを参照)

spec.json の形式は references/lineage-timeline.md を参照。
- 時期の列は spec の periods で指定する。省略すると初出日から自動で切る: 年ごとの列から始め、空の年と
  疎な古い年をまとめ、同じセルに箱が積み重なる年は半期・四半期に分ける(列は max_columns 本まで)。
- 同じセル(レーン × 列)に入る箱は縦に積み、そのレーンだけ高くする。
- 矢印は 直線 → S 字の曲線 → 縦に出て横から入る曲線 → 横に出て縦から入る曲線 → 列と行の隙間を通る折れ線
  の順に試し、箱を横切らない最初のものを使う。ラベルは線の上に載せ、収まらなければ箱の上下の余白に置く。
  置けなかったラベルは stderr に警告を出す。
"""
import html
import json
import math
import re
import sys
from collections import defaultdict
from datetime import date, timedelta

CSS = """
.timeline { --tl-gutter: clamp(24px, 5vw, 80px); /* 画面端との余白。PC では広めに取る */
  --tl-fw: min(var(--tl-w, 1400px), calc(100vw - 2 * var(--tl-gutter))); width: var(--tl-fw); max-width: none;
  margin: 1.2rem 0 2rem calc(50% - var(--tl-fw) / 2);
  --tl-box: #ffffff; --tl-line: var(--ink);
  --tl-band-a: var(--tint); --tl-band-b: color-mix(in srgb, var(--tint) 45%, var(--paper)); }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) .timeline { --tl-box: #20262d; --tl-line: #a3acb7; } }
:root[data-theme="dark"] .timeline { --tl-box: #20262d; --tl-line: #a3acb7; }
.tl-scroll { overflow-x: auto; border-top: 1px solid var(--ink-2); border-bottom: 1px solid var(--ink-2); }
.tl-scroll svg { display: block; width: 100%; height: auto; }
.tl-band-a { fill: var(--tl-band-a); }
.tl-band-b { fill: var(--tl-band-b); }
.tl-head-rule { stroke: var(--rule); stroke-width: 1; }
.tl-col { stroke: var(--rule); stroke-width: 1; stroke-dasharray: 2 4; }
.tl-col-label { fill: var(--ink-2); font-family: var(--f-mono, ui-monospace, monospace); font-size: 12.5px; }
.tl-ref { fill: var(--ink-2); font-family: var(--f-mono, ui-monospace, monospace); font-size: 10.5px; }
.tl-lane-name { fill: var(--ink); font-family: var(--f-display, sans-serif); font-weight: 700; font-size: 13px; }
.tl-lane-sub { fill: var(--ink-2); font-family: var(--f-body, sans-serif); font-size: 11px; }
.tl-n rect { fill: var(--tl-box); stroke: var(--tl-line); stroke-width: 1.3; }
.tl-n.tl-ms rect { stroke-width: 2.8; }
.tl-n.tl-pick rect { fill: var(--em-bg); stroke: var(--link); stroke-width: 2.2; }
.tl-n.tl-pick.tl-ms rect { stroke-width: 3.2; }
.tl-n.tl-faded rect { fill: none; stroke: var(--ink-2); stroke-width: 1.2; stroke-dasharray: 5 4; }
.tl-t { fill: var(--ink); font-family: var(--f-display, sans-serif); font-weight: 700; font-size: 13px; }
.tl-s { fill: var(--ink-2); font-family: var(--f-body, sans-serif); font-size: 11px; }
.tl-faded .tl-t, .tl-faded .tl-s { fill: var(--ink-2); opacity: 0.8; }
.tl-mk { fill: var(--ink-2); }
.tl-mk-open { fill: var(--tl-box); stroke: var(--ink-2); stroke-width: 1.4; }
.tl-edge { fill: none; stroke: var(--ink-2); stroke-width: 1.4; }
.tl-edge-dash { stroke-dasharray: 5 4; }
.tl-edge-head { fill: var(--ink-2); }
.tl-elabel-bg { fill: var(--tl-box); }
.tl-elabel { fill: var(--link); font-family: var(--f-body, sans-serif); font-weight: 500; font-size: 11px; }
.tl-legend { display: flex; flex-wrap: wrap; gap: 0.3rem 1.4rem; font-size: 0.82rem; color: var(--ink-2); margin-top: 0.6rem; }
.tl-legend span { display: inline-flex; align-items: center; gap: 0.4rem; }
.tl-legend svg { flex: none; overflow: visible; }
.timeline figcaption { font-size: 0.86rem; color: var(--ink-2); margin-top: 0.5rem; max-width: 52rem; }
""".strip()

X0 = 156          # レーン名の列の幅
PAD_R = 14        # 右端の余白
HEAD = 40         # 列見出しの行の高さ
BOX_H = 46        # 箱の高さ
STACK_GAP = 10    # 同じセルに積んだ箱の間
LANE_PAD = 24     # 箱の上下の余白(ラベルと迂回路が通る)
GAP = 34          # 隣の列の箱との間(縦の迂回路が通る)
BOX_MIN, BOX_MAX = 112, 176
LABEL_H = 17      # 矢印のラベルの札の高さ
PORT_STEP = 9     # 箱の同じ辺に複数の矢印が付くときの間隔
TRACK_STEP = 6    # 同じ隙間を複数の迂回路が通るときの間隔
OPP = {"R": "L", "L": "R", "T": "B", "B": "T"}


def warn(msg):
    print("warn: " + msg, file=sys.stderr)


def text_w(s, px, bold=False):
    """表示幅の概算(IBM Plex Sans JP / Zen Kaku Gothic New の実測に合わせた em 単位の幅)。"""
    w = 0.0
    for c in s:
        if ord(c) >= 0x2E80 or c in "→←↑↓":
            w += 1.0
        elif c == " ":
            w += 0.28
        elif c in "ijlI.,:;|!'()[]/":
            w += 0.3
        elif c in "mwMW@%&":
            w += 0.86
        elif c.isupper() or c.isdigit():
            w += 0.63
        else:
            w += 0.54
    return w * px * (1.05 if bold else 1.0)


def wrap(s, px, maxw, bold=False):
    """レーン名を列幅で折り返す。英数字の語は分けず、行頭に句読点・中黒を置かない。明示の改行(\\n)も使える。
    行数が同じになる最も狭い幅で折り返し直し、最後の行に1〜2字だけ残る折り返しを避ける。"""
    def greedy(part, w):
        lines, cur = [], ""
        for t in re.findall(r"[A-Za-z0-9][\w+\-./]* ?|.", part):
            if cur and t.strip() and text_w(cur + t.rstrip(), px, bold) > w and t[0] not in "、。・)」』,.:":
                lines.append(cur.rstrip())
                cur = t.lstrip()
            else:
                cur += t
        return lines + ([cur.rstrip()] if cur.strip() else [])

    out = []
    for part in s.split("\n"):
        lines = greedy(part, maxw)
        w = maxw
        while len(lines) > 1 and len(greedy(part, w - 4)) == len(lines):
            w -= 4
        out += greedy(part, w)
    return out


# ---------------------------------------------------------------- 時期の列

def parse_day(s, end=False):
    """"2021" / "2021-06" / "2021-06-15"。end=True なら、その期間の翌日(列の右端は含まない)を返す。"""
    p = [int(x) for x in str(s).split("-")]
    if len(p) == 1:
        return date(p[0] + 1, 1, 1) if end else date(p[0], 1, 1)
    if len(p) == 2:
        if end:
            return date(p[0] + 1, 1, 1) if p[1] == 12 else date(p[0], p[1] + 1, 1)
        return date(p[0], p[1], 1)
    d = date(*p)
    return d + timedelta(days=1) if end else d


def period_label(a, b):
    last = b - timedelta(days=1)
    if (a.month, a.day, b.month, b.day) == (1, 1, 1, 1):
        y0, y1 = a.year, last.year
        if y0 == y1:
            return str(y0)
        return f"{y0}–{y1 % 100:02d}" if y0 // 100 == y1 // 100 else f"{y0}–{y1}"
    if a.year == last.year:
        if (a.month, last.month) == (1, 6):
            return f"{a.year} 前半"
        if (a.month, last.month) == (7, 12):
            return f"{a.year} 後半"
        if a.month % 3 == 1 and last.month == a.month + 2:
            return f"{a.year} Q{a.month // 3 + 1}"
        return f"{a.year}.{a.month:02d}–{last.month:02d}"
    return f"{a.year}.{a.month:02d}–{last.year}.{last.month:02d}"


def auto_periods(nodes, n_lanes, max_cols):
    """図の高さ(各レーンで1セルに積む箱の最大数の合計)が小さくなるように、max_cols 本以下の列に切る。"""
    ds = sorted(n["d"] for n in nodes)
    cols = [(date(y, 1, 1), date(y + 1, 1, 1)) for y in range(ds[0].year, ds[-1].year + 1)]

    def count(c):
        return sum(1 for d in ds if c[0] <= d < c[1])

    def height(cs):
        total = 0
        for li in range(n_lanes):
            ln = [n["d"] for n in nodes if n["li"] == li]
            total += max([sum(1 for d in ln if a <= d < b) for a, b in cs] + [1])
        return total

    def merged(cs, i):
        return cs[:i] + [(cs[i][0], cs[i + 1][1])] + cs[i + 2:]

    def yearly(c):
        return (c[0].month, c[0].day, c[1].month, c[1].day) == (1, 1, 1, 1)

    # 1. 空の列と、上限を超えた分をまとめる。空の列を含む組 → 高さが増えない組 → 箱の少ない組 → 古い組の順
    while len(cols) > 1 and (len(cols) > max_cols or any(count(c) == 0 for c in cols)):
        h = height(cols)
        i = min(range(len(cols) - 1), key=lambda i: (
            0 if not count(cols[i]) or not count(cols[i + 1]) else 1,
            height(merged(cols, i)) - h, count(cols[i]) + count(cols[i + 1]), i))
        cols = merged(cols, i)

    def cuts(c):
        a, b = c
        if yearly(c) and b.year - a.year > 1:
            return [date(y, 1, 1) for y in range(a.year + 1, b.year)]
        if yearly(c):
            return [date(a.year, 7, 1)]
        months = (b.year - a.year) * 12 + b.month - a.month
        if months == 6 and a.month in (1, 7) and a.day == 1 and b.day == 1:
            return [date(a.year, a.month + 3, 1)]
        return []

    # 2. 箱が積み重なる列を分ける(年 → 半期 → 四半期)。上限に達していたら、高さの増えない古い年の組をまとめて場所を空ける
    for _ in range(64):
        h = height(cols)
        best = None
        for i, c in enumerate(cols):
            for m in cuts(c):
                parts = [(c[0], m), (m, c[1])]
                if count(parts[0]) and count(parts[1]):
                    new = cols[:i] + parts + cols[i + 1:]
                    dh = height(new) - h
                    if dh < 0 and (best is None or (dh, -i) < (best[0], -best[1])):
                        best = (dh, i, new)
        if best is None:
            break
        new = best[2]
        if len(new) > max_cols:
            hn = height(new)
            room = [j for j in range(len(new) - 1)
                    if yearly(new[j]) and yearly(new[j + 1]) and height(merged(new, j)) == hn]
            if not room:
                break
            j = min(room, key=lambda j: (count(new[j]) + count(new[j + 1]), j))
            new = merged(new, j)
        cols = new
    return cols


# ---------------------------------------------------------------- 幾何

def grow(r, d):
    return (r[0] - d, r[1] - d, r[2] + d, r[3] + d)


def inside(p, r):
    return r[0] < p[0] < r[2] and r[1] < p[1] < r[3]


def overlap(r1, r2):
    return r1[0] < r2[2] and r2[0] < r1[2] and r1[1] < r2[3] and r2[1] < r1[3]


def dist(p, q):
    return ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5


def towards(a, b, d):
    L = dist(a, b) or 1.0
    return (a[0] + (b[0] - a[0]) * d / L, a[1] + (b[1] - a[1]) * d / L)


def at(s, t):
    u = 1 - t
    if s[0] == "L":
        p, q = s[1], s[2]
        return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    if s[0] == "Q":
        p, c, q = s[1:]
        return tuple(u * u * p[k] + 2 * u * t * c[k] + t * t * q[k] for k in (0, 1))
    p, c1, c2, q = s[1:]
    return tuple(u ** 3 * p[k] + 3 * u * u * t * c1[k] + 3 * u * t * t * c2[k] + t ** 3 * q[k] for k in (0, 1))


def sample(segs, step=3.0):
    pts = []
    for s in segs:
        ctrl = s[1:]
        n = max(2, int(sum(dist(ctrl[i], ctrl[i + 1]) for i in range(len(ctrl) - 1)) / step))
        pts += [at(s, k / n) for k in range(n + 1)]
    return pts


def curve(pa, na, pb, nb):
    """両端で辺に垂直に出入りする3次ベジエ(S 字・L 字の曲線)。"""
    dx, dy = pb[0] - pa[0], pb[1] - pa[1]

    def reach(n, sign):
        along = (dx * n[0] + dy * n[1]) * sign  # 辺の法線の向きにどれだけ進むか
        return max(18.0, 0.5 * along) if along > 0 else 30.0

    ka, kb = reach(na, 1), reach(nb, -1)
    return [("C", pa, (pa[0] + na[0] * ka, pa[1] + na[1] * ka), (pb[0] + nb[0] * kb, pb[1] + nb[1] * kb), pb)]


def poly(pts, r=12.0):
    """直角の折れ線を、角を丸めた区間の列にする。重なった点と一直線上の中間点は除く。"""
    q = [pts[0]]
    for p in pts[1:]:
        if dist(p, q[-1]) > 0.5:
            q.append(p)
    out = [q[0]]
    for i in range(1, len(q) - 1):
        a, b, c = out[-1], q[i], q[i + 1]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) < 0.01:
            continue
        out.append(b)
    out.append(q[-1])
    segs, cur = [], out[0]
    for i in range(1, len(out) - 1):
        p, c, nx = out[i - 1], out[i], out[i + 1]
        rr = min(r, dist(p, c) / 2, dist(c, nx) / 2)
        s, e = towards(c, p, rr), towards(c, nx, rr)
        segs += [("L", cur, s), ("Q", s, c, e)]
        cur = e
    segs.append(("L", cur, out[-1]))
    return segs


def path_d(segs):
    f = lambda p: f"{p[0]:.1f} {p[1]:.1f}"
    d = "M" + f(segs[0][1])
    for s in segs:
        d += {"L": " L", "Q": " Q", "C": " C"}[s[0]] + " ".join(f(p) for p in s[2:])
    return d


# ---------------------------------------------------------------- 描画

def render(spec):
    lanes = spec["lanes"]
    lane_idx = {ln["id"]: i for i, ln in enumerate(lanes)}
    nodes, by_label = [], {}
    for n in spec["nodes"]:
        if n["lane"] not in lane_idx:
            sys.exit(f"node {n['label']}: unknown lane '{n['lane']}'")
        m = dict(n, d=date.fromisoformat(n["date"]), li=lane_idx[n["lane"]])
        if m["label"] in by_label:
            warn(f"duplicate node label '{m['label']}' (edges use the first one)")
        else:
            by_label[m["label"]] = m
        nodes.append(m)

    # ---- 時期の列 ----
    if spec.get("periods"):
        cols = [(parse_day(p["from"]), parse_day(p["to"], end=True), p.get("label")) for p in spec["periods"]]
    else:
        cols = [(a, b, None) for a, b in auto_periods(nodes, len(lanes), spec.get("max_columns", 8))]
    cols = [(a, b, lab or period_label(a, b)) for a, b, lab in cols]
    for n in nodes:
        ci = next((i for i, (a, b, _) in enumerate(cols) if a <= n["d"] < b), None)
        if ci is None:
            ci = 0 if n["d"] < cols[0][0] else len(cols) - 1
            warn(f"{n['label']} {n['date']} is outside the periods; placed in '{cols[ci][2]}'")
        n["ci"] = ci

    # ---- 箱の大きさ(全ての箱で同じ幅)----
    has_mark = lambda n: "weights" in n or n.get("kind") == "oss"
    marked = any(has_mark(n) for n in nodes)
    side_of = lambda n: 20 if has_mark(n) else 12  # 右上の印がある箱だけ、題名の左右の余白を広げる
    for n in nodes:
        n["sub"] = " ".join(x for x in (str(n.get("when") or n["d"].year), n.get("note", "")) if x)
    need = max(max(text_w(n["label"], 13, True) + 2 * side_of(n), text_w(n["sub"], 11) + 24) for n in nodes)
    bw = math.ceil(min(BOX_MAX, max(BOX_MIN, need)))
    col_w = bw + GAP
    W = round(X0 + len(cols) * col_w + PAD_R)

    # ---- レーンの高さと箱の位置 ----
    cells = defaultdict(list)
    for n in nodes:
        cells[(n["li"], n["ci"])].append(n)
    for c in cells.values():
        c.sort(key=lambda n: n["d"])
    tops, y = [], HEAD
    for li in range(len(lanes)):
        k = max([len(c) for (l, _), c in cells.items() if l == li] + [1])
        tops.append(y)
        y += 2 * LANE_PAD + k * BOX_H + (k - 1) * STACK_GAP
    tops.append(y)
    H = y
    for (li, ci), c in cells.items():
        cy = (tops[li] + tops[li + 1]) / 2
        block = len(c) * BOX_H + (len(c) - 1) * STACK_GAP
        for j, n in enumerate(c):
            x0, y0 = X0 + ci * col_w + GAP / 2, cy - block / 2 + j * (BOX_H + STACK_GAP)
            n["box"] = (x0, y0, x0 + bw, y0 + BOX_H)
            n["cx"], n["cy"] = x0 + bw / 2, y0 + BOX_H / 2

    # ---- 矢印の経路 ----
    def port(n, s, off=0.0, end=False):
        x0, y0, x1, y1 = n["box"]
        g = 1.0 if end else 0.0  # 矢じりの先は枠のすぐ外で止める
        return {"R": ((x1 + g, n["cy"] + off), (1, 0)), "L": ((x0 - g, n["cy"] + off), (-1, 0)),
                "B": ((n["cx"] + off, y1 + g), (0, 1)), "T": ((n["cx"] + off, y0 - g), (0, -1))}[s]

    def via(r, pa, pb):
        if r["shape"] == "side":  # 同じ列: 右隣の列との隙間を通る
            return [pa, (r["gx1"], pa[1]), (r["gx1"], pb[1]), pb]
        if r["shape"] == "over":  # 同じレーン: 箱の上の余白を通る
            return [pa, (pa[0], r["by"]), (pb[0], r["by"]), pb]
        return [pa, (r["gx1"], pa[1]), (r["gx1"], r["by"]), (r["gx2"], r["by"]), (r["gx2"], pb[1]), pb]

    def build(r, offs=(0.0, 0.0)):
        pa, na = port(r["a"], r["sa"], offs[0])
        pb, nb = port(r["b"], r["sb"], offs[1], end=True)
        if r["type"] == "poly":
            return poly(via(r, pa, pb))
        aligned = abs(pa[1] - pb[1]) < 0.5 if na[0] else abs(pa[0] - pb[0]) < 0.5
        if r["type"] == "line" and aligned:
            return [("L", pa, pb)]
        return curve(pa, na, pb, nb)

    def blocked(segs, a, b):
        for p in sample(segs):
            if p[0] < X0 - 6 or p[0] > W - 4 or p[1] < HEAD + 3 or p[1] > H - 3:
                return True
            for n in nodes:
                if inside(p, grow(n["box"], -3 if n is a or n is b else 7)):
                    return True
        return False

    track = defaultdict(int)

    def take(key, v):
        k = track[key]
        track[key] += 1
        return v + ((k + 1) // 2) * TRACK_STEP * (1 if k % 2 else -1)

    routes = []
    for e in spec.get("edges", []):
        if e["from"] not in by_label or e["to"] not in by_label:
            sys.exit(f"edge {e['from']} -> {e['to']}: no node has that label")
        a, b = by_label[e["from"]], by_label[e["to"]]
        if a is b:
            continue
        hx = "R" if b["cx"] > a["cx"] else "L"
        vy = "B" if b["cy"] > a["cy"] else "T"
        if a["ci"] == b["ci"]:
            opts = [{"type": "line", "sa": vy, "sb": OPP[vy]},
                    {"type": "poly", "shape": "side", "sa": "R", "sb": "R", "gx1": X0 + (a["ci"] + 1) * col_w}]
        else:
            opts = []
            if a["li"] == b["li"] and abs(a["cy"] - b["cy"]) < 0.5:
                opts += [{"type": "line", "sa": hx, "sb": OPP[hx]},
                         {"type": "poly", "shape": "over", "sa": "T", "sb": "T", "by": tops[a["li"]] + LANE_PAD / 2}]
            opts.append({"type": "curve", "sa": hx, "sb": OPP[hx]})
            if a["li"] != b["li"]:
                opts += [{"type": "curve", "sa": vy, "sb": OPP[hx]}, {"type": "curve", "sa": hx, "sb": OPP[vy]}]
            gx1 = X0 + (a["ci"] + 1) * col_w if hx == "R" else X0 + a["ci"] * col_w
            gx2 = X0 + b["ci"] * col_w if hx == "R" else X0 + (b["ci"] + 1) * col_w
            by = (tops[a["li"]] + LANE_PAD / 2 if a["li"] == b["li"]
                  else tops[b["li"]] if b["li"] > a["li"] else tops[b["li"] + 1])
            opts.append({"type": "poly", "shape": "gutter", "sa": hx, "sb": OPP[hx], "gx1": gx1, "gx2": gx2, "by": by})
        chosen = next((r for r in (dict(o, a=a, b=b, e=e) for o in opts) if not blocked(build(r), a, b)), None)
        if chosen is None:
            chosen = dict(opts[-1], a=a, b=b, e=e)
            warn(f"edge {e['from']} -> {e['to']}: every route crosses a box")
        if chosen["type"] == "poly":  # 同じ隙間を通る迂回路は少しずつずらす
            g1, g2 = chosen.get("gx1"), chosen.get("gx2")
            if g1 is not None:
                chosen["gx1"] = take(("x", g1), g1)
            if g2 is not None:
                chosen["gx2"] = chosen["gx1"] if g2 == g1 else take(("x", g2), g2)
            if chosen.get("by") is not None:
                chosen["by"] = take(("y", chosen["by"]), chosen["by"])
        routes.append(chosen)

    # 箱の同じ辺に付く矢印は、相手の位置の順に辺に沿って並べる(線が箱の近くで交差しないように)
    groups = defaultdict(list)
    for i, r in enumerate(routes):
        groups[(id(r["a"]), r["sa"])].append((i, 0, r["b"]))
        groups[(id(r["b"]), r["sb"])].append((i, 1, r["a"]))
    offs = [[0.0, 0.0] for _ in routes]
    for (_, s), lst in groups.items():
        if all(end == 0 for _, end, _ in lst):  # 出ていく矢印だけの辺は1点から扇状に出す
            continue
        lst.sort(key=lambda t: (t[2]["cy"], t[2]["cx"]) if s in "LR" else (t[2]["cx"], t[2]["cy"]))
        m = len(lst)
        lim = BOX_H / 2 - 7 if s in "LR" else bw / 2 - 12
        step = min(PORT_STEP, 2 * lim / max(1, m - 1))
        for j, (i, end, _) in enumerate(lst):
            offs[i][end] = (j - (m - 1) / 2) * step
    for i, r in enumerate(routes):
        r["segs"] = build(r, offs[i])

    # ---- 矢印のラベル ----
    edge_pts = [sample(r["segs"]) for r in routes]
    placed = []

    def label_ok(rect, i):
        if rect[0] < X0 - 2 or rect[2] > W - 2 or rect[1] < HEAD + 2 or rect[3] > H - 2:
            return False
        if any(overlap(rect, grow(n["box"], 3)) for n in nodes) or any(overlap(rect, grow(q, 3)) for q in placed):
            return False
        g = grow(rect, 1)
        return not any(j != i and any(inside(p, g) for p in pts) for j, pts in enumerate(edge_pts))

    def spots(r, lw):
        segs, a, b = r["segs"], r["a"], r["b"]
        out = []
        if len(segs) == 1 and segs[0][0] == "L":
            (x1, y1), (x2, y2) = segs[0][1], segs[0][2]
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            if abs(y1 - y2) < 0.5:  # 横の直線: 線の上 → 箱の上の余白 → 下の余白
                if abs(x2 - x1) >= lw + 16:
                    out.append((mx, my))
                out += [(mx, min(a["box"][1], b["box"][1]) - LABEL_H / 2 - 3),
                        (mx, max(a["box"][3], b["box"][3]) + LABEL_H / 2 + 3)]
            else:  # 縦の直線: 線の上 → 右 → 左
                if abs(y2 - y1) >= LABEL_H + 12:
                    out.append((mx, my))
                out += [(mx + 7 + lw / 2, my), (mx - 7 - lw / 2, my)]
            return out
        for s in sorted((s for s in segs if s[0] == "L"), key=lambda s: -dist(s[1], s[2])):
            horiz = abs(s[1][1] - s[2][1]) < 0.5
            if dist(s[1], s[2]) >= (lw + 16 if horiz else LABEL_H + 12):
                out.append(at(s, 0.5))
        pts = sample(segs)
        out += [pts[int(t * (len(pts) - 1))] for t in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74)]
        return out

    labels = []
    for i, r in enumerate(routes):
        text = r["e"].get("label")
        if not text:
            continue
        lw = text_w(text, 11) + 12
        rects = [(x - lw / 2, y - LABEL_H / 2, x + lw / 2, y + LABEL_H / 2) for x, y in spots(r, lw)]
        rect = next((q for q in rects if label_ok(q, i)), None)
        if rect is None:
            rect = rects[0]
            warn(f"label '{text}' ({r['e']['from']} -> {r['e']['to']}) overlaps something; shorten it or reorder lanes")
        placed.append(rect)
        labels.append((rect, text))

    # ---- SVG ----
    out = []
    o = out.append
    aria = html.escape(spec.get("aria_label", "系統図"), quote=True)
    o(f'<svg viewBox="0 0 {W} {H}" style="min-width:{round(W * 0.72)}px" role="img" aria-label="{aria}">')
    o('<defs><marker id="tl-arrow" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" '
      'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path class="tl-edge-head" d="M0 0.5L10 5L0 9.5Z"/>'
      '</marker></defs>')
    for li in range(len(lanes)):
        o(f'<rect class="tl-band-{"ab"[li % 2]}" x="0" y="{tops[li]}" width="{W}" height="{tops[li + 1] - tops[li]}"/>')
    for ci in range(len(cols) + 1):
        xb = X0 + ci * col_w
        o(f'<line class="tl-col" x1="{xb:.1f}" x2="{xb:.1f}" y1="6" y2="{H}"/>')
    o(f'<line class="tl-head-rule" x1="0" x2="{W}" y1="{HEAD}" y2="{HEAD}"/>')
    for ci, (_, _, lab) in enumerate(cols):
        if text_w(lab, 12.5) > col_w - 8:
            warn(f"period label '{lab}' is wider than its column; shorten it")
        o(f'<text class="tl-col-label" x="{X0 + ci * col_w + col_w / 2:.1f}" y="{HEAD / 2 + 5:.0f}" '
          f'text-anchor="middle">{html.escape(lab)}</text>')
    if spec.get("reference_date"):
        o(f'<text class="tl-ref" x="14" y="{HEAD / 2 + 4:.0f}">基準日 {html.escape(spec["reference_date"])}</text>')
    for li, ln in enumerate(lanes):
        name = wrap(ln["name"], 13, X0 - 26, True)
        sub = wrap(ln.get("sub", ""), 11, X0 - 26)
        if len(name) > 2:
            warn(f"lane name '{ln['name']}' needs {len(name)} lines; shorten it")
        y = (tops[li] + tops[li + 1]) / 2 - (17 * len(name) + 15 * len(sub)) / 2 + 13
        for t in name:
            o(f'<text class="tl-lane-name" x="14" y="{y:.1f}">{html.escape(t)}</text>')
            y += 17
        for t in sub:
            o(f'<text class="tl-lane-sub" x="14" y="{y:.1f}">{html.escape(t)}</text>')
            y += 15

    for r in routes:
        cls = "tl-edge" + (" tl-edge-dash" if r["b"].get("faded") else "")
        o(f'<path class="{cls}" d="{path_d(r["segs"])}" marker-end="url(#tl-arrow)"/>')

    def fit(text, px, bold, avail):
        if text_w(text, px, bold) <= avail:
            return ""
        warn(f"'{text}' is too long for the box; it is squeezed (shorten the label or note)")
        return f' textLength="{avail:.0f}" lengthAdjust="spacingAndGlyphs"'

    for n in nodes:
        x0, y0, x1, y1 = n["box"]
        cls = "tl-n" + (" tl-pick" if n.get("emphasis") else "") + (" tl-ms" if n.get("milestone") else "") \
            + (" tl-faded" if n.get("faded") else "")
        o(f'<g class="{cls}"><rect x="{x0:.1f}" y="{y0:.1f}" width="{bw}" height="{BOX_H}" rx="3"/>')
        o(f'<text class="tl-t" x="{n["cx"]:.1f}" y="{y0 + 20:.1f}" text-anchor="middle"'
          f'{fit(n["label"], 13, True, bw - 2 * side_of(n))}>{html.escape(n["label"])}</text>')
        o(f'<text class="tl-s" x="{n["cx"]:.1f}" y="{y0 + 36:.1f}" text-anchor="middle"'
          f'{fit(n["sub"], 11, False, bw - 20)}>{html.escape(n["sub"])}</text>')
        if marked and ("weights" in n or n.get("kind") == "oss"):
            mx, my = x1 - 10, y0 + 10
            mcls = "tl-mk" if n.get("weights", "yes" if n.get("kind") == "oss" else "no") == "yes" else "tl-mk-open"
            if n.get("kind") == "oss":
                o(f'<path class="{mcls}" d="M{mx:.1f} {my - 5:.1f}L{mx + 5:.1f} {my:.1f}L{mx:.1f} {my + 5:.1f}'
                  f'L{mx - 5:.1f} {my:.1f}Z"/>')
            else:
                o(f'<circle class="{mcls}" cx="{mx:.1f}" cy="{my:.1f}" r="3.8"/>')
        o('</g>')
    for (rx0, ry0, rx1, ry1), text in labels:
        o(f'<rect class="tl-elabel-bg" x="{rx0:.1f}" y="{ry0:.1f}" width="{rx1 - rx0:.1f}" height="{LABEL_H}" rx="3"/>')
        o(f'<text class="tl-elabel" x="{(rx0 + rx1) / 2:.1f}" y="{(ry0 + ry1) / 2 + 4:.1f}" '
          f'text-anchor="middle">{html.escape(text)}</text>')
    o('</svg>')

    # ---- 凡例 ----
    leg = spec.get("legend", {})
    box = lambda cls: (f'<svg viewBox="0 0 24 14" width="24" height="14"><g class="tl-n {cls}">'
                       '<rect x="1" y="1" width="22" height="12" rx="2"/></g></svg>')
    items = [("", leg.get("columns", "列は時期(列の幅は期間の長さに比例しない)"))]
    if any(n.get("emphasis") for n in nodes):
        items.append((box("tl-pick"), leg.get("emphasis", "推奨候補")))
    if any(n.get("milestone") for n in nodes):
        items.append((box("tl-ms"), leg.get("milestone", "後続3本以上の比較表で基準に使われた手法")))
    if any(n.get("faded") for n in nodes):
        items.append((box("tl-faded"), leg.get("faded", "アーカイブ済み・後続なし")))
    if marked:
        mk = lambda m: f'<svg viewBox="0 0 14 14" width="14" height="14">{m}</svg>'
        if any(n.get("weights") == "yes" and n.get("kind") != "oss" for n in nodes):
            items.append((mk('<circle class="tl-mk" cx="7" cy="7" r="4"/>'), leg.get("filled", "重みあり(公式・著者配布)")))
        if any(n.get("weights", "no") != "yes" and n.get("kind") != "oss" and "weights" in n for n in nodes):
            items.append((mk('<circle class="tl-mk-open" cx="7" cy="7" r="4"/>'), leg.get("open", "重みなし")))
        if any(n.get("kind") == "oss" for n in nodes):
            items.append((mk('<path class="tl-mk" d="M7 2L12 7L7 12L2 7Z"/>'), leg.get("oss", "論文のないモデル・LoRA")))
    if routes:
        items.append(('<svg viewBox="0 0 26 14" width="26" height="14"><path class="tl-edge" d="M2 7H18"/>'
                      '<path class="tl-edge-head" d="M17 3L25 7L17 11Z"/></svg>',
                      leg.get("edge", "原典が明記する後継・流用・比較の関係")))
    legend = '<div class="tl-legend" aria-hidden="true">' + "".join(
        f'<span>{m}{html.escape(t)}</span>' for m, t in items) + "</div>"
    cap = spec.get("caption", "")
    return (f'<figure class="timeline" style="--tl-w:{W}px">\n<div class="tl-scroll">\n' + "\n".join(out)
            + "\n</div>\n" + legend + (f"\n<figcaption>{cap}</figcaption>" if cap else "") + "\n</figure>")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--css":
        print(CSS)
    elif len(sys.argv) == 2:
        with open(sys.argv[1], encoding="utf-8") as f:
            print(render(json.load(f)))
    else:
        sys.exit(__doc__)
