#!/usr/bin/env bash
# レビュー対象の差分を特定し、サマリーだけを出す（差分本文は大きくなるので出さない）。
#
# usage: collect_diff.sh [base-branch | PR番号]
#   引数なし   : 現在ブランチの PR があればその base、無ければ origin のデフォルトブランチ
#                未コミット変更・未追跡ファイルも対象に含める
#   ブランチ名 : そのブランチとの差分（未コミット変更も含む）
#   PR番号     : その PR の head と base の差分（チェックアウト不要）
set -euo pipefail

arg="${1:-}"
cd "$(git rev-parse --show-toplevel)"

mode=branch
head_ref=HEAD
base_reason=""
pr_line=""

if [[ "$arg" =~ ^#?[0-9]+$ ]]; then
  mode=pr
  num="${arg#\#}"
  info=$(gh pr view "$num" --json baseRefName,headRefName,headRefOid,url \
    -q '[.baseRefName, .headRefName, .headRefOid, .url] | @tsv')
  IFS=$'\t' read -r base head_name head_oid url <<<"$info"
  git fetch -q origin "$base" "pull/$num/head"
  head_ref="$head_oid"
  base_reason="PR #$num の base"
  pr_line="pr:         #$num $url"
elif [[ -n "$arg" ]]; then
  base="$arg"
  base_reason="引数で指定"
  git fetch -q origin "$base" 2>/dev/null || true
else
  if base=$(gh pr view --json baseRefName -q .baseRefName 2>/dev/null) && [[ -n "$base" ]]; then
    base_reason="現在ブランチの PR の base"
    pr_line="pr:         $(gh pr view --json number,url -q '"#\(.number) \(.url)"')"
  elif base=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null); then
    base="${base#origin/}"
    base_reason="PR が無いため origin のデフォルトブランチ"
  else
    base=main
    base_reason="PR もデフォルトブランチも取れないためフォールバック"
  fi
  git fetch -q origin "$base" 2>/dev/null || true
fi

if git rev-parse -q --verify "origin/$base^{commit}" >/dev/null; then
  base_ref="origin/$base"
elif git rev-parse -q --verify "$base^{commit}" >/dev/null; then
  base_ref="$base"
else
  echo "base '$base' が見つかりません" >&2
  exit 1
fi

mb=$(git rev-parse --short "$(git merge-base "$base_ref" "$head_ref")")

if [[ "$mode" == pr ]]; then
  head_short=$(git rev-parse --short "$head_ref")
  range=("$mb" "$head_short")
  head_desc="$head_name @ $head_short"
  if [[ "$(git rev-parse HEAD)" == "$(git rev-parse "$head_ref")" ]] &&
    [[ -z "$(git status --porcelain --untracked-files=no)" ]]; then
    read_how="作業ツリーのファイルをそのまま読む（head = 現在の HEAD、未コミット変更なし）"
  else
    read_how="git show $head_short:<path> で読む（作業ツリーは別ブランチ）"
  fi
else
  # merge-base と作業ツリーを比べる = コミット済み + 未コミットの変更
  range=("$mb")
  dirty=""
  [[ -n "$(git status --porcelain --untracked-files=no)" ]] && dirty=" + 未コミット変更"
  head_desc="$(git branch --show-current) @ $(git rev-parse --short HEAD)$dirty"
  read_how="作業ツリーのファイルをそのまま読む"
fi

echo "== レビュー対象"
echo "mode:       $mode"
[[ -n "$pr_line" ]] && echo "$pr_line"
echo "base:       $base_ref  ($base_reason)"
echo "head:       $head_desc"
echo "merge-base: $mb"
echo "diff:       git diff -M ${range[*]} -- <path>   # 差分本文はこれで取る。リネーム(R)は旧パスと新パスの両方を渡す"
echo "read:       $read_how"
echo "size:      $(git diff --shortstat "${range[@]}")"

echo
echo "== コミット（merge コミットは除く）"
git log --oneline --no-merges "$mb..$head_ref" | head -50

echo
echo "== 変更ファイル (status, path)"
git diff -M --name-status "${range[@]}"

if [[ "$mode" == branch ]]; then
  untracked=$(git ls-files --others --exclude-standard)
  if [[ -n "$untracked" ]]; then
    echo
    echo "== 未追跡ファイル（新規ファイルとしてレビュー対象に含める）"
    echo "$untracked"
  fi
fi

generated=$(git diff --name-only "${range[@]}" |
  grep -E '(^|/)gen/|(^|/)generated/|\.lock$|-lock\.(json|yaml)$|lock\.ya?ml$|\.min\.(js|css)$|(^|/)openapi\.(ya?ml|json)$' || true)
if [[ -n "$generated" ]]; then
  echo
  echo "== 自動生成・ロックファイルの可能性（本文は読まず、手編集や更新漏れの有無だけ見る）"
  echo "$generated"
fi
