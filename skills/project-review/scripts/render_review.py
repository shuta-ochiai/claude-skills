#!/usr/bin/env python3
"""指摘 JSON (形は SKILL.md の Step 5) から確認用 HTML と投稿用 JSON を作り、stdout に一覧表を出す。"""

import argparse
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SEVERITIES = {"must": ("🔴", "Must"), "should": ("🟡", "Should"), "nit": ("🔵", "Nit")}
SEVERITY_ORDER = list(SEVERITIES)
CONTEXT = 4
EVIDENCE_CONTEXT = 2
MAX_EXCERPT = 40
TEMPLATE = Path(__file__).with_name("review_page.html")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.M)
LANGS = {
    ".py": "python", ".pyi": "python", ".ts": "typescript", ".tsx": "typescript", ".mts": "typescript",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".hh": "cpp", ".h": "cpp", ".c": "c",
    ".rs": "rust", ".go": "go", ".java": "java", ".kt": "kotlin", ".swift": "swift", ".cs": "csharp",
    ".yaml": "yaml", ".yml": "yaml", ".json": "json", ".toml": "ini", ".ini": "ini", ".cfg": "ini",
    ".sh": "bash", ".bash": "bash", ".zsh": "bash", ".md": "markdown", ".css": "css", ".scss": "scss",
    ".html": "xml", ".xml": "xml", ".sql": "sql", ".lua": "lua", ".rb": "ruby", ".php": "php",
}
SPECIAL_NAMES = {"Makefile": "makefile", "Dockerfile": "bash", "justfile": "makefile", "CMakeLists.txt": "plaintext"}


def git(root, *args):
    """git を実行して stdout を返す。失敗したら None。"""
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def lang_of(path):
    p = Path(path)
    return SPECIAL_NAMES.get(p.name) or LANGS.get(p.suffix.lower(), "plaintext")


def read_lines(root, rev, path):
    """rev があれば git show、無ければディスク上のファイルを行の list で返す。読めなければ None。"""
    if rev:
        out = git(root, "show", f"{rev}:{path}")
        return None if out is None else out.splitlines()
    p = Path(os.path.expanduser(path))
    if not p.is_absolute():
        p = Path(root) / p
    try:
        return p.read_text(errors="replace").splitlines()
    except OSError:
        return None


def changed_lines(root, merge_base, head, path, side):
    """差分で追加 (RIGHT) / 削除 (LEFT) された行番号の set。差分に出ない新規ファイルは "all"。"""
    out = git(root, "diff", "-U0", "--no-color", "--no-ext-diff", merge_base, *([head] if head else []), "--", path)
    if out is None:
        return set()
    if not out.strip():
        # 未追跡の新規ファイルは git diff に出ないので、base に無ければ全行を追加とみなす
        if side == "RIGHT" and git(root, "cat-file", "-e", f"{merge_base}:{path}") is None:
            return "all"
        return set()
    lines = set()
    for m in HUNK.finditer(out):
        start, count = (m.group(1), m.group(2)) if side == "LEFT" else (m.group(3), m.group(4))
        n = 1 if count is None else int(count)
        lines.update(range(int(start), int(start) + n))
    return lines


def excerpt(lines, start, end, ctx, marks, lang, sign="+"):
    """start-end の前後 ctx 行を切り出す。marks は差分の行 (set か "all")。"""
    lo = max(1, start - ctx)
    hi = min(len(lines), end + ctx)
    truncated = hi - lo + 1 > MAX_EXCERPT
    if truncated:
        hi = lo + MAX_EXCERPT - 1
    rows = [
        {"n": i, "text": lines[i - 1], "mark": marks == "all" or i in marks, "target": start <= i <= end}
        for i in range(lo, hi + 1)
    ]
    return {"lang": lang, "rows": rows, "truncated": truncated, "sign": sign}


def short_path(path):
    home = str(Path.home())
    return "~" + path[len(home):] if path.startswith(home) else path


def build_body(f, circle, heading):
    """GitHub に貼るコメント本文を SKILL.md の書式で組み立てる。"""
    first = f"**{circle} {heading}**\n{f['problem'].strip()}"
    if f.get("confirm"):
        first += f"\n**確認**: {f['confirm'].strip()}"
    last = f"**対応案**: {f['fix'].strip()}"
    if f.get("suggestion") is not None:
        last += "\n```suggestion\n" + f["suggestion"].rstrip("\n") + "\n```"
    elif f.get("code"):
        last += f"\n```{f['code'].get('lang', '')}\n" + f["code"]["text"].rstrip("\n") + "\n```"
    if f.get("same_as"):
        last += "\n同様の箇所: " + ", ".join(f"`{s}`" for s in f["same_as"])
    if f.get("cause"):
        last += "\n原因: " + ", ".join(f"`{c}`" for c in f["cause"]) + "（差分外）"
    return f"{first}\n\n{last}"


def shortstat(root, merge_base, head):
    out = git(root, "diff", "--shortstat", merge_base, *([head] if head else [])) or ""
    nums = {k: int(v) for v, k in re.findall(r"(\d+) (file|insertion|deletion)", out)}
    return {"files": nums.get("file", 0), "insertions": nums.get("insertion", 0), "deletions": nums.get("deletion", 0)}


def process(review):
    root = Path(os.path.expanduser(review.get("root") or ".")).resolve()
    top = git(root, "rev-parse", "--show-toplevel")
    if top is None:
        sys.exit(f"git リポジトリではありません: {root}")
    root = Path(top.strip())
    head = review.get("head") or None
    if head:
        head = (git(root, "rev-parse", head) or head).strip()
    merge_base = review.get("merge_base")
    if not merge_base:
        sys.exit("merge_base がありません (collect_diff.sh の merge-base を入れる)")
    merge_base = (git(root, "rev-parse", merge_base) or merge_base).strip()
    stats = review.get("stats") or shortstat(root, merge_base, head)
    repo = review.get("repo")

    findings = sorted(review["findings"], key=lambda f: SEVERITY_ORDER.index(f["severity"]))
    out = []
    for n, f in enumerate(findings, 1):
        circle, label = SEVERITIES[f["severity"]]
        heading = f["heading"].strip()
        if f.get("confirm") and not heading.startswith("要確認"):
            heading = "要確認: " + heading
        warnings = []
        item = {
            "n": n, "severity": f["severity"], "label": label, "circle": circle, "heading": heading,
            "problem": f["problem"], "confirm": f.get("confirm"), "fix": f["fix"],
            "suggestion": f.get("suggestion"), "code": f.get("code"),
            "same_as": f.get("same_as") or [], "cause": f.get("cause") or [],
            "note": f.get("note"), "body": build_body(f, circle, heading),
        }
        path = f.get("file")
        if path:
            side = "LEFT" if f.get("side") == "base" else "RIGHT"
            start = int(f["start"])
            end = int(f.get("end") or start)
            rev = merge_base if side == "LEFT" else head
            lines = read_lines(root, rev, path)
            lang = lang_of(path)
            item.update(file=path, start=start, end=end, side=side, lang=lang)
            if side == "LEFT":
                item["loc"] = f"{path} (削除行: base 側 L{start})"
            else:
                item["loc"] = f"{path}:{start}" + (f"-{end}" if end != start else "")
            if repo:
                sha = rev or "HEAD"
                rng = f"#L{start}" + (f"-L{end}" if end != start else "")
                item["url"] = f"https://github.com/{repo}/blob/{sha}/{path}{rng}"
            if lines is None:
                warnings.append(f"{path} を読めません (rev={rev or '作業ツリー'})")
            elif end > len(lines) or start < 1 or start > end:
                warnings.append(f"行番号 {start}-{end} がファイルの範囲 (1-{len(lines)}) の外です")
            else:
                marks = changed_lines(root, merge_base, head, path, side)
                item["excerpt"] = excerpt(lines, start, end, CONTEXT, marks, lang, "−" if side == "LEFT" else "+")
                item["old_lines"] = lines[start - 1 : end]
                target = set(range(start, end + 1))
                hit = len(target) if marks == "all" else len(target & marks)
                item["in_diff"] = "all" if hit == len(target) else "partial" if hit else "none"
                if hit == 0:
                    warnings.append("📍 の行が差分の変更行に含まれていません (インラインコメントを付けられない可能性があります)")
        else:
            item["loc"] = "(PR 全体へのコメント)"
        evidence = []
        for ev in f.get("evidence") or []:
            e = {"label": ev.get("label") or ev.get("path"), "note": ev.get("note"), "url": ev.get("url")}
            if ev.get("path") and ev.get("start"):
                ev_root = Path(os.path.expanduser(ev.get("root") or root))
                ev_lines = read_lines(ev_root, ev.get("rev"), ev["path"])
                s, t = int(ev["start"]), int(ev.get("end") or ev["start"])
                e["path"] = short_path(str(Path(os.path.expanduser(ev["path"])))) if not ev.get("rev") else ev["path"]
                e["range"] = f"{s}" + (f"-{t}" if t != s else "")
                if ev_lines is not None and 1 <= s <= t <= len(ev_lines):
                    e["excerpt"] = excerpt(ev_lines, s, t, EVIDENCE_CONTEXT, set(), lang_of(ev["path"]))
                else:
                    warnings.append(f"根拠 {ev['path']}:{e['range']} を読めません")
            evidence.append(e)
        item["evidence"] = evidence
        item["warnings"] = warnings
        out.append(item)

    return {
        "repo": repo, "pr": review.get("pr"), "pr_title": review.get("pr_title"), "pr_url": review.get("pr_url"),
        "head_branch": review.get("head_branch"), "base_branch": review.get("base_branch"),
        "head": head, "head_short": head[:8] if head else None, "merge_base": merge_base, "stats": stats,
        "overview": review.get("overview"),
        "rules": review.get("rules"), "excluded": review.get("excluded"), "unverified": review.get("unverified"),
        "counts": {s: sum(1 for f in out if f["severity"] == s) for s in SEVERITY_ORDER},
        "findings": out,
    }


def title_of(data):
    return f"PR #{data['pr']} レビュー案" if data.get("pr") else f"{data.get('head_branch') or 'ブランチ'} レビュー案"


def summary(data):
    """ターミナルに貼る一覧表 (markdown)。"""
    st = data["stats"]
    who = f"PR #{data['pr']} " if data.get("pr") else ""
    lines = [
        f"## レビュー結果: {who}{data.get('head_branch') or ''} → {data.get('base_branch') or ''}"
        f"（{st['files']} files, +{st['insertions']} / −{st['deletions']}）",
        "",
        " / ".join(f"{SEVERITIES[s][0]} {SEVERITIES[s][1]} {data['counts'][s]}" for s in SEVERITY_ORDER),
    ]
    if data["findings"]:
        lines += ["", "| # | 致命度 | 箇所 | 見出し |", "|---|---|---|---|"]
        for f in data["findings"]:
            loc = f["loc"]
            if f.get("file") and f.get("side") == "RIGHT":
                loc = Path(f["file"]).name + loc[len(f["file"]):]
            lines.append(f"| {f['n']} | {f['circle']} {f['label']} | {loc} | {f['heading'].replace('|', '｜')} |")
    tail = []
    if data.get("rules"):
        tail.append(f"適用した規約: {data['rules']}")
    if data.get("excluded"):
        tail.append(f"対象外: {data['excluded']}")
    if data.get("unverified"):
        tail.append(f"未確認: {data['unverified']}")
    if not data["findings"]:
        tail.insert(0, "指摘なし")
    if tail:
        lines += ["", " ／ ".join(tail)]
    return "\n".join(lines)


def comments(data):
    """投稿用: インラインコメントと PR 全体へのコメントに分けた JSON。"""
    inline, general = [], []
    for f in data["findings"]:
        if f.get("file"):
            c = {"n": f["n"], "path": f["file"], "line": f["end"], "side": f["side"], "body": f["body"]}
            if f["end"] != f["start"]:
                c.update(start_line=f["start"], start_side=f["side"])
            inline.append(c)
        else:
            general.append({"n": f["n"], "body": f["body"]})
    return {"repo": data["repo"], "pr": data["pr"], "commit_id": data["head"], "comments": inline, "general": general}


def review_payload(c, numbers):
    """gh api .../pulls/<PR>/reviews に渡す body (選んだ番号だけ、event=COMMENT)。"""
    picked = [x for x in c["comments"] if x["n"] in numbers]
    general = [x["body"] for x in c["general"] if x["n"] in numbers]
    payload = {"commit_id": c["commit_id"], "event": "COMMENT", "comments": [{k: v for k, v in x.items() if k != "n"} for x in picked]}
    if general:
        payload["body"] = "\n\n---\n\n".join(general)
    return payload


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("findings", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="HTML の出力先 (既定: <findings>.html)")
    ap.add_argument("--comments-out", type=Path, help="投稿用 JSON の出力先 (既定: <findings>.comments.json)")
    ap.add_argument("--standalone", action="store_true", help="doctype と charset を付け、ブラウザで直接開ける HTML にする")
    ap.add_argument("--payload", metavar="1,2,5|all", help="選んだ番号の review payload を <findings>.payload.json に書く")
    args = ap.parse_args()

    data = process(json.loads(args.findings.read_text()))
    out = args.out or args.findings.with_suffix(".html")
    comments_out = args.comments_out or args.findings.with_suffix(".comments.json")

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\u0021--")
    page = TEMPLATE.read_text().replace("__TITLE__", html.escape(title_of(data))).replace("/*__DATA__*/", payload)
    if args.standalone:
        # Artifact は公開時に骨組みを足すので、直接開くときだけ自前で付ける
        page = '<!doctype html><html lang="ja"><head><meta charset="utf-8">' \
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">' \
            f"<style>body{{margin:0}}</style></head><body>{page}</body></html>"
    out.write_text(page)
    c = comments(data)
    comments_out.write_text(json.dumps(c, ensure_ascii=False, indent=2))
    if args.payload:
        numbers = {f["n"] for f in data["findings"]} if args.payload == "all" else {int(x) for x in args.payload.split(",")}
        payload_out = args.findings.with_suffix(".payload.json")
        payload_out.write_text(json.dumps(review_payload(c, numbers), ensure_ascii=False, indent=2))
        print(f"payload: {payload_out}\n  gh api repos/{data['repo']}/pulls/{data['pr']}/reviews --method POST --input {payload_out}", file=sys.stderr)

    print(summary(data))
    print(f"\nhtml: {out}\ncomments: {comments_out}", file=sys.stderr)
    for f in data["findings"]:
        for w in f["warnings"]:
            print(f"警告 #{f['n']}: {w}", file=sys.stderr)


if __name__ == "__main__":
    main()
