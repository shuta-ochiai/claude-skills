#!/usr/bin/env python3
"""レポートの HTML を組み立てる: ページの基本 CSS + 部品の CSS、部品の差し込み、判定バッジ、脚注番号、出典一覧、ツールチップの JS。

使い方:
  python assemble_report.py --body body.html --refs refs.json --vis vis/ --title "短い名詞句" --out report.html
      [--arxiv-meta verify/arxiv.json] [--head 自前の head.html]

body.html に書けるもの:
  <!--VIS:name-->   vis/name.html を差し込む。無ければ vis/name.json から生成する
                    (name の先頭が cards / funnel / matrix / bars / qsum / position なら report_visuals.py、timeline なら lineage_timeline.py)
  ⟦key1,key2⟧      脚注。初出順に番号を振り、出典一覧と相互にリンクする(部品の中の ⟦⟧ も同じ)
  {{ok}} {{cond}} {{ng}} {{unk}}   判定バッジ
  {{REFS}}          出典一覧(<ol class="refs">)。無ければ末尾に置かない
  {{JS}}            ツールチップの JS。書かなければ </body> 相当の末尾に1回だけ足す

refs.json は key -> [著者, タイトル, 媒体・日付, URL] か、arXiv 論文なら {"arxiv": "2505.16862", "venue": "NeurIPS 2025"}。
後者は --arxiv-meta(verify_candidates.py の arxiv.json)から著者・タイトル・v1 の日付を埋める。
未定義の key は止めて知らせ、使われなかった key は一覧を出す。
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RV = os.path.join(HERE, "report_visuals.py")
TL = os.path.join(HERE, "lineage_timeline.py")
BADGE = {"ok": "商用可", "cond": "条件付き", "ng": "商用不可", "unk": "不明"}
KINDS = ("cards", "funnel", "matrix", "bars", "qsum", "position")


def run(args):
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"failed: {' '.join(args)}\n{r.stderr}")
    if r.stderr.strip():
        print(r.stderr.strip(), file=sys.stderr)
    return r.stdout


def component(name, vis):
    h, j = os.path.join(vis, name + ".html"), os.path.join(vis, name + ".json")
    if os.path.exists(j) and (not os.path.exists(h) or os.path.getmtime(j) > os.path.getmtime(h)):
        kind = name.split("_")[0]
        if kind == "timeline":
            out = run([TL, j])
        elif kind in KINDS:
            out = run([RV, kind, j])
        else:
            sys.exit(f"unknown component kind for {name} (name must start with timeline / {' / '.join(KINDS)})")
        open(h, "w", encoding="utf-8").write(out)
    if not os.path.exists(h):
        sys.exit(f"missing component: {h}")
    return open(h, encoding="utf-8").read().strip()


def author_short(names):
    if not names:
        return "—"
    n = names[0].strip()
    if "Team" in n:
        return n
    parts = n.split()
    s = f"{parts[-1]}, {'. '.join(p[0] for p in parts[:-1])}." if len(parts) > 1 else n
    return s + (" et al." if len(names) > 1 else "")


def resolve_refs(refs, meta):
    out = {}
    for k, v in refs.items():
        if isinstance(v, list):
            out[k] = v
        elif isinstance(v, dict) and v.get("arxiv"):
            m = meta.get(v["arxiv"])
            if not m or "error" in m:
                sys.exit(f"ref {k}: arXiv {v['arxiv']} is not in --arxiv-meta")
            t = re.sub(r"\$\^\{?\\circ\}?\$", "°", m["title"]).replace("$^2$", "²")
            venue = v.get("venue", "")
            out[k] = [v.get("authors") or author_short(m["authors"]), t,
                      f"{venue} / arXiv {m['published']}" if venue else f"arXiv {m['published']}", m["url"]]
        else:
            sys.exit(f"ref {k}: expected [authors, title, venue, url] or {{\"arxiv\": id}}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--body", required=True)
    ap.add_argument("--refs", required=True)
    ap.add_argument("--vis", default="vis")
    ap.add_argument("--title", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--arxiv-meta")
    ap.add_argument("--head", help="基本 CSS を差し替えるときの head(<title> と <style> の中身)")
    a = ap.parse_args()

    meta = json.load(open(a.arxiv_meta, encoding="utf-8")) if a.arxiv_meta else {}
    refs = resolve_refs(json.load(open(a.refs, encoding="utf-8")), meta)
    body = open(a.body, encoding="utf-8").read()
    if 'class="page"' not in body:  # ページの枠(最大幅・左右の余白・中央寄せ)が無ければ包む
        body = '<div class="page">\n' + body + '\n</div>'
    body = re.sub(r"<!--VIS:(\w+)-->", lambda m: component(m.group(1), a.vis), body)
    for k, v in BADGE.items():
        body = body.replace("{{" + k + "}}", f'<span class="badge {k}">{v}</span>')

    used, seen = [], set()

    def cite(m):
        out = []
        for k in [x.strip() for x in m.group(1).split(",")]:
            if k not in refs:
                sys.exit(f"unknown ref: {k}")
            if k not in used:
                used.append(k)
            n = used.index(k) + 1
            out.append(f'<a href="#ref-{n}" id="cite-{n}">{n}</a>' if k not in seen else f'<a href="#ref-{n}">{n}</a>')
            seen.add(k)
        return '<sup class="fn">' + ",".join(out) + "</sup>"

    body = re.sub(r"⟦([^⟧]+)⟧", cite, body)
    items = []
    for i, k in enumerate(used, 1):
        au, t, v, u = refs[k]
        au = (html.escape(au) + ". ") if au and au != "—" else ""
        items.append(f'<li id="ref-{i}">{au}“<a href="{html.escape(u)}">{html.escape(t)}</a>.” {html.escape(v)}. '
                     f'<a class="back" href="#cite-{i}" aria-label="本文へ戻る">↩</a></li>')
    body = body.replace("{{REFS}}", '<ol class="refs">\n' + "\n".join(items) + "\n</ol>")
    js = run([RV, "--js"])
    body = body.replace("{{JS}}", js) if "{{JS}}" in body else body + "\n" + js

    if a.head:
        head = open(a.head, encoding="utf-8").read()
    else:
        base = open(os.path.join(HERE, "..", "assets", "report-head.html"), encoding="utf-8").read()
        head = (base.replace("{{TITLE}}", html.escape(a.title)) + run([TL, "--css"]).strip() + "\n"
                + run([RV, "--css"]).strip() + "\n</style>\n")
    open(a.out, "w", encoding="utf-8").write(head + body)
    left = [k for k in refs if k not in used]
    print(f"wrote {a.out}: {len(used)} refs" + (f"; unused: {', '.join(left)}" if left else ""))
    if "⟦" in body or re.search(r"\{\{(ok|cond|ng|unk|REFS|JS)\}\}", body):
        print("warn: unresolved placeholders remain", file=sys.stderr)


if __name__ == "__main__":
    main()
