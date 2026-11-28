# CLAUDE.md

このファイルは、本リポジトリで作業する Claude Code (claude.ai/code) に向けたガイダンスを提供します。

## 概要

個人用のオールインワン AI ライティングツール。Streamlit の UI + Gemini API で構成される。
サイドバーでライティング機能（ブログ、メール返信、要約、校正、リライト、SNS、タイトル、
翻訳、アイデア出し）を切り替える単一ページのアプリ。UI テキストとプロンプトは日本語。

## コマンド

```powershell
pip install -r requirements.txt   # 依存パッケージのインストール
streamlit run app.py              # アプリ起動（http://localhost:8501 で開く）
```

このリポジトリにはテスト、Linter 設定、ビルド手順はない。

API キー: `.env`（`.env.example` をコピー）に `GEMINI_API_KEY` を設定するか、実行時に
サイドバーの「⚙️ 設定」から入力する。サイドバーの入力値が環境変数より優先される。

## アーキテクチャ

3 つのモジュールが一方向の依存関係を持つ: `app.py` → `features.py`, `gemini_client.py`。

- **`features.py`** — アプリの中核。各ライティング機能は宣言的な `Feature` データクラスで
  定義され、次を保持する: 表示用メタデータ、`Field` 仕様のリスト（入力フォーム）、
  `build_prompt(values: dict) -> str` の呼び出し可能オブジェクト、機能ごとの
  `system_instruction` と `temperature`。すべての機能は `FEATURES` リストに置かれる。
  `Field.kind` は `text_area | text_input | select | slider` のいずれか。

- **`app.py`** — 汎用の Streamlit シェル。機能固有のコードを持たず、`FEATURES` の内容を
  そのまま描画する: `render_field` が各 `Field.kind` を Streamlit ウィジェットに対応づけ、
  `render_form` がフォームを構築して必須項目のバリデーションを行い、`main` が機能の
  `build_prompt` を呼び出して `st.write_stream` で結果をストリーミング表示する。

- **`gemini_client.py`** — `google-genai` SDK の薄いラッパー。`stream()` はテキストの
  チャンクを逐次返す（UI のリアルタイム出力で使用）、`generate()` はそれらを結合して
  文字列全体を返す。`AVAILABLE_MODELS` / `DEFAULT_MODEL` がモデル選択ドロップダウンを定義する。

重要な帰結: **`app.py` は機能に依存しない。** ライティング機能を追加・変更するときは
`features.py` だけを編集する — `FEATURES` に `Field` とプロンプト関数を持つ `Feature` を
追加すればよい。フォーム、バリデーション、ストリーミング、ダウンロードは自動生成される。
`app.py` に機能固有の分岐を追加してはならない。

機能を追加するときの規約: 各 `Field.key` は、プロンプト関数が `values` から読み取るキーと
一致させること。バリデーションを効かせたい入力には `required=True` を付ける。トーンの
select には共通の `TONES` リストを再利用する。事実重視のタスク（要約・校正・翻訳）では
`temperature` を下げ、創造的なタスク（SNS・アイデア出し）では上げる。

## Gemini SDK・モデルの注意点

- SDK は**新しい `google-genai`**（`from google import genai`）を使用。旧 SDK の
  `google-generativeai`（`import google.generativeai as genai`）とは API が別物なので、
  Web で見つけたサンプルを貼るときは SDK が一致しているか確認すること。
- 利用可能なモデルは `gemini_client.py` の `AVAILABLE_MODELS` にハードコードされており、
  手動でメンテナンスする。モデルを増減する場合はこのリストを編集する（`DEFAULT_MODEL` は
  その先頭）。UI のモデル選択ドロップダウンはこのリストから自動生成される。
- 生成は原則ストリーミング（`stream()`）。一括で文字列が欲しい場合のみ `generate()`。

## 動作確認

自動テストはないため、変更後は実際にアプリを起動して手動確認する:

```powershell
streamlit run app.py
```

サイドバーで対象機能を選び、フォーム入力 → 「✨ 生成する」で、ストリーミング表示・必須
バリデーション・ダウンロードボタンが期待どおり動くかを見る。API キーが未設定でもフォーム
のバリデーションまでは確認できる（生成はキーが必要）。

## 開発環境（Windows / PowerShell）

- 開発環境は Windows + PowerShell。ソースは UI・プロンプトともに日本語で絵文字も多用する
  ため、ファイルは必ず **UTF-8** で保存する（文字化け防止）。
- `.env` と `.streamlit/secrets.toml` は `.gitignore` 済み。API キーはコミットしない。

## 既存の設計上の意図（変更時に壊さないこと）

- `app.py` の生成処理は広めの `except Exception` で例外を握り、原因をそのまま画面に表示
  する。これは**個人用ツールとして意図的**（デバッグしやすさ優先）。過度に握りつぶしたり
  一般化したメッセージに置き換えたりしない。
- API キーはサイドバー入力 → 環境変数 `GEMINI_API_KEY` の順で解決する。この優先順位を
  維持する。
