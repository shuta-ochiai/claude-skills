# FastAPI + React Router v7(Vertical Slice + DDD)構成のチェック項目

`backend/packages/alg`、`backend/packages/gateways`、`frontend/app/gen` を持つリポジトリ用。
出典はそれぞれのリポジトリの `.claude/CLAUDE.md`、`backend/docs/architecture.md`、`frontend/docs/ARCHITECTURE.md`。
**指摘を書く前に、該当する記述が対象リポジトリの文書に今もあるかを確かめ、その文書を出典として書く。** 食い違う場合はリポジトリ側を正とする。

## lint で検出されるもの(指摘しない)

CI で `make lint` / `yarn lint` / `yarn typecheck` / フォーマットの差分チェックを実行しているか、`.github/workflows/` で確かめたうえで除外する。

- backend(ruff `select = ["ALL"]`): `print`(T201)、`raise ... from`(B904)、関数内 import(PLC0415)、型注釈(ANN)、命名(N)、フォーマット
- frontend(eslint): `app/env.ts` 以外での `import.meta.env` の参照、`react-hooks/exhaustive-deps`、未使用変数、型エラー、prettier

## Backend

| 確認すること | 見つけ方 | 目安 |
|---|---|---|
| features 間の直接 import | `src/features/<A>/` の中にある `from src.features.<B>`(B≠A) | Must |
| features が alg の `entrypoints` 以外を import している | `src/` の中にある `from alg.core` / `from alg.experimental` | Must |
| alg.core が DynamoDB(永続化層)を import している | `alg/core/` の中にある `gateways.aws.dynamodb` / `gateways.rdb` | Must |
| domain に I/O がある、または features / gateways を import している | `src/domain/` の中にある `from src.features`、`from gateways`、`boto3`、`open(`、HTTP クライアント | Should ※ |
| router.py にロジックがある | router から repository・boto3・gateways を直接呼んでいる、分岐の多い処理がある | Should |
| `os.getenv` / `os.environ` を config 以外で使っている | `src/config/` の外で `os.getenv` / `os.environ` を使っている | Should |
| boto3 の生の dict が usecase の外に出ている | repository の戻り値をそのまま response にしている。domain の Pydantic モデルに変換していない | Should |
| gateways の例外を HTTP ステータスにマップしていない | 新しく repository を呼んだ箇所で `NotFoundError` / `DuplicateError` を 404 / 409 にしていない(500 になる) | Should |
| 複数アイテムにまたがる書き込みを逐次で行っている | usecase で put / delete を続けて呼び、途中で失敗すると不整合が残る。`TransactWriteItems` を repository に隠蔽する | Must |
| 共有パッケージの import パスに `src` が入っている | `from alg.src.` / `from gateways.src.` | Must |
| `__init__.py` に中身がある | 差分で `__init__.py` にコードが追加されている | Nit |
| sandbox のファイル名 | `sandbox/{名前}/{n\|s}_{YYYYMMDD}_{内容}.py` になっていない | Nit |
| テスト不足 | 変更した feature の router / usecase に `tests/` 側の既存テストがあるのに、新しい分岐・例外経路のテストが無い(`pyproject.toml` の coverage が `src` を計測していなければ CI では検出されない) | Should |

※ `architecture.md` の依存図(4.1)には Domain → Repository / Alg の矢印があるが、依存ルール(4.3)と CLAUDE.md は domain → gateways を禁止している。違反を見つけたら Should とし、文書どうしの食い違いにも 1 行触れる。

## API 変更と生成物

| 状況 | 疑われること | 目安 |
|---|---|---|
| `router.py` / `request_and_response.py` が変わったのに、`backend/api/openapi.yaml` が差分に無い | `make openapi-generate` の実行漏れ | Should |
| `openapi.yaml` が変わったのに、`frontend/app/gen/` が差分に無い | `yarn gen` の実行漏れ。frontend がスキーマ変更に追従していない | Must(型の不一致で実行時に壊れる場合) |
| `frontend/app/gen/` が変わったのに、`openapi.yaml` が変わっていない | gen の手編集 | Must |

## Frontend

| 確認すること | 見つけ方 | 目安 |
|---|---|---|
| features 間の直接 import | `app/features/<A>/` の中にある `~/features/<B>` や、`../` で別 feature に入る相対 import | Must |
| components/ui が features / routes を import している | `app/components/ui/` の中にある `~/features` / `~/routes` | Must |
| lib が features を import している、または lib に React コンポーネントがある | `app/lib/` の中にある `~/features`、JSX を返す export。フック(`lib/robots/hooks/` など)は可 | Should |
| Backend API を Orval を通さずに呼んでいる | `fetch(` / `axios.` / `ky(` の呼び先が Backend API。**S3 の presigned URL への PUT など、Backend 以外への通信は対象外**(既存コードもその理由で `fetch` / XHR を使っている) | Must |
| `app/gen/` の手編集 | 上の「API 変更と生成物」を参照 | Must |
| routes に UI ロジックや長い JSX がある | `app/routes/` に state・effect・長い JSX が増えている。features に移す | Nit |
| 深い相対 import | `../../` 以上の相対 import。`~/` エイリアスを使う | Nit |
| 命名 | コンポーネントが PascalCase、関数・変数が camelCase、定数が UPPER_SNAKE_CASE になっていない | Nit |

React 固有のバグ(SKILL.md の 3b に加えて):

- `useEffect` で張った購読・WebRTC / KVS / MQTT 接続・`requestAnimationFrame`・タイマーを cleanup で解除していない
- 非同期処理の完了時にコンポーネントが既に unmount されている、または依存値が変わっていて、古い結果で state を上書きしている
- ref に入れた値をレンダー中に読んでいて、更新されても再描画されない
