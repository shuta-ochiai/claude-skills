#!/usr/bin/env python3
"""レポートの表示確認を1回で行う: ライト全体・ダーク冒頭・スマホ幅(400px)を撮り、読める大きさに区切る。
スマホ幅では、横スクロールの容器(overflow-x: auto など)の外ではみ出している要素も検出する。

使い方:
  python render_check.py report.html [--out DIR]
  python render_check.py --fragment timeline.html --head head.html [--out DIR]   # 部品だけを確認する

出力: DIR/light_01.png …(1350px ごと)、dark_01.png、dark_02.png、phone_01.png …、overflow.txt。
撮った画像は Read で開いて目視する(重なり・はみ出し・幅不足・ダークでの読みにくさ)。
Artifact 用のファイル(<!doctype> の無い断片)はそのまま渡してよい。確認用に doctype と viewport を補う。
Chrome は macOS の既定の場所か、環境変数 CHROME を使う。画像の区切りには Pillow を使い、無ければ全体の1枚だけを出す。
"""
import argparse
import json
import os
import re
import subprocess
import sys

CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
SEG = 1350
PROBE = """<script>
addEventListener('load', () => setTimeout(() => {
  const W = document.documentElement.clientWidth, bad = [];
  for (const el of document.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect();
    if (!r.width || r.right <= W + 1) continue;
    // 容器で切られているか。absolute / fixed の要素は、容器が自分の包含ブロック(最も近い positioned 祖先)か
    // その祖先であるときだけ切られる。そうでなければ容器の外にはみ出してページを広げる。
    const pos = getComputedStyle(el).position;
    let p = el.parentElement, clipped = false, positioned = null;
    while (p && p !== document.body) {
      const cs = getComputedStyle(p);
      const ox = cs.overflowX;
      if (pos === 'fixed') break;
      if ((ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip') &&
          (pos !== 'absolute' || positioned !== null || cs.position !== 'static')) { clipped = true; break; }
      if (positioned === null && cs.position !== 'static') positioned = p;
      p = p.parentElement;
    }
    if (!clipped) {
      const cls = typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\\s+/)[0] : '';
      bad.push(el.tagName.toLowerCase() + cls + ' (right=' + Math.round(r.right) + ', text="' +
               (el.textContent || '').trim().slice(0, 30) + '")');
      if (bad.length >= 10) break;
    }
  }
  parent.postMessage({scrollWidth: document.documentElement.scrollWidth, width: W, bad}, '*');
}, 400));
</script>"""


def wrap(body, dark=False, probe=False):
    if re.match(r"\s*<!doctype", body, re.I):
        page = body
        if dark:
            page = re.sub(r"<html", lambda m: m.group(0) + ' data-theme="dark"', page, count=1, flags=re.I)
    else:
        theme = ' data-theme="dark"' if dark else ""
        page = ('<!doctype html><html lang="ja"' + theme + '><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1"></head><body>' + body + "</body></html>")
    if probe:
        page = (re.sub(r"</body>", lambda m: PROBE + m.group(0), page, count=1, flags=re.I)
                if "</body>" in page.lower() else page + PROBE)
    return page


def shoot(url, png, w, h, scale=1):
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                    f"--force-device-scale-factor={scale}", f"--window-size={w},{h}", f"--screenshot={png}", url],
                   capture_output=True, timeout=180)
    return os.path.exists(png)


def segment(png, prefix, crop_w=None, limit=None):
    try:
        from PIL import Image
    except ImportError:
        print("info: Pillow が無いので区切らずに1枚で出す", file=sys.stderr)
        return [png]
    im = Image.open(png).convert("RGB")
    W, H = im.size
    if crop_w:
        im = im.crop((0, 0, min(W, crop_w), H))
        W = im.size[0]
    bg = im.getpixel((W - 3, H - 3))
    end = H
    for y in range(H - 1, 0, -10):  # 最後に背景以外の画素がある行で止める
        if any(sum(abs(a - b) for a, b in zip(im.getpixel((x, y)), bg)) > 30 for x in range(0, W, 12)):
            end = min(H, y + 20)
            break
    outs = []
    for i, y in enumerate(range(0, end, SEG)):
        if limit and i >= limit:
            break
        p = f"{prefix}_{i + 1:02d}.png"
        im.crop((0, y, W, min(end, y + SEG))).save(p)
        outs.append(p)
    if end >= H - 20 and not limit:
        print(f"warn: {os.path.basename(png)} はページの途中で切れている可能性がある(--max-height を増やす)", file=sys.stderr)
    return outs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page", nargs="?")
    ap.add_argument("--fragment")
    ap.add_argument("--head", help="--fragment と一緒に使う <title>/<style> 部分")
    ap.add_argument("--out", default="render_check")
    ap.add_argument("--width", type=int, default=1200)
    ap.add_argument("--max-height", type=int, default=26000)
    ap.add_argument("--phone-height", type=int, default=7000)
    a = ap.parse_args()
    if not os.path.exists(CHROME):
        sys.exit(f"Chrome が見つからない: {CHROME}(環境変数 CHROME で指定する)")
    os.makedirs(a.out, exist_ok=True)
    out = os.path.abspath(a.out)
    if a.fragment:
        head = open(a.head, encoding="utf-8").read() if a.head else ""
        body = head + '<div class="page" style="max-width:1160px">' + open(a.fragment, encoding="utf-8").read() + "</div>"
    else:
        body = open(a.page, encoding="utf-8").read()

    files = {"light.html": wrap(body), "dark.html": wrap(body, dark=True), "probe.html": wrap(body, probe=True)}
    for name, txt in files.items():
        open(os.path.join(out, name), "w", encoding="utf-8").write(txt)
    phone = (f'<!doctype html><html><body style="margin:0;background:#888">'
             f'<iframe src="file://{out}/light.html" style="width:400px;height:{a.phone_height}px;border:0"></iframe></body></html>')
    probe_parent = ('<!doctype html><html><body><pre id="r">pending</pre>'
                    f'<iframe src="file://{out}/probe.html" style="width:400px;height:900px;border:0"></iframe>'
                    "<script>addEventListener('message', e => { document.getElementById('r').textContent = JSON.stringify(e.data); });"
                    "</script></body></html>")
    open(os.path.join(out, "phone.html"), "w").write(phone)
    open(os.path.join(out, "probe_parent.html"), "w").write(probe_parent)

    shots = []
    h = 1600 if a.fragment else a.max_height
    if shoot(f"file://{out}/light.html", f"{out}/light_full.png", a.width, h):
        shots += segment(f"{out}/light_full.png", f"{out}/light")
    if shoot(f"file://{out}/dark.html", f"{out}/dark_full.png", a.width, 2800):
        shots += segment(f"{out}/dark_full.png", f"{out}/dark", limit=2)
    if not a.fragment and shoot(f"file://{out}/phone.html", f"{out}/phone_full.png", 500, a.phone_height):
        shots += segment(f"{out}/phone_full.png", f"{out}/phone", crop_w=420, limit=5)

    report = "スマホ幅の検査: 部品だけの確認なので省略" if a.fragment else "スマホ幅の検査: 実行できなかった"
    if not a.fragment:
        r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
                            "--virtual-time-budget=8000", "--dump-dom", f"file://{out}/probe_parent.html"],
                           capture_output=True, text=True, timeout=180)
        m = re.search(r'<pre id="r">(.*?)</pre>', r.stdout, re.S)
        if m and m.group(1).strip().startswith("{"):
            d = json.loads(m.group(1).replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
            if d["bad"] or d["scrollWidth"] > d["width"] + 1:
                report = (f"スマホ幅(400px)ではみ出しあり: scrollWidth={d['scrollWidth']} > {d['width']}\n" +
                          "\n".join("  " + b for b in d["bad"]))
            else:
                report = "スマホ幅(400px): 横スクロールの容器の外にはみ出す要素なし"
    open(os.path.join(out, "overflow.txt"), "w").write(report)
    print(report)
    print("確認する画像:")
    for s in shots:
        print("  " + s)


if __name__ == "__main__":
    main()
