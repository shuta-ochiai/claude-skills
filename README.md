# claude-skills

自作の Claude Code スキル。

| スキル | 用途 |
| --- | --- |
| deep-research | 論文・OSS・公開モデルを調査し、ライセンスと商用可否まで含めた引用付き HTML レポートを作る |
| project-review | base との差分をリポジトリ規約とバグの両面からレビューする |
| copilot-review-loop | Copilot のレビュー指摘への対応ループを回す |
| stack-sync | 積み重なった PR スタックを上流から merge で同期する |
| paper-researcher | 論文を NotebookLM で解析し Notion DB に登録する |

## 使い方

各スキルを `~/.claude/skills/` にシンボリックリンクする。

```sh
for d in skills/*/; do ln -s "$PWD/$d" ~/.claude/skills/"$(basename "$d")"; done
```

`paper-researcher` は `.env.example` を `.env` にコピーして値を埋める(`.env` は git 管理外)。
