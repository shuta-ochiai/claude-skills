#!/usr/bin/env python3
"""自分の open PR が積み重なったスタックを、上流から順に merge で同期する。

usage:
  stack_sync.py plan [branch] [--no-trunk]   同期の計画を出すだけ(何も変更しない)
  stack_sync.py run  [branch] [--no-trunk]   計画どおりに merge する(push はしない)

branch    : スタック内のどれか 1 本(省略時は現在のブランチ)。そのブランチを含むスタック全体が対象
--no-trunk: 一番下のブランチにトランク(develop など)を取り込まない

終了コード: 0 成功 / 1 エラー / 2 コンフリクトで停止 / 3 同期できないブランチがある
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass


class Failure(Exception):
    pass


def run(args: list[str], cwd: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise Failure(f"$ {' '.join(args)}\n{(r.stderr or r.stdout).strip()}")
    return r


def out(args: list[str], cwd: str | None = None) -> str:
    return run(args, cwd=cwd).stdout.strip()


def git_ok(*args: str, cwd: str | None = None) -> bool:
    return run(["git", *args], cwd=cwd, check=False).returncode == 0


def ref_exists(ref: str) -> bool:
    return git_ok("rev-parse", "-q", "--verify", f"{ref}^{{commit}}")


def is_ancestor(a: str, b: str) -> bool:
    return git_ok("merge-base", "--is-ancestor", a, b)


def count(rng: str) -> int:
    return int(out(["git", "rev-list", "--count", rng]))


def gh_json(args: list[str]):
    return json.loads(out(["gh", *args]))


@dataclass
class Step:
    branch: str
    pr: int
    draft: bool
    pr_base: str  # GitHub 上の今の base
    parent: str  # 実際に取り込む親(マージ済みの base はマージ先に読み替える)
    retarget_note: str = ""


def worktrees() -> dict[str, str]:
    """ブランチ名 → それをチェックアウトしている worktree のパス"""
    res: dict[str, str] = {}
    path = None
    for line in out(["git", "worktree", "list", "--porcelain"]).splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree ") :]
        elif line.startswith("branch refs/heads/") and path:
            res[line[len("branch refs/heads/") :]] = path
    return res


def build_stack(target: str) -> tuple[list[Step], str]:
    me = out(["gh", "api", "user", "--jq", ".login"])
    default = out(["gh", "repo", "view", "--json", "defaultBranchRef", "--jq", ".defaultBranchRef.name"])
    prs = gh_json(
        [
            "pr", "list", "--state", "open", "--limit", "300",
            "--json", "number,headRefName,baseRefName,isDraft,author,isCrossRepository",
        ]
    )
    any_open_heads = {p["headRefName"] for p in prs if not p["isCrossRepository"]}
    mine = {
        p["headRefName"]: p
        for p in prs
        if not p["isCrossRepository"] and p["author"]["login"] == me and p["headRefName"] != default
    }
    if target not in mine:
        raise Failure(f"'{target}' に自分の open PR がありません。スタック内のブランチを指定してください。")

    merged_cache: dict[str, tuple[str, str]] = {}

    def effective_parent(base: str) -> tuple[str, str]:
        """マージ済みのブランチを base にしているなら、マージ先までたどる。(親, 付け替えの説明)"""
        if base in merged_cache:
            return merged_cache[base]
        parent, notes, seen = base, [], set()
        while parent != default and parent not in any_open_heads and parent not in seen:
            seen.add(parent)
            merged = gh_json(
                ["pr", "list", "--state", "merged", "--head", parent, "--limit", "1",
                 "--json", "number,baseRefName"]
            )
            if not merged:
                break
            notes.append(f"#{merged[0]['number']} はマージ済み")
            parent = merged[0]["baseRefName"]
        merged_cache[base] = (parent, "、".join(notes))
        return merged_cache[base]

    steps: dict[str, Step] = {}
    for head, p in mine.items():
        parent, note = effective_parent(p["baseRefName"])
        steps[head] = Step(head, p["number"], p["isDraft"], p["baseRefName"], parent, note)

    children: dict[str, list[str]] = defaultdict(list)
    for s in steps.values():
        children[s.parent].append(s.branch)

    # 下にたどって、スタックの一番下を探す
    bottom, seen = target, set()
    while steps[bottom].parent in steps and bottom not in seen:
        seen.add(bottom)
        bottom = steps[bottom].parent

    # 一番下から上へ、親 → 子の順に並べる
    order: list[Step] = []
    stack = [bottom]
    while stack:
        b = stack.pop()
        order.append(steps[b])
        stack.extend(sorted(children.get(b, []), key=lambda h: steps[h].pr, reverse=True))
    return order, default


def local_state(branch: str) -> tuple[str, str]:
    """(状態, 説明)。状態は ok / behind / diverged / local-only / remote-only"""
    local, remote = ref_exists(f"refs/heads/{branch}"), ref_exists(f"refs/remotes/origin/{branch}")
    if not local:
        return ("remote-only", "ローカルに無い(origin から作る)") if remote else ("missing", "ブランチが無い")
    if not remote:
        return "local-only", "origin に無い"
    ahead = count(f"origin/{branch}..{branch}")
    behind = count(f"{branch}..origin/{branch}")
    if ahead and behind:
        return "diverged", f"origin と分岐(ローカル {ahead} ahead / {behind} behind)"
    if behind:
        return "behind", f"origin より {behind} 遅れ(fast-forward する)"
    if ahead:
        return "ok", f"未 push {ahead} commits"
    return "ok", ""


def best_ref(branch: str) -> str:
    st, _ = local_state(branch)
    return f"origin/{branch}" if st in ("behind", "remote-only") else branch


def plan(order: list[Step], default: str, no_trunk: bool) -> int:
    wts = worktrees()
    in_stack = {s.branch for s in order}
    needs: dict[str, bool] = {}
    blockers = 0

    print(f"== スタック(上流から同期する順) trunk: {default}")
    for i, s in enumerate(order, 1):
        is_bottom = s.parent not in in_stack
        parent_ref = s.parent if s.parent in in_stack else f"origin/{s.parent}"
        if is_bottom and no_trunk:
            need, what = False, "トランクは取り込まない(--no-trunk)"
        else:
            behind = count(f"{best_ref(s.branch)}..{best_ref(s.parent) if s.parent in in_stack else parent_ref}")
            need = bool(behind) or needs.get(s.parent, False)
            what = f"{behind} commits 取り込む" if behind else ("上流の merge を取り込む" if need else "最新")
        needs[s.branch] = need

        st, st_note = local_state(s.branch)
        wt = wts.get(s.branch, "")
        notes = [what]
        if st_note:
            notes.append(st_note)
        if wt:
            dirty = out(["git", "status", "--porcelain", "--untracked-files=no"], cwd=wt)
            merging = git_ok("rev-parse", "-q", "--verify", "MERGE_HEAD", cwd=wt)
            if dirty or merging:
                notes.append(f"⛔ worktree {wt} に未コミット変更/merge 途中あり")
                blockers += 1
        if st in ("diverged", "missing"):
            notes[-1] = "⛔ " + notes[-1]
            blockers += 1
        draft = " draft" if s.draft else ""
        print(f"{i:>2}. #{s.pr}{draft} {s.branch} ← {s.parent}  | {' / '.join(notes)}")
        if wt:
            print(f"    worktree: {wt}")

    retargets = [s for s in order if s.parent != s.pr_base]
    if retargets:
        print("\n== base の付け替えが必要な PR(GitHub 上の base がマージ済み)")
        for s in retargets:
            print(f"#{s.pr}: {s.pr_base} → {s.parent}({s.retarget_note})")
            print(f"    gh pr edit {s.pr} --base {s.parent}")

    if blockers:
        print(f"\n⛔ 同期できないブランチが {blockers} 本あります。先に解消してください。")
        return 3
    if not any(needs.values()) and all(local_state(s.branch)[0] != "behind" for s in order):
        print("\nすべて最新です。")
    return 0


def sync(order: list[Step], default: str, no_trunk: bool) -> int:
    run(["git", "fetch", "-q", "--prune", "origin"])
    if plan(order, default, no_trunk) == 3:
        return 3
    print("\n== 実行")
    here = out(["git", "rev-parse", "--show-toplevel"])
    orig = out(["git", "branch", "--show-current"])
    in_stack = {s.branch for s in order}
    moved_here = False
    results: list[tuple[str, str]] = []

    try:
        for s in order:
            is_bottom = s.parent not in in_stack
            wt = worktrees().get(s.branch)  # 途中で here を切り替えるので毎回取り直す
            if not wt:
                if out(["git", "status", "--porcelain", "--untracked-files=no"]):
                    raise Failure(f"{s.branch} をチェックアウトするには、{here} の未コミット変更を片付けてください。")
                run(["git", "checkout", "-q", s.branch])  # ローカルに無ければ origin から作られる
                wt, moved_here = here, True
            g = ["git", "-C", wt]

            st, _ = local_state(s.branch)
            if st == "behind":
                run([*g, "merge", "-q", "--ff-only", f"origin/{s.branch}"])

            if is_bottom and no_trunk:
                results.append((s.branch, "スキップ(--no-trunk)"))
                continue
            parent_ref = s.parent if s.parent in in_stack else f"origin/{s.parent}"
            if is_ancestor(parent_ref, s.branch):
                results.append((s.branch, "最新"))
                continue

            n = count(f"{s.branch}..{parent_ref}")
            r = run([*g, "merge", "--no-edit", parent_ref], check=False)
            if r.returncode == 0:
                results.append((s.branch, f"{parent_ref} を merge({n} commits)"))
                continue

            conflicts = out([*g, "diff", "--name-only", "--diff-filter=U"]).splitlines()
            if not conflicts:
                if git_ok("-C", wt, "rev-parse", "-q", "--verify", "MERGE_HEAD"):
                    run([*g, "merge", "--abort"], check=False)
                raise Failure(f"{s.branch} への merge に失敗しました:\n{(r.stderr or r.stdout).strip()}")

            print_results(results)
            print(f"\n⛔ コンフリクトで停止: {s.branch} ← {parent_ref}")
            print(f"worktree: {wt}(merge 途中のまま残しています)")
            for f in conflicts:
                print(f"\n- {f}")
                theirs = out([*g, "log", "--oneline", "-3", "HEAD..MERGE_HEAD", "--", f])
                ours = out([*g, "log", "--oneline", "-3", "MERGE_HEAD..HEAD", "--", f])
                print(f"  {parent_ref} 側:\n" + indent(theirs))
                print(f"  {s.branch} 側:\n" + indent(ours))
            print("\n解消したら: git add <files> && git commit --no-edit → もう一度同期(済んだ段は「最新」で飛ばす)")
            print(f"やめるなら: git -C {wt} merge --abort")
            if wt == here:
                moved_here = False  # merge 途中の worktree を勝手に切り替えない
            return 2
    finally:
        if moved_here and orig and out(["git", "branch", "--show-current"]) != orig:
            run(["git", "checkout", "-q", orig], check=False)

    print_results(results)
    to_push = [s.branch for s in order if local_state(s.branch)[0] in ("ok", "local-only")
               and (not ref_exists(f"refs/remotes/origin/{s.branch}")
                    or count(f"origin/{s.branch}..{s.branch}"))]
    if to_push:
        print("\n== push(手動で実行)")
        print("git push origin " + " ".join(to_push))
    else:
        print("\npush が必要なブランチはありません。")
    return 0


def indent(text: str) -> str:
    return "\n".join(f"    {line}" for line in (text or "(なし)").splitlines())


def print_results(results: list[tuple[str, str]]) -> None:
    for b, r in results:
        print(f"✓ {b}: {r}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "run"])
    ap.add_argument("branch", nargs="?")
    ap.add_argument("--no-trunk", action="store_true")
    a = ap.parse_args()
    try:
        target = a.branch or out(["git", "branch", "--show-current"])
        if a.cmd == "plan":
            run(["git", "fetch", "-q", "--prune", "origin"])
        order, default = build_stack(target)
        return plan(order, default, a.no_trunk) if a.cmd == "plan" else sync(order, default, a.no_trunk)
    except Failure as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
