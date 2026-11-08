---
name: copilot-review-loop
description: PR に GitHub Copilot のレビューを依頼し、指摘の妥当性を判断して直し、ユーザーの push を検知したら指摘に返信・resolve して再レビューを依頼する、というループを、Copilot の新しい指摘が 0 件になるまで(最大 5 周)回す。commit と push はユーザーが行う。「Copilot の指摘がなくなるまで直して」「Copilot レビューのループを回して」「Copilot の指摘に対応して」や /copilot-review-loop で使う。人間のレビュアーの指摘への対応や、Copilot 以外のレビューには使わない。
argument-hint: "[PR番号]"
allowed-tools: Bash(python3 ~/.claude/skills/copilot-review-loop/scripts/copilot_review.py:*), Bash(git status:*), Bash(git diff:*), Bash(git log:*), Bash(git show:*), Bash(git branch:*), Bash(gh pr view:*), Bash(gh pr list:*)
---

# Copilot Review Loop

Copilot のレビュー → 判定と修正 → ユーザーの push → 返信と resolve → 再レビュー、を繰り返す。GitHub とのやり取り(依頼・待機・返信・resolve)は同梱のスクリプトが行う。

```bash
S=~/.claude/skills/copilot-review-loop/scripts/copilot_review.py
python3 $S status      [--pr N]                  # 状態と未対応の指摘
python3 $S request     [--pr N]                  # Copilot にレビューを依頼(since を出す)
python3 $S wait-review [--pr N] --since <ISO>    # 新しいレビューが届くまで待つ(既定 15 分)
python3 $S wait-push   [--pr N] --from <SHA>     # head が変わるまで待つ(既定 30 分)
python3 $S reply       [--pr N] --comment-id <ID> --body "<本文>"
python3 $S resolve     --thread-id <ID>
```

`--pr` を省くと現在ブランチの PR。終了コードは 0 成功 / 1 エラー / 4 タイムアウト。

以下の `$S` はこのスクリプトの略。実行するときは `$S` を使わず、毎回 `python3 ~/.claude/skills/copilot-review-loop/scripts/copilot_review.py` とフルパスで書く(許可の設定がフルパスで照合されるため)。

## 原則

1. **commit と push はしない** — 修正と検査までを行い、commit・push はユーザーに頼む。push はスクリプトが検知する。
2. **指摘は妥当性を判断する** — Copilot の指摘を鵜呑みにしない。コードを読んで、直すか見送るかを決める。見送る理由は、次のどれかを具体的に書けるものに限る:
   - 誤検知(コードを読むと、指摘された問題は起きない)
   - リポジトリの規約・設計方針と衝突する(出典を書く)
   - この PR の範囲を超える大きな変更になる
3. **直すのは指摘の範囲だけ** — ついでのリファクタリングや、指摘されていない箇所の修正はしない。
4. **返信はユーザーのいつもの書き方で** — 直したもの: 「`<sha>` で、〜するようにしました。」(です・ます、1〜2 文、何をどう変えたかを具体的に)。見送ったもの: 理由を 1〜2 文。
5. **resolve するのは直したものだけ** — 見送ったスレッドは、人間のレビュアーが見られるよう未 resolve で残す。
6. **最大 5 周** — 5 周しても指摘が残れば、残りを報告して止める。

## 手順

### 0. 開始

```bash
python3 ~/.claude/skills/copilot-review-loop/scripts/copilot_review.py status $ARGUMENTS
```

- 今のブランチが PR の head ブランチでなければ、止めてユーザーに伝える(`git branch --show-current` と出力の PR を比べる)。
- 未コミットの変更があれば、修正と混ざるので、先に片付けるようユーザーに頼んで止める。
- 出力に応じて分ける:
  - 現在の head に Copilot のレビューがあり、未対応の指摘がある → 2 へ
  - 現在の head に Copilot のレビューがあり、未対応の指摘が 0 件 → 「指摘なし」と報告して終える
  - 現在の head にレビューが無い → 「Copilot に依頼中: はい」なら出力の `since` で 1 の待機だけ行う。「いいえ」なら 1 へ

### 1. レビューの依頼と待機

```bash
python3 $S request [--pr N]                  # 出力の since を控える
python3 $S wait-review [--pr N] --since <since>
```

- `wait-review` は Bash の `run_in_background` で実行し、終了の通知を待つ(Copilot のレビューは通常 2〜5 分)。待っている間は、ユーザーに「Copilot のレビュー待ち」と一言伝える。
- 出力の「未対応の指摘」が 0 件なら、最終報告をして終える。
- exit 4(タイムアウト)なら、その旨を伝えて止める。もう一度呼べば続きから再開できる。

### 2. 判定と修正

未対応の指摘を 1 件ずつ、該当箇所のコードを読んで判定する。

- `(outdated)` の指摘: 後のコミットで既に直っていれば「直した」扱いにし、返信には直したコミットの sha を書く。
- 「返信済み・未 resolve」に出ている、以前見送った指摘と同じ内容: 見送りとし、返信は「前回と同じ理由で見送ります。」でよい。

直すと決めたものを修正したら、リポジトリの CLAUDE.md で必須とされている検査(lint・型チェック・テストなど)を、変更した領域について実行し、通るまで直す。

すべて見送りで、コードを変えなかった場合: 4 の見送りの返信だけを行って終える(同じ head で再レビューしても結果は変わらないため)。

### 3. ユーザーに push を頼み、検知する

次の形で示す:

```markdown
## Copilot ループ 1/5 周目: 3 件中 2 件を修正、1 件見送り

| # | 箇所 | 指摘 | 対応 |
|---|---|---|---|
| 1 | useX.ts:42 | cleanup で購読を解除していない | 修正: unmount 時に解除 |
| 2 | router.py:18 | 404 を返していない | 修正: NotFoundError を 404 に |
| 3 | config.py:7 | 定数を env にすべき | 見送り: 規約で設定は config.py に集約(architecture.md §3) |

commit・push してください:
git add <files> && git commit -m "fix: <内容>" && git push
```

- commit メッセージは、リポジトリの規約(`git log` の書き方)に合わせて 1 つ提案する。
- そのあと、push 前の head を `--from` に渡して `wait-push` を `run_in_background` で実行する。
- exit 0: 出力に ⚠(ローカルと PR の head の不一致、未コミット変更の残り)があれば、修正したファイルが commit に含まれたかを確かめ、漏れていればユーザーに伝えて、もう一度 `wait-push` する。問題なければ 4 へ。
- exit 4: 止めて伝える。push したあとにもう一度呼べば、0 から再開できる。

### 4. 返信と resolve

- 直したもの: その指摘のファイルを直したコミットの sha を `git log -1 --format=%h <old>..<new> -- <path>` で取り、`reply` で「`<sha>` で、〜するようにしました。」と返信して、`resolve` する。
- 見送ったもの: `reply` で理由を返信する。resolve はしない。
- `--body` に改行を含めるときは `--body "$(cat <<'EOF' … EOF)"` の形で渡す。

### 5. 次の周

周回数を 1 つ進める。5 周を終えていれば最終報告をして止める。そうでなければ 1 に戻る。

## 最終報告

```markdown
## Copilot ループ: 完了(3 周、新しい指摘 0 件)

| 周 | 指摘 | 修正 | 見送り | commit |
|---|---|---|---|---|
| 1 | 3 | 2 | 1 | abc1234 |
| 2 | 1 | 1 | 0 | def5678 |
| 3 | 0 | – | – | – |

Copilot の最新の判定: 🟢 Approval recommended / 0 open findings
見送った指摘(未 resolve で残しています):
- config.py:7 — 規約で設定は config.py に集約するため
```

- 5 周で止まった場合は、見出しを「5 周で停止(未対応 N 件)」とし、残った指摘を同じ形で並べる。
- この PR の上に別の PR が積まれていれば(`gh pr list --base <head ブランチ>` で確かめる)、`/stack-sync` で上に反映できると 1 行添える。
