#!/usr/bin/env python3
"""Copilot のレビューを依頼して待ち、未対応の指摘を出し、返信と resolve をする。

usage:
  copilot_review.py status      [--pr N]
  copilot_review.py request     [--pr N]
  copilot_review.py wait-review [--pr N] --since ISO8601 [--timeout 900]
  copilot_review.py wait-push   [--pr N] --from SHA [--timeout 1800]
  copilot_review.py reply       [--pr N] --comment-id ID --body TEXT
  copilot_review.py resolve     --thread-id ID

--pr を省くと現在ブランチの PR。
終了コード: 0 成功 / 1 エラー / 4 タイムアウト
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time

COPILOT = "copilot-pull-request-reviewer"  # GraphQL での login(REST では末尾に [bot] が付く)
EPOCH = "1970-01-01T00:00:00Z"

QUERY = """
query($owner: String!, $name: String!, $n: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $n) {
      number url headRefName headRefOid
      reviews(last: 50) { nodes { author { login } submittedAt commit { oid } body } }
      reviewThreads(first: 100) {
        nodes {
          id isResolved isOutdated path line originalLine
          comments(first: 50) { nodes { databaseId author { login } body url createdAt } }
        }
      }
    }
  }
}
"""


class Failure(Exception):
    pass


def sh(args: list[str]) -> str:
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        raise Failure(f"$ {' '.join(args[:4])} …\n{(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


def repo() -> tuple[str, str]:
    owner, name = sh(["gh", "repo", "view", "--json", "owner,name", "-q", '.owner.login + " " + .name']).split()
    return owner, name


def pr_number(arg: int | None) -> int:
    if arg:
        return arg
    try:
        return int(sh(["gh", "pr", "view", "--json", "number", "-q", ".number"]))
    except Failure:
        raise Failure("現在ブランチに PR がありません。--pr で番号を指定してください。") from None


def fetch(n: int) -> dict:
    owner, name = repo()
    out = sh(["gh", "api", "graphql", "-f", f"query={QUERY}", "-F", f"owner={owner}", "-F", f"name={name}", "-F", f"n={n}"])
    return json.loads(out)["data"]["repository"]["pullRequest"]


def copilot_reviews(pr: dict) -> list[dict]:
    return [r for r in pr["reviews"]["nodes"] if (r["author"] or {}).get("login") == COPILOT and r["submittedAt"]]


def summary_of(review: dict) -> str:
    body = review["body"] or ""
    verdict = next((ln.lstrip("# ").strip() for ln in body.splitlines() if ln.startswith("### ")), "")
    m = re.search(r"\*\*(\d+) open findings?\*\*", body)
    parts = [p for p in (verdict, f"{m.group(1)} open findings" if m else "") if p]
    return " / ".join(parts) or "(判定なし)"


def pending_request(n: int) -> bool:
    owner, name = repo()
    users = json.loads(sh(["gh", "api", f"repos/{owner}/{name}/pulls/{n}/requested_reviewers"]))["users"]
    return any("copilot" in u["login"].lower() for u in users)


def classify(pr: dict) -> tuple[list[dict], list[dict]]:
    """(未対応 = 最後のコメントが Copilot, 返信済みで未 resolve) の Copilot スレッド"""
    open_, answered = [], []
    for t in pr["reviewThreads"]["nodes"]:
        cs = t["comments"]["nodes"]
        if t["isResolved"] or not cs or (cs[0]["author"] or {}).get("login") != COPILOT:
            continue
        (open_ if (cs[-1]["author"] or {}).get("login") == COPILOT else answered).append(t)
    return open_, answered


def indent(text: str, pad: str = "    ") -> str:
    return "\n".join(pad + ln for ln in text.strip().splitlines())


def print_status(n: int) -> dict:
    pr = fetch(n)
    head = pr["headRefOid"]
    print(f"== PR #{pr['number']} {pr['headRefName']}  {pr['url']}")
    print(f"head: {head[:7]}")
    reviews = copilot_reviews(pr)
    if reviews:
        last = reviews[-1]
        on = last["commit"]["oid"] if last["commit"] else ""
        print(f"Copilot の最新レビュー: {on[:7]} に対して {last['submittedAt']}  {summary_of(last)}")
        if on != head:
            print(f"  ⚠ 現在の head ({head[:7]}) に対する Copilot のレビューはまだ無い")
    else:
        print("Copilot のレビュー: まだ無い")
    print(f"Copilot に依頼中: {'はい' if pending_request(n) else 'いいえ'}")
    print(f"since: {reviews[-1]['submittedAt'] if reviews else EPOCH}   # wait-review に渡す値")

    open_, answered = classify(pr)
    print(f"\n== 未対応の指摘 ({len(open_)})")
    for i, t in enumerate(open_, 1):
        c = t["comments"]["nodes"][0]
        line = t["line"] or t["originalLine"]
        outdated = " (outdated)" if t["isOutdated"] else ""
        print(f"[{i}] {t['path']}:{line}{outdated}  thread={t['id']} comment={c['databaseId']}")
        print(f"    {c['url']}")
        print(indent(c["body"]))
        for extra in t["comments"]["nodes"][1:]:
            print(f"    -- {extra['author']['login']}: " + extra["body"].strip().replace("\n", " ")[:200])
    if answered:
        print(f"\n== 返信済み・未 resolve ({len(answered)})(見送ったもの)")
        for t in answered:
            last = t["comments"]["nodes"][-1]["body"].strip().replace("\n", " ")
            print(f"- {t['path']}:{t['line'] or t['originalLine']}  返信: {last[:100]}")
    return pr


def cmd_request(n: int) -> None:
    reviews = copilot_reviews(fetch(n))
    since = reviews[-1]["submittedAt"] if reviews else EPOCH
    sh(["gh", "pr", "edit", str(n), "--add-reviewer", "@copilot"])
    print(f"Copilot にレビューを依頼しました(PR #{n})")
    print(f"since: {since}   # wait-review に渡す値")


def cmd_wait_review(n: int, since: str, timeout: int) -> int:
    deadline = time.time() + timeout
    while time.time() < deadline:
        reviews = copilot_reviews(fetch(n))
        if reviews and reviews[-1]["submittedAt"] > since:
            print_status(n)
            return 0
        time.sleep(20)
    print(f"⏱ {timeout // 60} 分待っても Copilot のレビューが届きませんでした(since {since})。")
    return 4


def cmd_wait_push(n: int, base: str, timeout: int) -> int:
    deadline = time.time() + timeout
    while time.time() < deadline:
        pr = json.loads(sh(["gh", "pr", "view", str(n), "--json", "headRefOid,headRefName"]))
        head = pr["headRefOid"]
        if not head.startswith(base) and not base.startswith(head):
            sh(["git", "fetch", "-q", "origin", pr["headRefName"]])
            print(f"push を検知: {base[:7]} → {head[:7]}")
            print(sh(["git", "log", "--oneline", f"{base}..{head}"]))
            local = sh(["git", "rev-parse", "HEAD"])
            if local != head:
                print(f"⚠ ローカルの HEAD ({local[:7]}) が PR の head と一致しない")
            dirty = sh(["git", "status", "--porcelain", "--untracked-files=no"])
            if dirty:
                print("⚠ 未コミットの変更が残っている:\n" + indent(dirty))
            return 0
        time.sleep(15)
    print(f"⏱ {timeout // 60} 分待っても push がありませんでした(head {base[:7]} のまま)。")
    return 4


def cmd_reply(n: int, comment_id: int, body: str) -> None:
    owner, name = repo()
    out = json.loads(sh(["gh", "api", "-X", "POST", f"repos/{owner}/{name}/pulls/{n}/comments/{comment_id}/replies",
                         "-f", f"body={body}"]))
    print(f"返信しました: {out['html_url']}")


def cmd_resolve(thread_id: str) -> None:
    q = "mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { thread { isResolved } } }"
    sh(["gh", "api", "graphql", "-f", f"query={q}", "-F", f"id={thread_id}"])
    print(f"resolve しました: {thread_id}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "request", "wait-review", "wait-push", "reply", "resolve"])
    ap.add_argument("--pr", type=int)
    ap.add_argument("--since")
    ap.add_argument("--from", dest="base")
    ap.add_argument("--timeout", type=int)
    ap.add_argument("--comment-id", type=int)
    ap.add_argument("--thread-id")
    ap.add_argument("--body")
    a = ap.parse_args()
    try:
        if a.cmd == "resolve":
            if not a.thread_id:
                raise Failure("--thread-id が必要です")
            cmd_resolve(a.thread_id)
            return 0
        n = pr_number(a.pr)
        if a.cmd == "status":
            print_status(n)
        elif a.cmd == "request":
            cmd_request(n)
        elif a.cmd == "wait-review":
            if not a.since:
                raise Failure("--since が必要です(request か status の出力にある値)")
            return cmd_wait_review(n, a.since, a.timeout or 900)
        elif a.cmd == "wait-push":
            if not a.base:
                raise Failure("--from が必要です(push 前の head の SHA)")
            return cmd_wait_push(n, a.base, a.timeout or 1800)
        elif a.cmd == "reply":
            if not (a.comment_id and a.body):
                raise Failure("--comment-id と --body が必要です")
            cmd_reply(n, a.comment_id, a.body)
        return 0
    except Failure as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
