# 秘密情報（API キー等）の扱い

LLM アプリで最も実害が大きいのは API キーの漏えい。キーを盗まれると、他人に使われて
高額請求が来る。組織のキーなら、そのキーで扱えるデータにもアクセスされる。
キーの経路を「保存 → 読み込み → 利用 → 表示・ログ」の順に追う。

## 目次
1. 保存場所（ハードコード・.env・secrets.toml）
2. git 管理と履歴
3. ブラウザへの送出
4. エラー表示・ログへの混入
5. システムプロンプト内の秘密
6. 漏えい時の対応の書き方

---

## 1. 保存場所

**確認すること**
- ソースコード、ノートブック、README などのドキュメントにキーが直書きされていないか
  （`scan_secrets.py` の結果を確認する）
- `.env.example` や `secrets.toml.example` の値がダミーになっているか
- `.gitignore` に次が含まれているか:
  - `.env` と `.env.*`（`!.env.example` で例外指定しているか）
  - `.streamlit/secrets.toml`
  - `*.pem`、認証情報の JSON（`credentials.json`, サービスアカウント鍵）
- Docker の場合、`Dockerfile` の `ENV` や `COPY .env` でキーがイメージに焼き込まれていないか。
  `.dockerignore` に `.env` と `secrets.toml` があるか

**推奨**: ローカルでは `.env` または `.streamlit/secrets.toml`、本番ではホスティング側の
シークレット機能（Streamlit Community Cloud の Secrets、クラウドのシークレットマネージャ）を使う。

## 2. git 管理と履歴

- `git ls-files` で `.env` や `secrets.toml` が追跡されていないか
- `git log -p -S <キーの接頭辞> --all` で、過去のコミットにキーがないか。
  接頭辞の例: `AIza`, `sk-`, `sk-ant-`
- 一度コミットされたキーは、後で消しても履歴に残る。公開リポジトリなら数分で
  自動収集されることもあるため、🔴 とする

## 3. ブラウザへの送出（Streamlit 固有で見落としやすい）

Streamlit はウィジェットの値や表示内容を WebSocket でブラウザに送る。
`type="password"` は見た目を伏せ字にするだけで、値はブラウザの開発者ツールで読める。

**危険パターン**
```python
key = st.text_input("API Key", value=os.getenv("OPENAI_API_KEY"), type="password")  # 送出される
st.write(st.secrets)            # デバッグ表示の消し忘れ
st.json(os.environ)
st.code(f"client = OpenAI(api_key='{api_key}')")
```

**修正例**（「入力欄の値を優先し、空なら環境変数」という優先順位は保つ）
```python
env_key = os.getenv("OPENAI_API_KEY", "")
typed = st.text_input(
    "API キー", value="", type="password",
    placeholder="サーバー側のキーを使用中" if env_key else "",
)
api_key = typed or env_key
```

ユーザー自身が入力したキーを `st.session_state` に入れること自体は問題ない（セッションごとに分かれる）。
ただし `st.cache_*` に入れると利用者間で共有されるので危険（`streamlit.md` を参照）。

## 4. エラー表示・ログへの混入

- `st.error(f"{e}")`、`st.exception(e)`、捕捉されなかった例外の画面表示
  （`client.showErrorDetails`）に、SDK の例外メッセージやリクエスト内容が含まれる。
  そこにキーや URL パラメータ（`?key=...`）が入らないか確認する
- `print` や `logging` で、キー・リクエストヘッダ・プロンプト全文を出していないか。
  クラウドのログは、思っているより多くの人が見られることが多い
- LangChain の `verbose=True` / `debug=True` や、LangSmith などのトレースに
  個人情報を含むプロンプトが送られていないか

**修正例**（エラーを表示する方針は保ち、キーだけ伏せる）
```python
except Exception as e:
    msg = str(e)
    if api_key:
        msg = msg.replace(api_key, "***")
    st.error(f"エラー: {msg}")
```

## 5. システムプロンプト内の秘密（LLM07）

システムプロンプトに DB 接続文字列、社内 URL、他サービスのキー、「管理者パスワードは◯◯」
のような内容を入れていないか。システムプロンプトはプロンプトインジェクションで引き出せる
前提で考える。秘密はプロンプトに入れず、コード側で扱う。

## 6. 漏えい時の対応の書き方

キーの漏えいを指摘するときは、修正案の**最初に**「該当キーの無効化と再発行」を書く。
主な発行元: Google AI Studio、OpenAI Platform、Anthropic Console。
コードの修正や履歴の書き換え（`git filter-repo` など）はその後。
履歴を消しても、すでに複製されたキーは無効にならないため。
