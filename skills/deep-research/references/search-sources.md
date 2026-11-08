# 探索ソース カタログ

候補の母集団を作るための情報源。**API で機械的に列挙できるものを優先**し、Web 検索は補完に使う。
各コマンドは 2026-09-15 時点で疎通確認済み。失敗したら代替に切り替える(下記の耐障害メモ参照)。

**並列の探索エージェントでは、API ごとに担当を1本に決める**(`agent-briefs.md`)。共有 IP から同じ API を並列で叩くと、arXiv は 429 が続き、OpenAlex は日次の無料枠(数十リクエスト程度)を使い切って半日止まる。候補の素性の取得(arXiv の書誌、GitHub・HF のメタデータとライセンス本文)は、探索ではなく Step 5 で `scripts/verify_candidates.py` がまとめて行う。

## 論文

### OpenAlex — 第一候補(鍵不要・レート制限が緩い・網羅性が高い)

```bash
# キーワード検索(新しい順・日付で絞る)
curl -s 'https://api.openalex.org/works?search=<QUERY>&filter=from_publication_date:2023-01-01&sort=publication_date:desc&per-page=50' \
 | jq -r '.results[] | [.publication_date, .display_name, (.primary_location.landing_page_url//""), (.cited_by_count|tostring)] | @tsv'

# 被引用を辿る(スノーボール forward)
curl -s 'https://api.openalex.org/works?filter=cites:W<ID>&sort=publication_date:desc&per-page=50' \
 | jq -r '.results[] | [.publication_date, .display_name] | @tsv'
```

メールを付けると polite pool に入り安定する: URL 末尾に `&mailto=you@example.com`。

### arXiv API

```bash
curl -s 'https://export.arxiv.org/api/query?search_query=all:%22<QUERY>%22&start=0&max_results=50&sortBy=submittedDate&sortOrder=descending'
```

- **レート制限が厳しい**。共有 IP だと `429 Rate exceeded` を返すことがある。連続呼び出しの間隔を空け、失敗したら OpenAlex か `WebFetch` に切り替える
- 個別論文は `https://arxiv.org/abs/XXXX.XXXXX` を `WebFetch`。**v1 の提出日と最新版の日付の差**、コメント欄の採択情報(`Accepted to CVPR 2026` 等)を必ず拾う

### Semantic Scholar Graph API

引用グラフを辿るには最も便利だが、**API キー無しでは 429 になりやすい**。使えたときだけ使い、落ちたら OpenAlex に退避する。

```bash
curl -s 'https://api.semanticscholar.org/graph/v1/paper/search?query=<Q>&fields=title,year,venue,citationCount,externalIds,openAccessPdf&limit=100'
curl -s 'https://api.semanticscholar.org/graph/v1/paper/arXiv:2308.04079/citations?fields=title,year,venue&limit=100'
curl -s 'https://api.semanticscholar.org/graph/v1/paper/arXiv:2308.04079/references?fields=title,year,venue&limit=100'
```

### 会議の公式ページ(arXiv に無い採択論文を拾う)

| 会議 | 入口 |
|---|---|
| CVPR / ICCV / ECCV / WACV | `https://openaccess.thecvf.com/` (年ごとの `*_CVPR_2026` ディレクトリ) |
| ICLR / NeurIPS など | `https://openreview.net/group?id=ICLR.cc/2026/Conference` — API (`api2.openreview.net`) は bot チャレンジで 403 になることがあるので、その場合は Web ページを `WebFetch` |
| ACL / EMNLP / NAACL | `https://aclanthology.org/` |
| SIGGRAPH / SIGGRAPH Asia | ACM DL + 著者のプロジェクトページ |

### その他

- 主要著者の Google Scholar / 個人サイト / 研究室ページ — **プロジェクトページに未公開コードの予告が載る**
- `paperswithcode` 系のキュレーション — サービス状態が変動しているため、応答を確認してから使う。落ちていれば Hugging Face Papers (`https://huggingface.co/papers`) で代替

## リポジトリ

```bash
# キーワード + スター順
gh search repos "<QUERY>" --sort stars --limit 30 --json fullName,description,stargazersCount,updatedAt,license

# トピック絞り込み
gh search repos --topic gaussian-splatting --sort stars --limit 30 --json fullName,stargazersCount,license

# 論文実装の発見(コード検索)
gh search code "<論文タイトルの一部>" --limit 20

# awesome リストはキュレーション済みの母集団として非常に効率が良い
gh search repos "awesome <TOPIC>" --sort stars --limit 10 --json fullName,stargazersCount
```

`gh search repos` の `license` 欄が `{"key":"other"}` の場合、**独自ライセンスであり中身を読むまで商用可否は決まらない**。この値は判定に使わず、フラグとして扱う。

その他の入口:

- 論文 abs ページ / プロジェクトページからの公式実装リンク(最も信頼できる)
- 中核リポジトリの **Forks / Network / Dependents**: `gh api repos/O/R/forks --jq '.[].full_name'`
- README 内の "Related Work" / "Acknowledgements" のリンク

## モデル / 重み

```bash
# 検索
curl -s 'https://huggingface.co/api/models?search=<QUERY>&sort=downloads&direction=-1&limit=30' \
 | jq -r '.[] | [.id, (.downloads|tostring), (.lastModified//"")] | @tsv'

# 個別(ライセンス・gated・ckpt の実在確認)
curl -s 'https://huggingface.co/api/models/ORG/MODEL' \
 | jq '{license:.cardData.license, license_link:.cardData.license_link, base_model:.cardData.base_model, gated, downloads, lastModified}'

# データセット
curl -s 'https://huggingface.co/api/datasets?search=<QUERY>&limit=20' | jq -r '.[].id'
```

HF 以外の重み配布先も必ず当たる: GitHub Releases (`gh api repos/O/R/releases --jq '.[].assets[].name'`)、Google Drive、大学/研究室サーバ、ModelScope。**配布ページの文言がライセンスの一次情報**になる。

## 耐障害メモ

| 症状 | 対処 |
|---|---|
| arXiv / Semantic Scholar が 429 | 間隔を空けて 1 回だけ再試行 → 駄目なら担当外の API に逃げず、未実行のクエリとして報告する |
| OpenAlex が 429(`retry-after` が数時間) | 日次の無料枠切れ。その日は使えないので、文献軸はサーベイの参考文献と arXiv の Web 検索(arxiv.org/search)で補う |
| OpenReview API が 403 (challenge) | Web ページを `WebFetch` |
| `gh` 未認証 | `WebFetch` で `raw.githubusercontent.com` / GitHub の HTML を取得 |
| curl がネットワーク制限で失敗 | `WebSearch` / `WebFetch` に全面的に切り替える |

**どのソースが使えなかったかはレポートの「未確認事項」に書く。**網羅性の限界を読者に伝えるため。
