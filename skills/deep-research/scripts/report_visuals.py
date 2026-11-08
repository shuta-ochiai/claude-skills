#!/usr/bin/env python3
"""調査レポートの「パッと見て分かる」部品を HTML/SVG 断片として生成する。

  python report_visuals.py cards    spec.json   # 冒頭の結論パネル(候補カード)
  python report_visuals.py funnel   spec.json   # 候補の絞り込み図(条件ごとに何件残り、誰が外れたか)
  python report_visuals.py position spec.json   # 品質 × 商用判定の配置図(多くの候補が共通評価を持つときだけ)
  python report_visuals.py matrix   spec.json   # ライセンス判定マトリクス(層ごとに色分けした表)
  python report_visuals.py qsum     spec.json   # 定量比較の要点(各表の最良と、推奨候補の順位)
  python report_visuals.py bars     spec.json   # 定量比較の横棒グラフ(評価プロトコルごとに1つの枠)
  python report_visuals.py --css                # 上記すべての CSS(ページのトークンを参照)
  python report_visuals.py --js                 # ホバー/フォーカスで値を出すツールチップ(全部品共通)

spec の形式と使い分けは references/visual-components.md を参照。
文字列はすべて HTML エスケープする。ただし "refs"、"caption"、"meta"、"details_html"、カードと絞り込み図の "note" は
脚注リンクや表を入れるため生の HTML として扱う。
"""
import html
import json
import math
import sys

E = lambda s: html.escape(str(s), quote=True)
CW_LATIN, CW_CJK = 6.7, 11.5
STATUS = {
    "ok": ("商用可", "✓"),
    "cond": ("条件付き", "△"),
    "ng": ("商用不可", "✕"),
    "unk": ("不明", "?"),
    "na": ("該当なし", "—"),
}

CSS = """
/* ---- report_visuals: 共通 ---- */
.rv-vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
/* 読み上げ用の .rv-vh は absolute なので、横スクロールの容器の中で位置を決めさせる(外に出るとページが横に広がる) */
.rv-matrix td, .rv-scroll, .table-wrap { position: relative; }
.rv-tip { position: fixed; z-index: 10; pointer-events: none; max-width: 22rem; padding: 0.4rem 0.6rem; font-size: 0.8rem; line-height: 1.45; background: var(--ink); color: var(--paper); }
[data-tip] { cursor: default; }
[data-tip]:focus-visible { outline: 2px solid var(--link); outline-offset: 1px; }
.rv-fig { margin: 1.2rem 0 1.8rem; }
.rv-fig figcaption { font-size: 0.86rem; color: var(--ink-2); margin-top: 0.5rem; max-width: 52rem; }
.rv-scroll { overflow-x: auto; }
.rv-scroll svg { display: block; width: 100%; height: auto; }
.rv-axis, .rv-grid { stroke: var(--rule); stroke-width: 1; }
.rv-axis-txt { fill: var(--ink-2); font-family: var(--f-mono, ui-monospace, monospace); font-size: 11px; }
.rv-txt { fill: var(--ink); font-family: var(--f-body, sans-serif); font-size: 12px; }
.rv-txt-2 { fill: var(--ink-2); font-family: var(--f-body, sans-serif); font-size: 11px; }
.rv-txt-em { fill: var(--ink); font-family: var(--f-body, sans-serif); font-size: 12px; font-weight: 700; }
.rv-hit { fill: transparent; }
/* ---- cards ---- */
.rv-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(15.5rem, 1fr)); gap: 0.9rem; margin: 1.6rem 0 0.6rem; }
.rv-card { border: 1px solid var(--rule); background: var(--paper); padding: 0.9rem 1rem 0.8rem; display: flex; flex-direction: column; gap: 0.45rem; min-width: 0; }
.rv-card-rank { margin: 0; font-family: var(--f-mono, monospace); font-size: 0.72rem; letter-spacing: 0.08em; color: var(--ink-2); }
.rv-card h3 { margin: 0; font-size: 1.05rem; display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem 0.6rem; }
.rv-card-why { margin: 0; font-size: 0.9rem; line-height: 1.6; }
.rv-facts { margin: 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 0.3rem; }
.rv-facts li { font-size: 0.76rem; padding: 0.05rem 0.45rem; background: var(--tint); color: var(--ink); }
.rv-card-caveat { margin: auto 0 0; font-size: 0.8rem; line-height: 1.55; color: var(--ink-2); border-top: 1px solid var(--rule); padding-top: 0.45rem; }
.rv-cards-note { font-size: 0.8rem; color: var(--ink-2); margin: 0 0 1rem; }
/* 第一候補のカードだけ強調色の上罫で区別する(順位を色でも伝える) */
.rv-card:first-child { border-top: 3px solid var(--link); }
.rv-card:first-child .rv-card-rank { color: var(--link); font-weight: 500; }
/* 推奨候補の目印。表・図・本文で同じ見た目にする */
.rv-pick { display: inline-block; font-family: var(--f-body, sans-serif); font-size: 0.7rem; font-weight: 700; line-height: 1.6;
  padding: 0 0.45em; margin-left: 0.45em; background: var(--link); color: var(--paper); vertical-align: 0.1em; white-space: nowrap; }
.rv-matrix tr.rv-em td:first-child { box-shadow: inset 4px 0 0 var(--link); font-weight: 700; }
/* ---- funnel ---- */
.rv-fn-title { margin: 0 0 0.35rem; font-size: 1.05rem; font-weight: 700; text-wrap: balance; word-break: auto-phrase; }
.rv-fn-legend { margin: 0 0 0.7rem; display: flex; flex-wrap: wrap; gap: 0.3rem 1.1rem; font-size: 0.78rem; color: var(--ink-2); }
.rv-fn-legend span { display: inline-flex; align-items: center; gap: 0.4rem; }
.rv-fn { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: minmax(9rem, 13rem) 15rem minmax(0, 1fr); column-gap: 1.2rem; }
.rv-fn > li { grid-column: 1 / -1; display: grid; grid-template-columns: subgrid; align-items: center; min-width: 0; padding: 0.5rem 0; border-top: 1px solid var(--rule); }
.rv-fn > li.rv-fn-head { padding: 0 0 0.3rem; border-top: 0; font-size: 0.72rem; letter-spacing: 0.04em; color: var(--ink-2); }
.rv-fn-label { font-size: 0.88rem; font-weight: 600; line-height: 1.35; }
.rv-fn-track { display: flex; align-items: center; gap: 0.5rem; }
.rv-fn-bar { display: block; height: 20px; width: calc((100% - 2.6rem) * var(--f)); min-width: 4px; background: var(--rv-bar, var(--unk-bg)); border-radius: 0 4px 4px 0; }
.rv-fn-n { font-family: var(--f-mono, monospace); font-variant-numeric: tabular-nums; font-size: 1.15rem; font-weight: 700; line-height: 1; }
.rv-fn-last .rv-fn-bar { background: var(--link); }
.rv-fn-last .rv-fn-label, .rv-fn-last .rv-fn-n { color: var(--link); }
.rv-fn-drop { min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 0.3rem 0.45rem; font-size: 0.8rem; color: var(--ink-2); }
.rv-fn-out { font-family: var(--f-mono, monospace); font-variant-numeric: tabular-nums; font-weight: 700; min-width: 2em; }
.rv-fn-chip { display: inline-flex; align-items: baseline; gap: 0.35rem; padding: 0.08rem 0.45rem; font-size: 0.8rem; color: var(--ink); border: 1.5px solid var(--ink); background: var(--paper); font-weight: 600; }
.rv-fn-chip small { font-family: var(--f-mono, monospace); font-size: 0.72rem; font-weight: 400; color: var(--ink-2); }
.rv-fn-rest { text-decoration: underline dotted; text-underline-offset: 3px; }
.rv-fn-dnote { flex-basis: 100%; font-size: 0.74rem; }
.rv-fn > li.rv-fn-result { border-top: 2px solid var(--link); }
.rv-fn-res { grid-column: 2 / -1; display: flex; flex-wrap: wrap; gap: 0.35rem 0.4rem; }
.rv-fn-res .rv-fn-chip { border-color: var(--rule); background: var(--tint); font-weight: 400; }
.rv-fn-res .rv-fn-chip.em, .rv-fn-legend .rv-fn-chip.em { border-color: var(--link); background: var(--paper); font-weight: 700; }
.rv-fn-legend .rv-fn-chip { padding: 0 0.4rem; font-size: 0.72rem; }
.rv-fn-note { margin: 0.6rem 0 0; font-size: 0.84rem; }
@media (max-width: 640px) {
  .rv-fn { grid-template-columns: minmax(0, 1fr); }
  .rv-fn > li { row-gap: 0.35rem; }
  .rv-fn > li.rv-fn-head { display: none; }
  .rv-fn-res { grid-column: 1; }
}
/* ---- position ---- */
.rv-dot { fill: var(--ink-2); stroke: var(--paper); stroke-width: 2; }
.rv-dot-em { fill: var(--link); stroke: var(--paper); stroke-width: 2; }
.rv-row-band { fill: var(--tint); }
.rv-sep { stroke: var(--ink-2); stroke-width: 1; }
.rv-row-label { font-family: var(--f-body, sans-serif); font-size: 12px; font-weight: 700; }
.rv-row-label.ok { fill: var(--ok-fg); } .rv-row-label.cond { fill: var(--cond-fg); }
.rv-row-label.ng { fill: var(--ng-fg); } .rv-row-label.unk, .rv-row-label.na { fill: var(--unk-fg); }
/* ---- matrix ---- */
.rv-matrix td.rv-c { font-size: 0.82rem; }
.rv-matrix td.rv-c.ok { background: var(--ok-bg) !important; color: var(--ok-fg); }
.rv-matrix td.rv-c.cond { background: var(--cond-bg) !important; color: var(--cond-fg); }
.rv-matrix td.rv-c.ng { background: var(--ng-bg) !important; color: var(--ng-fg); }
.rv-matrix td.rv-c.unk { background: var(--unk-bg) !important; color: var(--unk-fg); }
.rv-matrix td.rv-c.na { color: var(--ink-2); }
.rv-matrix td.rv-c, .rv-matrix td.rv-c + td.rv-c { border-left: 2px solid var(--paper); }
.rv-sym { display: inline-block; width: 1.1em; font-weight: 700; }
.rv-matrix .rv-data { color: var(--ink-2); font-size: 0.8rem; }
.rv-legend { display: flex; flex-wrap: wrap; gap: 0.3rem 1rem; font-size: 0.8rem; color: var(--ink-2); margin: 0.4rem 0 0; }
.rv-legend span { display: inline-flex; align-items: center; gap: 0.3rem; }
.rv-legend i { font-style: normal; display: inline-block; min-width: 1.4em; text-align: center; font-weight: 700; padding: 0 0.2em; }
.rv-legend i.ok { background: var(--ok-bg); color: var(--ok-fg); } .rv-legend i.cond { background: var(--cond-bg); color: var(--cond-fg); }
.rv-legend i.ng { background: var(--ng-bg); color: var(--ng-fg); } .rv-legend i.unk { background: var(--unk-bg); color: var(--unk-fg); }
/* ---- bars ---- */
.rv-panels { display: grid; grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr)); gap: 0.6rem 1.4rem; }
.rv-panel { min-width: 0; }
.rv-panel-title { margin: 0 0 0.2rem; font-size: 0.86rem; font-weight: 500; }
.rv-panel-title span { color: var(--ink-2); font-weight: 400; margin-left: 0.4em; }
.rv-bar { fill: var(--rv-bar, var(--unk-bg)); }
.rv-bar-best { fill: var(--link); }
g[data-tip]:hover .rv-bar, g[data-tip]:focus .rv-bar { fill: var(--ink-2); }
.rv-vmark { font-family: var(--f-body, sans-serif); font-size: 12px; font-weight: 700; }
.rv-vmark.ok { fill: var(--ok-fg); } .rv-vmark.cond { fill: var(--cond-fg); } .rv-vmark.ng { fill: var(--ng-fg); }
.rv-vmark.unk { fill: var(--unk-fg); } .rv-vmark.na { fill: var(--ink-2); font-weight: 400; }
.rv-details { margin: 0.4rem 0 1.4rem; }
.rv-details > summary { cursor: pointer; font-size: 0.86rem; color: var(--link); }
/* 評価プロトコルごとの枠: 見出し(主張)・条件・図・凡例・数値表を1つにまとめ、前後の説明と混ざらないようにする */
.rv-bars { margin: 2.2rem 0 2.6rem; padding-top: 0.9rem; border-top: 2px solid var(--ink); }
.rv-bars-head { display: flex; gap: 0.8rem; align-items: flex-start; margin: 0 0 0.9rem; max-width: 52rem; }
.rv-tag { flex: none; display: inline-block; font-family: var(--f-mono, monospace); font-size: 0.78rem; font-weight: 500; line-height: 1.6;
  padding: 0.05rem 0.5rem; background: var(--ink); color: var(--paper); text-decoration: none; }
a.rv-tag:hover { background: var(--link); }
.rv-bars-claim { margin: 0; font-family: var(--f-display, sans-serif); font-weight: 700; font-size: 1.05rem; line-height: 1.5;
  word-break: auto-phrase; text-wrap: balance; }
.rv-bars-meta { margin: 0.2rem 0 0; font-size: 0.82rem; color: var(--ink-2); }
.rv-bars-key { display: flex; flex-wrap: wrap; gap: 0.3rem 1.1rem; font-size: 0.8rem; color: var(--ink-2); margin: 0.5rem 0 0; }
.rv-bars-key span { display: inline-flex; align-items: center; gap: 0.35rem; }
.rv-bars-key i { font-style: normal; font-weight: 700; }
.rv-bars-key i.sw { width: 0.9em; height: 0.6em; display: inline-block; background: var(--link); }
.rv-bars-key i.sw.base { background: var(--rv-bar, var(--unk-bg)); }
.rv-bars-key i.ok { color: var(--ok-fg); } .rv-bars-key i.cond { color: var(--cond-fg); } .rv-bars-key i.ng { color: var(--ng-fg); }
.rv-bars-key i.unk { color: var(--unk-fg); }
.rv-bars > figcaption { font-size: 0.84rem; color: var(--ink-2); margin-top: 0.4rem; max-width: 52rem; }
.rv-bars .rv-details { margin: 0.7rem 0 0; }
/* ---- qsum: 定量比較の要点 ---- */
.rv-qsum { margin: 1rem 0 0.6rem; }
.rv-qsum-title { margin: 0 0 0.5rem; font-family: var(--f-display, sans-serif); font-weight: 700; font-size: 1.05rem; word-break: auto-phrase; text-wrap: balance; }
.rv-qsum table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
.rv-qsum th, .rv-qsum td { padding: 0.5rem 0.6rem; border-bottom: 1px solid var(--rule); vertical-align: middle; text-align: left; }
.rv-qsum thead th { background: var(--tint); font-weight: 500; white-space: nowrap; }
.rv-qsum th.cand { color: var(--ink); }
.rv-qsum th.cand.em { color: var(--link); }
.rv-qsum .rv-q-meta { color: var(--ink-2); font-size: 0.8rem; }
.rv-qsum .rv-q-best b { font-family: var(--f-mono, monospace); font-weight: 500; margin-left: 0.3em; }
.rv-rank { display: flex; align-items: center; gap: 0.5rem; white-space: nowrap; }
.rv-rank-strip { display: inline-flex; gap: 2px; }
.rv-rank-strip i { width: 7px; height: 12px; background: var(--rv-bar, var(--unk-bg)); display: inline-block; }
.rv-rank-strip i.on { background: var(--ink); }
.em .rv-rank-strip i.on { background: var(--link); }
.rv-rank b { font-weight: 700; }
.em .rv-rank b { color: var(--link); }
.rv-rank small { font-family: var(--f-mono, monospace); color: var(--ink-2); font-size: 0.78rem; }
.rv-qsum .rv-q-none { color: var(--ink-2); font-size: 0.8rem; }
.rv-qsum .rv-sym.ok { color: var(--ok-fg); } .rv-qsum .rv-sym.cond { color: var(--cond-fg); } .rv-qsum .rv-sym.ng { color: var(--ng-fg); }
.rv-qsum .rv-sym.unk { color: var(--unk-fg); } .rv-qsum .rv-sym.na { color: var(--ink-2); font-weight: 400; }
.rv-qsum > p.rv-q-note { font-size: 0.84rem; color: var(--ink-2); margin: 0.5rem 0 0; max-width: 52rem; }
""".strip()

JS = """
<script>
(() => {
  const tip = document.createElement('div');
  tip.className = 'rv-tip'; tip.hidden = true; document.body.appendChild(tip);
  const place = (x, y) => {
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, x + 14)) + 'px';
    tip.style.top = Math.max(8, y - h - 12) + 'px';
  };
  document.querySelectorAll('[data-tip]').forEach(el => {
    el.setAttribute('tabindex', '0');
    el.addEventListener('pointerenter', e => { tip.textContent = el.dataset.tip; tip.hidden = false; place(e.clientX, e.clientY); });
    el.addEventListener('pointermove', e => place(e.clientX, e.clientY));
    el.addEventListener('pointerleave', () => { tip.hidden = true; });
    el.addEventListener('focus', () => { const r = el.getBoundingClientRect(); tip.textContent = el.dataset.tip; tip.hidden = false; place(r.left + r.width / 2, r.top); });
    el.addEventListener('blur', () => { tip.hidden = true; });
  });
})();
</script>
""".strip()


def tw(s, size=12):
    return sum(CW_CJK if ord(c) > 0x2E80 else CW_LATIN for c in str(s)) * size / 11.5


def badge(st):
    return f'<span class="badge {E(st)}">{E(STATUS[st][0])}</span>'


def nice_max(v):
    if v <= 0:
        return 1
    p = 10 ** math.floor(math.log10(v))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if m * p >= v:
            return m * p
    return 10 * p


def fmt(v, digits):
    return f"{v:.{digits}f}"


# ---------------------------------------------------------------- cards
def cards(spec):
    out = ['<div class="rv-cards">']
    for c in spec["cards"]:
        facts = "".join(f"<li>{E(f)}</li>" for f in c.get("facts", []))
        out.append(
            '<article class="rv-card">'
            f'<p class="rv-card-rank">{E(c["rank"])}</p>'
            f'<h3>{E(c["name"])} {badge(c["verdict"])}</h3>'
            f'<p class="rv-card-why">{E(c["why"])}</p>'
            + (f'<ul class="rv-facts">{facts}</ul>' if facts else "")
            + (f'<p class="rv-card-caveat">{E(c["caveat"])}</p>' if c.get("caveat") else "")
            + "</article>")
    out.append("</div>")
    if spec.get("note"):
        out.append(f'<p class="rv-cards-note">{spec["note"]}</p>')
    return "\n".join(out)


# ---------------------------------------------------------------- funnel
def _fn_chip(name, note="", cls=""):
    return (f'<span class="rv-fn-chip{" " + cls if cls else ""}">{E(name)}'
            + (f"<small>{E(note)}</small>" if note else "") + "</span>")


def funnel(spec):
    """候補の絞り込み図。1行 = 1条件で「条件 | 残りの件数 | この条件で外れた手法」を並べる。
    外れた手法は品質上位(key)だけをチップで出し、残りは「ほかN件」(名前はツールチップ)にまとめる。"""
    st = spec["stages"]
    top = st[0]["count"]
    hd = spec.get("headers", ["条件(上から順に課す)", "残り", "この条件で外れた手法"])
    o = ['<figure class="rv-fig rv-funnel">']
    if spec.get("title"):
        o.append(f'<p class="rv-fn-title" lang="ja">{E(spec["title"])}</p>')
    leg = []
    if spec.get("key_label"):
        leg.append(f'<span>{_fn_chip("手法")}{E(spec["key_label"])}</span>')
    if any(r.get("emphasis") for r in spec.get("result", [])):
        leg.append(f'<span>{_fn_chip("手法", cls="em")}{E(spec.get("emphasis_label", "推奨候補(冒頭のカード)"))}</span>')
    if leg:
        o.append('<p class="rv-fn-legend" aria-hidden="true">' + "".join(leg) + "</p>")
    o.append(f'<ol class="rv-fn" aria-label="{E(spec.get("aria_label", spec.get("title", "")))}">')
    o.append('<li class="rv-fn-head" aria-hidden="true">' + "".join(f"<span>{E(h)}</span>" for h in hd) + "</li>")
    for i, s in enumerate(st):
        drop = ""
        if i:
            dl = s.get("dropped", [])
            n = st[i - 1]["count"] - s["count"]
            if n != len(dl):  # 件数と名前の数が合わないのは数え間違い
                print(f'warn: 「{s["label"]}」で外れた件数 {n} と dropped の数 {len(dl)} が合わない', file=sys.stderr)
            keys = [d for d in dl if isinstance(d, dict) and d.get("key")]
            rest = [d if isinstance(d, str) else d["name"] for d in dl if d not in keys]
            drop = f'<span class="rv-fn-out">−{n}</span>' + "".join(_fn_chip(d["name"], d.get("note", "")) for d in keys)
            if rest:
                drop += f'<span class="rv-fn-rest" data-tip="{E("、".join(rest))}">{f"ほか{len(rest)}件" if keys else spec.get("no_key_label", "品質上位なし")}</span>'
            if s.get("drop_note"):
                drop += f'<span class="rv-fn-dnote">{E(s["drop_note"])}</span>'
        last = i == len(st) - 1
        o.append(f'<li class="rv-fn-stage{" rv-fn-last" if last else ""}"><span class="rv-fn-label">{E(s["label"])}</span>'
                 f'<span class="rv-fn-track"><span class="rv-fn-bar" style="--f:{s["count"] / top:.3f}"></span>'
                 f'<span class="rv-fn-n">{s["count"]}</span></span><span class="rv-fn-drop">{drop}</span></li>')
    res = spec.get("result", [])
    if res:
        if len(res) != st[-1]["count"]:
            print(f'warn: result の数 {len(res)} が最後の段の件数 {st[-1]["count"]} と合わない', file=sys.stderr)
        o.append(f'<li class="rv-fn-result"><span class="rv-fn-label">{E(spec.get("result_label", f"残った{len(res)}件"))}</span>'
                 '<span class="rv-fn-res">' + "".join(_fn_chip(r["name"], r.get("note", ""), "em" if r.get("emphasis") else "") for r in res)
                 + "</span></li>")
    o.append("</ol>")
    if spec.get("note"):
        o.append(f'<p class="rv-fn-note">{spec["note"]}</p>')
    if spec.get("caption"):
        o.append(f'<figcaption>{spec["caption"]}</figcaption>')
    o.append("</figure>")
    return "\n".join(o)


# ---------------------------------------------------------------- position
def position(spec):
    """縦 = 商用判定の行、横 = 1つの評価プロトコルの1指標。指標のない手法は右の「共通評価なし」列に並べる。"""
    W, LX, PX0, PX1, NX0, NX1 = 1080, 14, 150, 690, 724, 1066
    lo, hi = spec["domain"]
    better_low = spec.get("lower_is_better", True)

    def xv(v):  # 良い方を右に置く
        t = (v - lo) / (hi - lo)
        return PX1 - t * (PX1 - PX0) if better_low else PX0 + t * (PX1 - PX0)

    rows = spec["rows"]
    items = spec["items"]
    # layout rows: height grows with the wrapped "no metric" column
    layout = []
    y = 34
    for r in rows:
        noval = [it for it in items if it["row"] == r["id"] and it.get("value") is None]
        x, lines, placed = NX0 + 10, 0, []
        for it in noval:
            w = 14 + tw(it["label"], 11.5) + 16
            if x + w > NX1 and placed:
                x, lines = NX0 + 10, lines + 1
            placed.append((it, x, lines))
            x += w
        h = max(60, 26 + (lines + 1) * 20)
        layout.append((r, y, h, placed))
        y += h
    axis_y = y + 4
    H = axis_y + 44

    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{E(spec.get("aria_label", ""))}">']
    o.append(f'<text class="rv-txt-2" x="{PX0}" y="20">{E(spec["axis_title"])}</text>')
    o.append(f'<text class="rv-txt-2" x="{NX0+10}" y="20">{E(spec.get("noval_title", "共通評価なし"))}</text>')
    step = spec.get("tick_step") or nice_max((hi - lo) / 4)
    t = lo
    while t <= hi + 1e-9:
        tx = xv(t)
        o.append(f'<line class="rv-grid" x1="{tx:.1f}" x2="{tx:.1f}" y1="30" y2="{axis_y}"/>')
        o.append(f'<text class="rv-axis-txt" x="{tx:.1f}" y="{axis_y+16}" text-anchor="middle">{t:g}</text>')
        t += step
    o.append(f'<line class="rv-axis" x1="{PX0}" x2="{PX1}" y1="{axis_y}" y2="{axis_y}"/>')
    o.append(f'<text class="rv-txt-2" x="{PX1}" y="{axis_y+34}" text-anchor="end">良い →</text>')
    o.append(f'<line class="rv-sep" x1="{NX0}" x2="{NX0}" y1="28" y2="{axis_y}"/>')

    for i, (r, ry, rh, placed) in enumerate(layout):
        if i % 2 == 0:
            o.append(f'<rect class="rv-row-band" x="8" y="{ry}" width="{W-16}" height="{rh}"/>')
        cy = ry + 30
        sym = STATUS[r["status"]][1]
        o.append(f'<text class="rv-row-label {E(r["status"])}" x="{LX}" y="{cy+4}">{E(sym)} {E(r["label"])}</text>')
        # valued points: label above / below alternately when crowded
        pts = sorted([it for it in items if it["row"] == r["id"] and it.get("value") is not None],
                     key=lambda it: xv(it["value"]))
        last_up = last_dn = -1e9
        for it in pts:
            px = xv(it["value"])
            em = it.get("emphasis")
            w = tw(it["label"], 12)
            up = (px - w / 2) > last_up + 6
            if up:
                ly, last_up = cy - 11, px + w / 2
            else:
                ly, last_dn = cy + 21, px + w / 2
            anchor = "middle"
            lx = px
            if px + w / 2 > PX1 + 20:
                anchor, lx = "end", px + 6
            tip = f'{it["label"]}: {spec["metric_name"]} {it["value"]:g} / {STATUS[r["status"]][0]}'
            if it.get("note"):
                tip += f' / {it["note"]}'
            o.append(f'<g data-tip="{E(tip)}"><circle class="rv-hit" cx="{px:.1f}" cy="{cy}" r="12"/>'
                     f'<circle class="{"rv-dot-em" if em else "rv-dot"}" cx="{px:.1f}" cy="{cy}" r="{7 if em else 6}"/>'
                     f'<text class="{"rv-txt-em" if em else "rv-txt"}" x="{lx:.1f}" y="{ly}" text-anchor="{anchor}">{E(it["label"])}</text></g>')
        for it, x, line in placed:
            em = it.get("emphasis")
            yy = ry + 24 + line * 20
            tip = f'{it["label"]}: {spec["metric_name"]}の報告なし / {STATUS[r["status"]][0]}'
            if it.get("note"):
                tip += f' / {it["note"]}'
            o.append(f'<g data-tip="{E(tip)}"><rect class="rv-hit" x="{x-2}" y="{yy-12}" width="{14 + tw(it["label"], 11.5) + 6:.1f}" height="20"/>'
                     f'<circle class="{"rv-dot-em" if em else "rv-dot"}" cx="{x+5}" cy="{yy-4}" r="{5 if em else 4}"/>'
                     f'<text class="{"rv-txt-em" if em else "rv-txt"}" x="{x+14}" y="{yy}" style="font-size:11.5px">{E(it["label"])}</text></g>')
    o.append("</svg>")
    cap = spec.get("caption", "")
    legend = ('<div class="rv-legend" aria-hidden="true">'
              '<span><svg width="14" height="14" viewBox="0 0 14 14"><circle class="rv-dot-em" cx="7" cy="7" r="5"/></svg>'
              f'{E(spec.get("emphasis_label", "推奨候補"))}</span>'
              '<span><svg width="14" height="14" viewBox="0 0 14 14"><circle class="rv-dot" cx="7" cy="7" r="5"/></svg>その他</span></div>')
    return ('<figure class="rv-fig rv-position">\n<div class="rv-scroll" style="--min:900px"><div style="min-width:900px">\n'
            + "\n".join(o) + "\n</div></div>\n" + legend + (f"\n<figcaption>{cap}</figcaption>" if cap else "") + "\n</figure>")


# ---------------------------------------------------------------- matrix
# 総合判定とは別に確認する利用条件の列。読み上げ用のラベルだけ判定と言い換える
CHECK_LABEL = {"ok": "制限なし", "cond": "条件付き", "ng": "禁止", "unk": "不明", "na": "該当なし"}


def _status_cell(c, labels):
    parts = c["text"] if isinstance(c["text"], list) else [c["text"]]
    sts = c["status"] if isinstance(c["status"], list) else [c["status"]] * len(parts)
    worst = max(sts, key=lambda s: ["na", "ok", "cond", "unk", "ng"].index(s))
    if parts == ["—"]:  # 層が存在しない(コードなしで重みだけ等)
        return '<td class="rv-c na"><span class="rv-sym">—</span><span class="rv-vh">該当なし</span></td>'
    inner = "<br>".join(
        f'<span class="rv-sym" aria-hidden="true">{STATUS[s][1]}</span><span class="rv-vh">{labels[s]}:</span>{E(t)}'
        for t, s in zip(parts, sts))
    return f'<td class="rv-c {worst}">{inner}</td>'


def matrix(spec):
    """行 = 手法、列 = 判定に使う層(コード / 重み / ベースモデル)+ 総合判定 + 利用条件の確認列 + 参考列。"""
    layers = spec.get("layers", [["code", "コード"], ["weights", "重み"], ["base", "ベースモデル"]])
    checks = spec.get("checks", [["outputs", "出力の学習利用"]])
    extra = spec.get("extra", [["data", "追加学習データ(参考)"], ["maint", "保守状況"], ["refs", "根拠"]])
    head = (f"<th>名称</th>" + "".join(f"<th>{E(h)}</th>" for _, h in layers) + "<th>総合判定</th>"
            + "".join(f"<th>{E(h)}</th>" for _, h in checks) + "".join(f"<th>{E(h)}</th>" for _, h in extra))
    o = [f'<div class="table-wrap"><table class="rv-matrix">', f"<thead><tr>{head}</tr></thead><tbody>"]
    ncol = 2 + len(layers) + len(checks) + len(extra)
    labels = {k: v[0] for k, v in STATUS.items()}
    for g in spec["groups"]:
        if g.get("title"):
            o.append(f'<tr><td colspan="{ncol}" class="grp">{E(g["title"])}</td></tr>')
        for r in g["rows"]:
            cells = "".join(_status_cell(r.get(key) or {"text": "—", "status": "na"}, labels) for key, _ in layers)
            # 確認列が空のままだと「確認済み」に見えるので、未記入は「未確認」と出す
            chk = "".join(_status_cell(r.get(key) or {"text": "未確認", "status": "unk"}, CHECK_LABEL) for key, _ in checks)
            ex = []
            for key, _ in extra:
                v = r.get(key, "")
                ex.append(f'<td class="{"rv-data" if key == "data" else ""}">{v if key == "refs" else E(v)}</td>')
            em = r.get("emphasis")
            name = E(r["name"]) + (f'<span class="rv-pick">{E(r.get("pick_label", spec.get("pick_label", "推奨")))}</span>' if em else "")
            o.append(f'<tr{" class=\"rv-em\"" if em else ""}><td class="wide-name">{name}</td>{cells}<td>{badge(r["verdict"])}</td>{chk}{"".join(ex)}</tr>')
    o.append("</tbody></table></div>")
    if checks:
        leg = [("ok", "商用可 / 制限なし"), ("cond", "条件付き"), ("ng", "商用不可 / 禁止"), ("unk", "不明")]
    else:
        leg = [(k, STATUS[k][0]) for k in ("ok", "cond", "ng", "unk")]
    o.append('<div class="rv-legend">' + "".join(f'<span><i class="{k}">{STATUS[k][1]}</i>{t}</span>' for k, t in leg)
             + '<span><i>—</i>該当なし</span></div>')
    return "\n".join(o)


# ---------------------------------------------------------------- bars
def _rank_rows(rows, lower):
    """値の良い順に並べ、同値は同じ順位にする。戻り値は [(rank, row)]。"""
    vals = sorted([r for r in rows if r.get("value") is not None], key=lambda r: r["value"] if lower else -r["value"])
    out, prev, rank = [], None, 0
    for i, r in enumerate(vals, 1):
        if r["value"] != prev:
            rank, prev = i, r["value"]
        out.append((rank, r))
    return out


def bars(spec):
    """1つの評価プロトコルを1つの枠にまとめる: 見出し(この表の主張)・評価条件・指標ごとの横棒・凡例・数値表。

    行の "emphasis": true(推奨候補)を強調色にし、各指標の最良値は太字にする。emphasis が無ければ最良値を強調色にする。
    推奨候補が載っていない表では "emphasize_best": false にして、強調色を使わない(強調色は推奨候補だけに使う)。
    行の "verdict"(ok/cond/ng/unk/na)は手法名の左に記号で出す(色だけに頼らない)。
    """
    any_em = any(r.get("emphasis") for p in spec["panels"] for r in p["rows"])
    any_v = any(r.get("verdict") for p in spec["panels"] for r in p["rows"])
    panels = []
    for p in spec["panels"]:
        lower = p.get("lower_is_better", True)
        digits = p.get("digits", 1)
        rows = p["rows"]
        vals = [r["value"] for r in rows if r.get("value") is not None]
        best = (min(vals) if lower else max(vals)) if vals else None
        rows = sorted(rows, key=lambda r: (r.get("value") is None, (r["value"] if lower else -r["value"]) if r.get("value") is not None else 0))
        VM = 16 if any_v else 0
        LW = max(tw(r["label"], 12) for r in rows) + 18 + VM
        W, X0, RH, BH, TOP = 380, LW, 24, 14, 6
        X1 = W - 48
        vmax = nice_max(max(vals) if vals else 1)
        H = TOP + RH * len(rows) + 26
        sx = lambda v: X0 + (X1 - X0) * v / vmax
        o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{E(p["title"])}">']
        for t in (0, vmax / 2, vmax):
            o.append(f'<line class="rv-grid" x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="{TOP}" y2="{TOP + RH*len(rows)}"/>')
            o.append(f'<text class="rv-axis-txt" x="{sx(t):.1f}" y="{H-8}" text-anchor="middle">{t:g}</text>')
        for i, r in enumerate(rows):
            y = TOP + i * RH
            cy = y + RH / 2
            v = r.get("value")
            em = r.get("emphasis") if any_em else (spec.get("emphasize_best", True) and v is not None and v == best)
            vt = r.get("verdict")
            tip = f'{r["label"]}: {p["metric"]} {fmt(v, digits) if v is not None else "報告なし"}'
            if vt:
                tip += f' / {STATUS[vt][0] if vt != "na" else "実装なし・対象外"}'
            if r.get("note"):
                tip += f' / {r["note"]}'
            g = [f'<g data-tip="{E(tip)}"><rect class="rv-hit" x="0" y="{y}" width="{W}" height="{RH}"/>',
                 f'<text class="{"rv-txt-em" if em else "rv-txt"}" x="{X0-8-VM}" y="{cy+4:.1f}" text-anchor="end">{E(r["label"])}</text>']
            if vt:
                g.append(f'<text class="rv-vmark {E(vt)}" x="{X0-12}" y="{cy+4:.1f}" text-anchor="middle">{STATUS[vt][1]}</text>')
            if v is None:
                g.append(f'<text class="rv-txt-2" x="{X0+4}" y="{cy+4:.1f}">—</text>')
            else:
                w = max(sx(v) - X0, 1)
                rr = min(4, w / 2)
                yb = cy - BH / 2
                cls = "rv-bar-best" if em else "rv-bar"
                g.append(f'<path class="{cls}" d="M{X0} {yb:.1f}h{w-rr:.1f}a{rr} {rr} 0 0 1 {rr} {rr}v{BH-2*rr}a{rr} {rr} 0 0 1 -{rr} {rr}h-{w-rr:.1f}z"/>')
                g.append(f'<text class="{"rv-txt-em" if v == best else "rv-txt-2"}" x="{X0 + w + 5:.1f}" y="{cy+4:.1f}">{fmt(v, digits)}</text>')
            g.append("</g>")
            o.append("".join(g))
        o.append(f'<line class="rv-axis" x1="{X0}" x2="{X0}" y1="{TOP}" y2="{TOP + RH*len(rows)}"/>')
        o.append("</svg>")
        direction = "低いほど良い" if lower else "高いほど良い"
        panels.append(f'<div class="rv-panel"><p class="rv-panel-title">{E(p["title"])}<span>{direction}</span></p>' + "\n".join(o) + "</div>")

    head = ""
    if spec.get("title") or spec.get("tag"):
        tag = f'<span class="rv-tag">{E(spec["tag"])}</span>' if spec.get("tag") else ""
        head = (f'<div class="rv-bars-head">{tag}<div>'
                + (f'<p class="rv-bars-claim" lang="ja">{E(spec["title"])}</p>' if spec.get("title") else "")
                + (f'<p class="rv-bars-meta">{spec["meta"]}</p>' if spec.get("meta") else "") + "</div></div>")
    key = []
    if any_em:
        key.append(f'<span><i class="sw"></i>{E(spec.get("emphasis_label", "推奨候補"))}</span>')
        key.append('<span><i class="sw base"></i>その他</span>')
        key.append('<span>太字の値 = 各指標の最良</span>')
    if any_v:
        used = [k for k in ("ok", "cond", "ng", "unk", "na") if any(r.get("verdict") == k for p_ in spec["panels"] for r in p_["rows"])]
        key += [f'<span><i class="{k}">{STATUS[k][1]}</i>{"実装なし・対象外" if k == "na" else STATUS[k][0]}</span>' for k in used]
    keyhtml = ('<p class="rv-bars-key" aria-hidden="true">' + "".join(key) + "</p>") if key else ""
    cap = spec.get("caption", "")
    det = ""
    if spec.get("details_html"):
        det = (f'<details class="rv-details"><summary>{E(spec.get("details_label", "全指標の数値表を表示"))}</summary>\n'
               f'{spec["details_html"]}\n</details>')
    fid = f' id="{E(spec["id"])}"' if spec.get("id") else ""
    cls = "rv-fig rv-bars" if head else "rv-fig"
    return (f'<figure class="{cls}"{fid}>\n{head}\n<div class="rv-panels">\n' + "\n".join(panels) + "\n</div>\n" + keyhtml
            + (f"\n<figcaption>{cap}</figcaption>" if cap else "") + (f"\n{det}" if det else "") + "\n</figure>")


# ---------------------------------------------------------------- qsum
def qsum(spec):
    """定量比較の要点: 表(評価プロトコル)ごとに、主指標の最良と、各候補の順位を帯で見せる。

    spec["tables"] の各要素は bars の spec(ファイルパスか辞書)と、使う panel の番号を持つ。順位は値から計算する。
    """
    import os
    cands = spec["candidates"]
    rows_html = []
    for t in spec["tables"]:
        b = t["bars"]
        if isinstance(b, str):
            with open(os.path.join(spec.get("base_dir", "."), b), encoding="utf-8") as f:
                b = json.load(f)
        p = b["panels"][t.get("panel", 0)]
        lower = p.get("lower_is_better", True)
        ranked = _rank_rows(p["rows"], lower)
        n = len(ranked)
        top_rank, top = ranked[0]
        bv = top.get("verdict")
        bmark = f'<span class="rv-sym {E(bv)}">{STATUS[bv][1]}</span>' if bv else ""
        cells = []
        for c in cands:
            hit = next(((rk, r) for rk, r in ranked if r["label"] == c["name"]), None)
            cls = "em" if c.get("emphasis") else ""
            if hit is None:
                cells.append(f'<td class="{cls}"><span class="rv-q-none">この表になし</span></td>')
                continue
            rk, r = hit
            strip = "".join(f'<i class="{"on" if i == rk else ""}"></i>' for i in range(1, n + 1))
            cells.append(f'<td class="{cls}"><span class="rv-rank"><span class="rv-rank-strip" aria-hidden="true">{strip}</span>'
                         f'<span><b>{rk}位</b> / {n}</span><small>{fmt(r["value"], p.get("digits", 1))}</small></span></td>')
        link = f'<a class="rv-tag" href="#{E(b["id"])}">{E(b.get("tag", ""))}</a>' if b.get("id") else f'<span class="rv-tag">{E(b.get("tag", ""))}</span>'
        rows_html.append(
            f'<tr><td>{link}</td><td>{E(t.get("protocol", ""))}<div class="rv-q-meta">{E(t.get("measured_by", ""))}</div></td>'
            f'<td>{E(p["metric"])}{"↓" if lower else "↑"}</td>'
            f'<td class="rv-q-best">{bmark}{E(top["label"])}<b>{fmt(top["value"], p.get("digits", 1))}</b></td>' + "".join(cells) + "</tr>")
    head = ("<thead><tr><th>表</th><th>評価データ・計測</th><th>主指標</th><th>最良</th>"
            + "".join(f'<th class="cand{" em" if c.get("emphasis") else ""}">'
                      + (f'<span class="rv-sym {E(c["verdict"])}">{STATUS[c["verdict"]][1]}</span>' if c.get("verdict") else "")
                      + f'{E(c["name"])}の順位</th>' for c in cands) + "</tr></thead>")
    title = f'<p class="rv-qsum-title" lang="ja">{E(spec["title"])}</p>' if spec.get("title") else ""
    note = f'<p class="rv-q-note">{spec["note"]}</p>' if spec.get("note") else ""
    return (f'<figure class="rv-fig rv-qsum">\n{title}\n<div class="table-wrap"><table>{head}<tbody>\n' + "\n".join(rows_html)
            + f"\n</tbody></table></div>\n{note}\n</figure>")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--css"]:
        print(CSS)
    elif a == ["--js"]:
        print(JS)
    elif len(a) == 2 and a[0] in ("cards", "funnel", "position", "matrix", "bars", "qsum"):
        import os
        with open(a[1], encoding="utf-8") as f:
            spec = json.load(f)
        if a[0] == "qsum":
            spec.setdefault("base_dir", os.path.dirname(os.path.abspath(a[1])))
        print(globals()[a[0]](spec))
    else:
        sys.exit(__doc__)
