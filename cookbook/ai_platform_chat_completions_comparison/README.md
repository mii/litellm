# AI 共通基盤 利用ガイド 補足資料 `/v1/chat/completions` の 3 つの呼び出し方の比較

AI 共通基盤の OpenAI 互換エンドポイントをアプリから呼び出す方法として、次の 3 つを同じ処理で実装し、違いを比較します。

| No. | 実装方法 | サンプル |
| --- | --- | --- |
| 1 | ライブラリを使わず、アプリでリクエストの JSON を組み立てる | [`1_raw_http.py`](./1_raw_http.py) |
| 2 | OpenAI SDK を使う | [`2_openai_sdk.py`](./2_openai_sdk.py) |
| 3 | Strands Agents を使う | [`3_strands_agent.py`](./3_strands_agent.py) |

どの方法でも、アプリから見えるのは AI 共通基盤の `/v1/chat/completions` だけです。Amazon Bedrock の認証情報 (IAM) をアプリが持つ必要はなく、AI 共通基盤が発行した API キーだけで Claude Haiku 5.5 を呼び出せます。

## 1. 題材とする処理

会議メモ (入力データ) と用語集をプロンプトで渡し、実施すべきタスクの一覧と優先度 (P1 から P3) を JSON で受け取ります。優先度の基準は用語集の中で定義しているので、モデルは用語集の定義に沿って優先度と根拠を返します。

```mermaid
sequenceDiagram
    participant App as アプリ
    participant GW as AI 共通基盤 (/v1/chat/completions)
    participant BR as Amazon Bedrock (Claude Haiku 5.5)
    App->>GW: Authorization Bearer API キー<br/>system + user (会議メモ, 用語集)<br/>出力スキーマ
    GW->>BR: Bedrock の形式に変換して呼び出し
    BR-->>GW: 生成結果
    GW-->>App: OpenAI 形式のレスポンス (タスク一覧 JSON, usage)
```

出力のイメージは次のとおりです。

```text
[P1] 消費税端数処理の不具合修正と UAT 再テスト (担当: 鈴木, 期限: 2026-12-17)
    理由: UAT 完了は本番切替の前提条件であり、Go/No-Go 判定に影響するため P1
[P1] データ移行手順の短縮 (担当: 高橋, 期限: 2027-01-30)
    理由: ...
[P3] 帳票レイアウトの改善 (担当: 未定, 期限: 未定)
    理由: 急ぎではない改善提案のため P3
```

### 共通ファイル

3 つのサンプルは、比較しやすいように次の 2 ファイルを共有しています。

[`task_prompt.py`](./task_prompt.py) には接続設定、用語集、会議メモ、システムプロンプト、結果の表示処理があります。標準ライブラリだけで書いているので、実装方法 1 でも追加のライブラリは要りません。

[`task_models.py`](./task_models.py) には出力スキーマを Pydantic のモデル (`TaskPlan`, `Task`) で定義しています。実装方法 2 と 3 で使います。

## 2. 前提

### アプリ側の設定

接続先と API キーは環境変数で渡します。API キーをソースコードや設定ファイルに直接書かないでください。

| 環境変数 | 内容 | 例 |
| --- | --- | --- |
| `AI_PLATFORM_BASE_URL` | AI 共通基盤のベース URL (`/v1` まで) | `https://ai-platform.example.com/v1` |
| `AI_PLATFORM_API_KEY` | AI 共通基盤が発行した API キー | `sk-...` |
| `AI_PLATFORM_MODEL` | AI 共通基盤に登録されているモデル名 | `claude-haiku-5-5` |

### AI 共通基盤側の設定 (参考)

AI 共通基盤 (LiteLLM Proxy) には、管理者が次のようにモデルを登録しています。アプリはここで決めた `model_name` を指定するだけで、Bedrock のモデル ID やリージョンを意識する必要はありません。

```yaml
model_list:
  - model_name: claude-haiku-5-5
    litellm_params:
      model: bedrock/jp.anthropic.claude-haiku-5-5
      aws_region_name: ap-northeast-1
```

## 3. 実装方法ごとの解説

### 3.1 ライブラリを使わず JSON を組み立てる

[`1_raw_http.py`](./1_raw_http.py) は Python 標準ライブラリの `urllib` だけで HTTP リクエストを送ります。

```python
body = {
    "model": MODEL,
    "messages": build_messages(),
    "max_tokens": MAX_TOKENS,
    "response_format": {
        "type": "json_schema",
        "json_schema": {"name": "task_plan", "strict": True, "schema": TASK_PLAN_SCHEMA},
    },
}
request = urllib.request.Request(
    f"{BASE_URL}/chat/completions",
    data=json.dumps(body).encode("utf-8"),
    headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(request, timeout=120) as response:
    payload = json.load(response)

plan = json.loads(payload["choices"][0]["message"]["content"])
```

送る JSON と受け取る JSON がコードにそのまま出てくるので、API の仕様を理解するには一番わかりやすい方法です。また依存ライブラリがないので、Python 以外の言語 (Java, Go, シェルの `curl` など) にもそのまま置き換えられます。

その代わり、SDK が肩代わりしてくれる処理はすべてアプリで書く必要があります。出力スキーマ (`TASK_PLAN_SCHEMA`) は JSON Schema を手で書くことになり、`additionalProperties: false` や `required` の書き漏れに気付きにくくなります。レスポンスも `dict` のまま扱うので、キー名の打ち間違いは実行するまでわかりません。さらに、このサンプルには 429 (レート制限) や 5xx のリトライ、ストリーミングの処理が入っていません。本番で使う場合はこれらを自分で実装してください。

### 3.2 OpenAI SDK を使う

[`2_openai_sdk.py`](./2_openai_sdk.py) は OpenAI 公式の Python SDK を使います。`base_url` を AI 共通基盤に向けるだけで、OpenAI 向けのコードがそのまま動きます。

```python
client = OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=120, max_retries=2)
completion = client.chat.completions.parse(
    model=MODEL,
    messages=build_messages(),
    max_tokens=MAX_TOKENS,
    response_format=TaskPlan,
)
plan = completion.choices[0].message.parsed
```

`response_format` に Pydantic のモデルを渡すと、SDK が JSON Schema への変換、リクエスト送信、レスポンスの検証、`TaskPlan` への変換までを行います。戻り値は型付きのオブジェクトなので、エディタの補完が効き、スキーマと違う応答は例外になります。

接続エラー、429、5xx は `max_retries` の回数まで自動で再試行されます。HTTP エラーは `openai.APIStatusError` などの例外クラスに分かれているので、エラー処理も書きやすくなります。ストリーミング (`stream=True`) や非同期クライアント (`AsyncOpenAI`) も同じ書き方で使えます。

### 3.3 Strands Agents を使う

[`3_strands_agent.py`](./3_strands_agent.py) は AWS が公開しているエージェントフレームワーク Strands Agents を使います。`OpenAIModel` を AI 共通基盤に向けて、エージェントに渡します。

```python
model = OpenAIModel(
    client_args={"base_url": BASE_URL, "api_key": API_KEY, "timeout": 120, "max_retries": 2},
    model_id=MODEL,
    params={"max_tokens": MAX_TOKENS},
)
agent = Agent(model=model, system_prompt=SYSTEM_PROMPT, callback_handler=None)
result = agent(build_user_prompt(), structured_output_model=TaskPlan)
plan = result.structured_output
```

今回のような 1 回の問い合わせで終わる処理では、コード量は OpenAI SDK とほぼ同じです。Strands の利点は、処理を拡張するときに出てきます。たとえば「用語集を全部プロンプトに入れるのではなく、必要な用語だけ社内 DB から検索する」「作ったタスクをチケット管理システムに登録する」といった処理は、Python の関数に `@tool` を付けて `Agent(tools=[...])` に渡すだけで、モデルがツールを呼び、その結果を見て次の処理を決めるループを Strands が回してくれます。会話履歴の保持、MCP サーバーとの連携、マルチエージェント構成もフレームワークの機能として用意されています。

なお、Strands は内部で OpenAI SDK を使っているので、リトライなどの通信まわりの動きは実装方法 2 と同じです。

## 4. 実際に送られるリクエストの違い

同じ処理でも、3 つの方法では AI 共通基盤に届くリクエストの形が違います。OpenAI 互換のテスト用サーバーで受信内容を記録した結果は次のとおりです。

| 項目 | 1. JSON を組み立てる | 2. OpenAI SDK | 3. Strands Agents |
| --- | --- | --- | --- |
| 送信されるキー | `model`, `messages`, `max_tokens`, `response_format` | 左と同じ + `stream: false` | `model`, `messages`, `max_tokens`, `tools`, `stream: true`, `stream_options` |
| 構造化出力の方式 | `response_format` (手書きの JSON Schema) | `response_format` (Pydantic から自動生成) | `TaskPlan` という名前のツール定義 (Tool Use) |
| レスポンスの受け取り方 | 1 回の JSON | 1 回の JSON | ストリーミング (SSE) |
| user メッセージの形 | 文字列 | 文字列 | コンテンツパーツの配列 |

実装方法 3 は構造化出力にツール呼び出しを使い、常にストリーミングで受信します。AI 共通基盤のログやトレースを見るときは、同じ処理でもこのように記録のされ方が違う点に注意してください。

## 5. 比較まとめ

| 観点 | 1. JSON を組み立てる | 2. OpenAI SDK | 3. Strands Agents |
| --- | --- | --- | --- |
| 追加の依存ライブラリ | なし | `openai` | `strands-agents[openai]` (内部で `openai` も使う) |
| API 仕様の見通し | 一番よい | よい | フレームワークに隠れる |
| 出力スキーマの定義 | JSON Schema を手書き | Pydantic モデル | Pydantic モデル |
| 応答の型チェック | なし (自前で実装) | あり | あり |
| リトライ (429, 5xx) | なし (自前で実装) | あり (`max_retries`) | あり (OpenAI SDK の機能) |
| ストリーミング | SSE の解析を自前で実装 | `stream=True` で対応 | 標準で対応 |
| ツール呼び出しのループ | 自前で実装 | 自前で実装 | フレームワークが実行 |
| 他の言語への移植 | しやすい | 各言語の OpenAI SDK を使う | Python と TypeScript のみ |
| 向いている用途 | 依存を増やせない環境、他言語、動作の切り分け | 1 回の問い合わせで完結する処理全般 | ツール連携や複数ステップのエージェント処理 |

## 6. 選び方の目安

特別な理由がなければ、実装方法 2 (OpenAI SDK) を勧めます。リトライ、タイムアウト、型付きの構造化出力が少ないコードで手に入り、AI 共通基盤の OpenAI 互換エンドポイントとの相性も一番よいためです。

ライブラリを追加できない実行環境や、OpenAI SDK のない言語で実装する場合は、実装方法 1 を選んでください。その際は、少なくともタイムアウト、429 と 5xx の再試行 (指数バックオフ)、HTTP エラー時のレスポンス本文のログ出力は実装してください。問題が起きたときに `curl` などで同じ JSON を送って再現できる点は、どの実装方法を選んだ場合でも切り分けに役立ちます。

外部システムの検索や登録をモデルに任せたい場合や、モデルの判断で処理を何ステップか進めたい場合は、実装方法 3 (Strands Agents) を検討してください。1 回の問い合わせで済む処理に使うと、依存ライブラリと内部の動きが増える割に得られるものが少ないので、まず実装方法 2 で作り、ツール連携が必要になった時点で移行するのが現実的です。

## 7. サンプルの実行方法

```bash
pip install -r requirements.txt
```

```bash
export AI_PLATFORM_BASE_URL=https://ai-platform.example.com/v1
export AI_PLATFORM_API_KEY=<発行された API キー>
export AI_PLATFORM_MODEL=claude-haiku-5-5
```

```bash
python 1_raw_http.py
```

```bash
python 2_openai_sdk.py
```

```bash
python 3_strands_agent.py
```

サンプルは Python 3.13, `openai` 3.69.1, `strands-agents` 1.69.0 で動作を確認しています。生成される内容はモデルの応答によって毎回少しずつ変わります。
