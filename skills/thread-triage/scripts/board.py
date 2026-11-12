#!/usr/bin/env python3
"""稼働中の Claude Code セッション(スレッド)の状況ボードを出す。読み取り専用。

~/.claude/sessions/*.json(セッション台帳)と、各セッションの transcript の末尾、
git の状態を読むだけで、何も書き込まず、他セッションにも何も送らない。
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
SESSIONS = os.path.join(HOME, ".claude", "sessions")
PROJECTS = os.path.join(HOME, ".claude", "projects")
TAIL_BYTES = 6 * 1024 * 1024
STALE_BUSY_SEC = 600


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except (ProcessLookupError, OSError):
        return False


def ancestors():
    """自分のプロセスの祖先 pid 一覧(自分のセッションを見分けるため)。"""
    out, pid = set(), os.getpid()
    while pid > 1:
        out.add(pid)
        try:
            with open(f"/proc/{pid}/stat") as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return out


def transcript_path(session_id):
    hits = glob.glob(os.path.join(PROJECTS, "*", f"{session_id}.jsonl"))
    return hits[0] if hits else None


def read_tail(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        if size > TAIL_BYTES:
            f.seek(size - TAIL_BYTES)
            f.readline()  # 途中から始まる行を捨てる
        return f.read().decode("utf-8", "replace").splitlines()


def digest(path):
    d = {"limit": None, "title": None, "prompt": None, "user_text": None, "last_text": None, "model": None, "prs": [], "mtime": None}
    if not path:
        return d
    d["mtime"] = os.path.getmtime(path)
    for line in read_tail(path):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        t = r.get("type")
        if t == "ai-title":
            d["title"] = r.get("aiTitle")
        elif t == "last-prompt":
            d["prompt"] = r.get("lastPrompt")
        elif t == "pr-link" and r.get("prNumber") not in d["prs"]:
            d["prs"].append(r.get("prNumber"))
        elif t == "user" and not r.get("isSidechain") and not r.get("isMeta"):
            c = r.get("message", {}).get("content")
            parts = [c] if isinstance(c, str) else [x.get("text", "") for x in (c or []) if isinstance(x, dict) and x.get("type") == "text"]
            txt = "\n".join(parts).strip()
            if txt and not txt.startswith("<"):
                d["user_text"] = txt
        elif t == "assistant" and not r.get("isSidechain"):
            msg = r.get("message", {})
            if msg.get("model") == "<synthetic>":
                # API が返せなかったときにクライアントが差し込む合成メッセージ。
                # レート制限なら、その後に本物の応答が出るまでは「制限で止まっている」とみなす。
                if r.get("error") == "rate_limit" or r.get("apiError") == "usage_limit_reached":
                    q = r.get("quotaLimits") or r.get("apiErrorParams", {}).get("rate_limit_info") or {}
                    d["limit"] = {"resets_at": q.get("resetsAt"), "type": q.get("rateLimitType"),
                                  "at": r.get("timestamp")}
                continue
            d["limit"] = None  # 本物の応答が出た = 再開済み
            d["model"] = msg.get("model") or d["model"]
            texts = [c.get("text", "") for c in msg.get("content", []) if c.get("type") == "text"]
            if any(x.strip() for x in texts):
                d["last_text"] = "\n".join(texts).strip()
    return d


def git_state(cwd):
    def run(*a):
        try:
            return subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    branch = run("rev-parse", "--abbrev-ref", "HEAD")
    dirty = len([x for x in run("status", "--porcelain").splitlines() if x])
    return branch, dirty


def one_line(s, n):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def age(sec):
    sec = max(0, int(sec))
    if sec < 90:
        return f"{sec}s"
    if sec < 5400:
        return f"{sec // 60}m"
    return f"{sec / 3600:.1f}h"


def collect(cwd_filter):
    me = ancestors()
    now = time.time()
    rows = []
    for p in glob.glob(os.path.join(SESSIONS, "*.json")):
        try:
            s = json.load(open(p))
        except (OSError, ValueError):
            continue
        if not alive(s.get("pid", -1)):
            continue
        if cwd_filter and os.path.realpath(s.get("cwd", "")) != os.path.realpath(cwd_filter):
            continue
        d = digest(transcript_path(s.get("sessionId")))
        branch, dirty = git_state(s.get("cwd", "."))
        in_status = now - s.get("statusUpdatedAt", 0) / 1000
        quiet = (now - d["mtime"]) if d["mtime"] else None
        text = d["last_text"] or ""
        tail = text.rstrip()[-200:]
        flags = []
        if s.get("pid") in me:
            flags.append("self")
        lim = d["limit"]
        if lim:
            due = lim["resets_at"] is None or lim["resets_at"] <= now
            when = time.strftime("%H:%M", time.localtime(lim["resets_at"])) if lim["resets_at"] else "?"
            flags.append("制限解除済み(再開待ち)" if due else f"制限中(解除 {when})")
        elif s.get("status") == "idle" and (tail.endswith(("?", "？")) or any(k in tail for k in ("承認", "よろしいですか", "どちら", "確認してください"))):
            flags.append("返答待ち?")
        if s.get("status") == "busy" and quiet is not None and quiet > STALE_BUSY_SEC:
            flags.append("停滞?")
        rows.append({
            "name": s.get("name"), "id": (s.get("sessionId") or "")[:6], "status": s.get("status"),
            "in_status": in_status, "quiet": quiet, "model": (d["model"] or "?").replace("claude-", ""),
            "cwd": s.get("cwd"), "branch": branch, "dirty": dirty, "prs": d["prs"],
            "limit": lim, "title": d["title"], "prompt": d["prompt"] or d["user_text"], "last_text": text, "flags": flags,
            "started": s.get("startedAt", 0) / 1000,
        })
    # 同じ作業ツリーを共有して同時に動いている組を検出する(編集の衝突リスク)
    for r in rows:
        peers = [o for o in rows if o is not r and o["cwd"] == r["cwd"] and o["branch"] == r["branch"] and o["status"] == "busy"]
        if r["status"] == "busy" and peers:
            r["flags"].append("同一ツリー共有")
    rows.sort(key=lambda r: (r["status"] != "idle", -r["started"]))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cwd", help="このディレクトリのセッションだけ出す")
    ap.add_argument("--limited", action="store_true",
                    help="レート制限で止まっているセッションだけを JSON で出す(自動再開用)")
    ap.add_argument("--json", action="store_true", help="JSON で出す")
    ap.add_argument("--chars", type=int, default=300, help="直近の発言を何文字出すか(既定 300)")
    a = ap.parse_args()
    rows = collect(a.cwd)
    if a.limited:
        now = time.time()
        out = []
        for r in rows:
            lim = r["limit"]
            if not lim:
                continue
            ra = lim["resets_at"]
            out.append({"name": r["name"], "self": "self" in r["flags"], "type": lim["type"],
                        "resets_at": ra, "resets_at_local": time.strftime("%m-%d %H:%M", time.localtime(ra)) if ra else None,
                        "due": ra is None or ra <= now, "hit_at": lim["at"],
                        "prompt": one_line(r["prompt"], 160)})
        json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
        print()
        return
    if a.json:
        json.dump(rows, sys.stdout, ensure_ascii=False, indent=1)
        print()
        return
    if not rows:
        print("稼働中のセッションはありません。")
        return
    print("| 名前 | 状態 | モデル | ブランチ(未コミット) | PR | タイトル | 印 |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        prs = ",".join(f"#{n}" for n in r["prs"]) or "-"
        br = f"{r['branch'] or '-'}({r['dirty']})"
        st = f"{r['status']} {age(r['in_status'])}"
        print(f"| {r['name']}{' (自分)' if 'self' in r['flags'] else ''} | {st} | {r['model']} | {br} | {prs} | {one_line(r['title'], 40)} | {' '.join(f for f in r['flags'] if f != 'self') or '-'} |")
    print()
    for r in rows:
        if "self" in r["flags"]:
            continue
        print(f"### {r['name']} [{r['id']}] — {r['status']}(最終出力 {age(r['quiet']) if r['quiet'] is not None else '?'} 前)")
        print(f"- 直近の指示: {one_line(r['prompt'], 160)}")
        print(f"- 直近の発言: {one_line(r['last_text'], a.chars)}")
        print()


if __name__ == "__main__":
    main()
