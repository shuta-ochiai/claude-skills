---
name: stack-sync
description: 自分の open PR が積み重なったスタック(ある PR の head が別の PR の base になっている連なり)を、上流から順に merge で同期する。一番下の PR の base がマージ済みなら、確認を取ってから base を付け替える。各ブランチがチェックアウトされている worktree の中で merge し、コンフリクトが起きたらその段で止めて報告する。push はせず、最後に push コマンドを出す。「スタックを同期して」「下のブランチの変更を上に流して」「下の PR がマージされたので積んだブランチを更新して」や /stack-sync で使う。rebase での同期や、スタックではない単独のブランチに develop を取り込むだけの作業には使わない。
argument-hint: "[branch] [--no-trunk]"
allowed-tools: Bash(python3 ~/.claude/skills/stack-sync/scripts/stack_sync.py:*), Bash(git status:*), Bash(git log:*), Bash(git diff:*), Bash(git worktree list:*), Bash(gh pr view:*)
---

# Stack Sync

スタックの一番下から上へ、親ブランチを子ブランチに merge していく。計画づくりと merge は同梱のスクリプトが行い、Claude は付け替えの確認と結果の報告を担当する。

## 原則

1. **merge で同期する** — rebase や force push はしない。履歴を書き換えない。
2. **push はしない** — 最後に出る push コマンドをユーザーに渡す。
3. **コンフリクトは解消しない** — その段で止めて報告し、ユーザーの解消を待つ。ユーザーから頼まれない限り、競合したファイルを編集しない。
4. **GitHub の変更は確認してから** — base の付け替え(`gh pr edit`)は、ユーザーの承認を得てから実行する。
5. **未コミット変更のある worktree には触らない** — stash もしない。スクリプトが ⛔ を出したら、その理由を伝えて終える。

## スタックの決め方(スクリプトの動き)

- 対象は自分が作った open PR だけ。リリース用の PR(develop → main など)や他人の PR は、スタックに含めない。
- 指定したブランチ(省略時は現在のブランチ)から base をたどって一番下を見つけ、そこから上に積まれた PR をすべて対象にする。途中で枝分かれしていれば、枝もすべて含める。
- base のブランチがマージ済みなら、マージ先(例: develop)を親として扱い、付け替えが必要な PR として計画に出す。
- 一番下のブランチには、トランク(`origin/<デフォルトブランチ>` など)も取り込む。`--no-trunk` を付けると、トランクは取り込まず、スタックの中の伝播だけを行う。
- 各ブランチは、それがチェックアウトされている worktree の中で merge する。どこでもチェックアウトされていないブランチは、今の worktree でチェックアウトして merge し、終わったら元のブランチに戻す。

## 手順

### 1. 計画

```bash
python3 ~/.claude/skills/stack-sync/scripts/stack_sync.py plan $ARGUMENTS
```

- exit 3(⛔ がある): 同期できないブランチがある。理由(未コミット変更・merge 途中・origin との分岐)をユーザーに伝えて終える。
- exit 1: エラーメッセージを要約して伝えて終える。
- 「すべて最新です」で、付け替えも無ければ、そう伝えて終える。

### 2. base の付け替え(計画に出たときだけ)

計画の「base の付け替えが必要な PR」を示し、AskUserQuestion で確認する。

- 付け替える → PR ごとに `gh pr edit <番号> --base <新しい base>` を実行する。
- 付け替えない → そのまま 3 に進む。merge は付け替え後の親で行うので同期はできるが、GitHub 上の PR の差分には古い base との差が出たままになる、と一言添える。

### 3. 同期

```bash
python3 ~/.claude/skills/stack-sync/scripts/stack_sync.py run $ARGUMENTS
```

`run` は始めに fetch して計画を出し直すので、その部分は報告で繰り返さない。

- exit 0 → 4 の形で報告する。
- exit 2(コンフリクト) → 5 の形で報告する。
- exit 1 / 3 → メッセージを要約して伝える。

### 4. 完了の報告

```markdown
## スタック同期: 完了(9 本中 9 本を更新)

| # | ブランチ | 結果 |
|---|---|---|
| #64 | feat/orders-list | origin/develop を merge(1 commit) |
| #65 | feat/orders-detail | feat/orders-list を merge |
| … | … | … |

base を付け替えた PR: #64(feat/orders-api → develop)

push(手動で実行):
git push origin feat/orders-list feat/orders-detail …
```

- 「最新」で何もしなかった段も表に残す。
- push コマンドは、スクリプトが出したものをそのまま 1 行で書く。

### 5. コンフリクトの報告

```markdown
## スタック同期: #70 feat/orders-export で停止(コンフリクト 9 ファイル)

済んだ段: #64〜#69(6 本、未 push)
merge 途中の worktree: /path/to/worktrees/orders-export

| ファイル | 取り込む側(feat/orders-filter) | このブランチ側 |
|---|---|---|
| backend/orders/service.py | a74c334 絞り込み条件を追加 ほか | 0f16bc5 CSV 出力を追加 |
| backend/api/openapi.yaml(生成物) | f1d5fe7 検索 API を追加 | 0f16bc5 CSV 出力を追加 |

再開: 上の worktree で解消して `git add` → `git commit --no-edit` のあと、もう一度 /stack-sync(済んだ段は飛ばす)
中止: git -C /path/to/worktrees/orders-export merge --abort
```

- コミットの説明は、件名を短く縮めて書く。
- 競合したファイルが 10 を超えるときは、ディレクトリごとにまとめる。
- 生成物(`openapi.yaml`、`gen/`、lock ファイルなど)には「(生成物)」と付ける。生成物は手で解消せず、元になるソースの競合を解消してから再生成する、と一言添える。
- 済んだ段だけを先に push するよう勧めない。push は全段が終わってから、まとめて行う。
