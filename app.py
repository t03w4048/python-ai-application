"""AI ライティングツール（個人用）

Streamlit + Gemini API。サイドバーで機能を切り替えて使う。
起動: streamlit run app.py
"""
from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

from features import FEATURES, Feature, Field
from gemini_client import AVAILABLE_MODELS, DEFAULT_MODEL, GeminiClient

load_dotenv()

st.set_page_config(page_title="AI ライティングツール", page_icon="✍️", layout="wide")


# --- サイドバー ---------------------------------------------------------------

def render_sidebar() -> tuple[Feature, str, str]:
    """サイドバーを描画し、(選択機能, APIキー, モデル) を返す。"""
    with st.sidebar:
        st.title("✍️ AI ライティング")

        st.subheader("機能")
        labels = {f"{f.icon}　{f.name}": f for f in FEATURES}
        chosen_label = st.radio(
            "機能を選択", list(labels.keys()),
            label_visibility="collapsed",
        )
        feature = labels[chosen_label]

        st.divider()

        with st.expander("⚙️ 設定", expanded=False):
            # 環境変数のキーはサーバー側でのみ使い、ウィジェットの初期値には渡さない
            # （type="password" でも value はブラウザへ送られ、開発者ツールで読めるため）
            env_key = os.getenv("GEMINI_API_KEY", "")
            typed_key = st.text_input(
                "Gemini API キー",
                value="",
                type="password",
                placeholder="環境変数のキーを使用中" if env_key else "",
                help="空欄なら環境変数 GEMINI_API_KEY を使います。入力した場合はそちらが優先されます。",
            )
            api_key = typed_key or env_key  # 優先順位: サイドバー入力 → 環境変数
            model = st.selectbox(
                "モデル", AVAILABLE_MODELS,
                index=AVAILABLE_MODELS.index(DEFAULT_MODEL),
            )
            st.caption("API キーは [Google AI Studio](https://aistudio.google.com/apikey) で取得できます。")

        st.divider()
        st.caption("個人用ツール · Powered by Gemini")

    return feature, api_key, model


# --- 入力フォーム -------------------------------------------------------------

def render_field(f: Field):
    """1つの入力フィールドを描画し、値を返す。"""
    if f.kind == "text_input":
        return st.text_input(f.label, placeholder=f.placeholder, help=f.help or None)
    if f.kind == "select":
        default_index = f.options.index(f.default) if f.default in f.options else 0
        return st.selectbox(f.label, f.options, index=default_index, help=f.help or None)
    if f.kind == "slider":
        return st.slider(f.label, min_value=f.min, max_value=f.max,
                         value=f.default, step=f.step, help=f.help or None)
    # 既定は text_area
    return st.text_area(f.label, placeholder=f.placeholder,
                        help=f.help or None, height=f.height)


def render_form(feature: Feature) -> dict | None:
    """機能に対応した入力フォームを描画。送信されたら入力値の dict を返す。"""
    with st.form(key=f"form_{feature.id}"):
        values: dict = {}
        for f in feature.fields:
            values[f.key] = render_field(f)
        submitted = st.form_submit_button("✨ 生成する", type="primary", use_container_width=True)

    if not submitted:
        return None

    # 必須チェック
    missing = [f.label for f in feature.fields
               if f.required and not str(values.get(f.key, "")).strip()]
    if missing:
        st.warning("次の項目を入力してください： " + " / ".join(missing))
        return None
    return values


# --- メイン -------------------------------------------------------------------

def main():
    feature, api_key, model = render_sidebar()

    st.header(f"{feature.icon} {feature.name}")
    st.caption(feature.description)

    values = render_form(feature)
    if values is None:
        return

    if not api_key:
        st.error("Gemini API キーが設定されていません。サイドバーの「⚙️ 設定」から入力してください。")
        return

    prompt = feature.build_prompt(values)

    st.divider()
    st.subheader("生成結果")
    try:
        client = GeminiClient(api_key)
        with st.spinner("生成中…"):
            result = st.write_stream(
                client.stream(
                    prompt,
                    model=model,
                    system_instruction=feature.system_instruction,
                    temperature=feature.temperature,
                )
            )
    except Exception as e:  # noqa: BLE001 — 個人用ツールとして、原因をそのまま表示
        st.error(f"生成中にエラーが発生しました：{e}")
        return

    st.download_button(
        "⬇️ テキストを保存",
        data=result,
        file_name=f"{feature.id}_output.txt",
        mime="text/plain",
    )
    with st.expander("送信したプロンプトを見る"):
        st.code(prompt, language="markdown")


if __name__ == "__main__":
    main()
