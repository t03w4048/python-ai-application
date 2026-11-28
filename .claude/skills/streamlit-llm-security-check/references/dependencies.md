# 依存パッケージ（LLM03 サプライチェーン）

## 確認すること

1. **既知の脆弱性**
   - `pip-audit` が使えるなら実行する:
     - `pip-audit -r requirements.txt`
     - pyproject 管理なら、環境に入れたうえで `pip-audit`
   - 結果は CVE や GHSA の番号、該当パッケージ、修正済みバージョンを表にしてレポートに載せる
   - `pip-audit` がなければインストールせず、「実行できなかったチェック」に記載する
   - 特に注意するパッケージ:
     - `langchain` / `langchain-community` / `langchain-experimental`:
       過去に任意コード実行や SSRF 系の脆弱性が多い
     - `llama-index`
     - `streamlit`: 古いバージョンにはパストラバーサルなどの修正履歴がある
   - 古いバージョンに固定されていないか確認する

2. **バージョン固定**
   - `>=` だけの指定やバージョン指定なしだと、将来の破壊的変更や、侵害されたリリースを
     そのまま取り込む
   - ロックファイル（`uv.lock`、`poetry.lock`、`pip freeze` で作った `requirements.lock`）
     があるか
   - 個人用なら 🟡、公開・本番なら 🟠

3. **SDK の取り違え・非推奨**
   - 例: Gemini の旧 SDK `google-generativeai` と新 SDK `google-genai`、
     OpenAI の v0 系 API（`openai.ChatCompletion`）
   - セキュリティ上の直接の問題ではないが、サポートが終わった SDK には修正が来ない。
     ℹ️〜🟡 とする

4. **タイポスクワッティング・出所不明のパッケージ**
   - 有名パッケージに似た名前（`opneai`、`langchian` など）がないか
   - 社内パッケージ名が公開 PyPI でも解決される構成（dependency confusion）になっていないか

5. **モデル・リモートコード**
   - Hugging Face の `trust_remote_code=True`、出所不明の `.pkl` や `.pt` モデルの読み込みは、
     任意コード実行になりうる。`safetensors` 形式を推奨する
