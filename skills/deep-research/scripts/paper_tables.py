#!/usr/bin/env python3
"""arXiv HTML 版から論文の表を抜き出す。定量比較の材料集めと、系統図の milestone の数え上げに使う。

使い方:
  python paper_tables.py tables 2510.11712 [--only 1 3]      # 表の見出しと行を出力(--only で表番号を絞る)
  python paper_tables.py grep 2510.11712 FID FAED            # 語を含む表だけを出力
  python paper_tables.py count --names PanFusion,PAR,SMGD DiT360=2510.11712 SHERPA=2606.12213 ...
      # 各論文の表の「行の見出し」に、各手法名が何本の論文で現れるかを数える(自分自身は数えない)

取得した HTML は --cache(既定 ./arxiv_html)に保存し、2回目からは読み直さない。
HTML 版が無い論文(古い論文や TeX 変換の失敗)では、その旨を出して飛ばす。値は必ず原典の表と照合してから使う。
"""
import argparse
import os
import re
import sys
import time
import urllib.request
from html.parser import HTMLParser


class TableParser(HTMLParser):
    """ltx_table の figure ごとに (見出し, 行のリスト) を集める。数式は alttext で読む。"""

    def __init__(self):
        super().__init__()
        self.tables, self.fig, self.incap, self.skip = [], 0, False, 0
        self.capbuf, self.rows, self.row, self.cell, self.alt = [], None, None, None, ""

    def handle_starttag(self, t, a):
        a = dict(a)
        if t == "figure" and "ltx_table" in (a.get("class") or ""):
            self.fig += 1
            self.capbuf, self.rows = [], []
        elif t == "figcaption" and self.fig:
            self.incap = True
        elif t == "math":
            self.skip += 1
            self.alt = a.get("alttext", "")
        elif t == "tr" and self.rows is not None:
            self.row = []
        elif t in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_endtag(self, t):
        if t == "math":
            self.skip -= 1
            if self.cell is not None:
                self.cell.append(self.alt)
            elif self.incap:
                self.capbuf.append(self.alt)
        elif t == "figcaption":
            self.incap = False
        elif t in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None
        elif t == "tr" and self.row is not None:
            if self.rows is not None:
                self.rows.append(self.row)
            self.row = None
        elif t == "figure" and self.fig:
            self.fig -= 1
            if self.fig == 0:
                self.tables.append((re.sub(r"\s+", " ", "".join(self.capbuf)).strip(), self.rows or []))
                self.rows = None

    def handle_data(self, d):
        if self.skip:
            return
        if self.cell is not None:
            self.cell.append(d)
        elif self.incap:
            self.capbuf.append(d)


def fetch(aid, cache):
    os.makedirs(cache, exist_ok=True)
    p = os.path.join(cache, aid.replace("/", "_") + ".html")
    if os.path.exists(p) and os.path.getsize(p) > 2000:
        return open(p, encoding="utf-8", errors="ignore").read()
    for i in range(3):
        try:
            req = urllib.request.Request(f"https://arxiv.org/html/{aid}", headers={"User-Agent": "deep-research/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                s = r.read().decode("utf-8", "ignore")
            break
        except Exception as e:
            if i == 2:
                print(f"warn: {aid}: HTML 版を取得できない ({e})", file=sys.stderr)
                return ""
            time.sleep(5)
    if "ltx_table" not in s and "ltx_document" not in s:
        print(f"warn: {aid}: HTML 版が無いか変換に失敗している", file=sys.stderr)
        return ""
    open(p, "w", encoding="utf-8").write(s)
    time.sleep(1.5)
    return s


def tables_of(aid, cache):
    s = fetch(aid, cache)
    if not s:
        return []
    tp = TableParser()
    tp.feed(s)
    return tp.tables


def show(aid, tabs, only=None, words=None):
    for i, (cap, rows) in enumerate(tabs, 1):
        if only and i not in only:
            continue
        flat = cap + " " + " ".join(" ".join(r) for r in rows)
        if words and not all(re.search(re.escape(w), flat, re.I) for w in words):
            continue
        print(f"### {aid} T{i}: {cap[:400]}")
        for r in rows:
            print(" | ".join(r))
        print()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default="arxiv_html")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tables")
    t.add_argument("aid")
    t.add_argument("--only", type=int, nargs="*")
    g = sub.add_parser("grep")
    g.add_argument("aid")
    g.add_argument("words", nargs="+")
    c = sub.add_parser("count")
    c.add_argument("--names", required=True, help="カンマ区切りの手法名")
    c.add_argument("papers", nargs="+", help="Label=arXivID(Label は自分自身を数えないために使う)")
    a = ap.parse_args()

    if a.cmd == "tables":
        show(a.aid, tables_of(a.aid, a.cache), only=a.only)
    elif a.cmd == "grep":
        show(a.aid, tables_of(a.aid, a.cache), words=a.words)
    else:
        names = [n.strip() for n in a.names.split(",") if n.strip()]
        hits = {n: [] for n in names}
        for p in a.papers:
            label, _, aid = p.partition("=")
            heads = " ".join(" ".join(r[:2]) for _, rows in tables_of(aid, a.cache) for r in rows)
            for n in names:
                if n != label and re.search(r"(?<![A-Za-z0-9])" + re.escape(n) + r"(?![A-Za-z0-9])", heads):
                    hits[n].append(label)
        for n, v in sorted(hits.items(), key=lambda kv: -len(kv[1])):
            print(f"{n}\t{len(v)}\t{', '.join(v)}")


if __name__ == "__main__":
    main()
