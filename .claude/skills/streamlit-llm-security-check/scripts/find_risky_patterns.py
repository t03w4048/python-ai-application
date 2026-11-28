"""Streamlit + LLM アプリの危険パターン候補を列挙する（標準ライブラリのみ）。

使い方: python find_risky_patterns.py [アプリのルート]

出力は「候補」。各行の該当コードを読んで、実際に問題かを判断すること。
カテゴリ名の後ろの [参照] は、このスキルの references 内の該当ファイル。
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

# 識別子としての秘密名のみ（URL 中の "/apikey" や日本語の説明文は除外）
SECRET_WORD = r"(?<![/\w])(?:api_?key|secret|token|password|os\.environ|os\.getenv|st\.secrets)"
# `x = os.getenv(...)` / `x = st.secrets[...]` で秘密を受け取った変数名を集めるため
SECRET_SOURCE = re.compile(r"^\s*(\w+)\s*(?::\s*\w+\s*)?=\s*.*(?:os\.getenv|os\.environ|st\.secrets)")

# (カテゴリ, 参照, 説明, パターン)
LINE_RULES: list[tuple[str, str, str, re.Pattern[str]]] = [
    ("秘密のブラウザ送出", "secrets.md §3",
     "ウィジェット初期値に秘密を入れている可能性",
     re.compile(rf"(?i)value\s*=\s*[^,)]*{SECRET_WORD}")),
    ("秘密のブラウザ送出", "secrets.md §3",
     "秘密を画面に表示している可能性",
     re.compile(rf"(?i)st\.(?:write|code|json|text|markdown|caption|info|sidebar\.write)\([^)]*{SECRET_WORD}")),
    ("ログ・エラーへの混入", "secrets.md §4",
     "例外内容を画面表示（秘密が混入しないか確認）",
     re.compile(r"st\.exception\(|st\.(?:error|warning)\(\s*f?[\"'][^\"']*\{\s*(?:e|err|ex|exc|error)\b")),
    ("ログ・エラーへの混入", "secrets.md §4",
     "秘密をログ出力している可能性",
     re.compile(rf"(?i)(?:print|log(?:ger|ging)?\.\w+)\([^)]*{SECRET_WORD}")),
    ("ログ・エラーへの混入", "secrets.md §4",
     "LangChain の verbose/debug（プロンプトがログに出る）",
     re.compile(r"set_debug\(\s*True|set_verbose\(\s*True|verbose\s*=\s*True")),
    ("キャッシュ共有", "streamlit.md §3",
     "全利用者で共有されるキャッシュ（利用者固有データを入れていないか）",
     re.compile(r"st\.cache_resource|st\.cache_data|@st\.cache\b|st\.experimental_singleton|st\.experimental_memo")),
    ("HTML 描画", "streamlit.md §4",
     "生 HTML の描画（LLM 出力/利用者入力を渡していないか）",
     re.compile(r"unsafe_allow_html\s*=\s*True|components\.v1\.html|components\.html\(|st\.html\(")),
    ("ファイルアップロード", "streamlit.md §5",
     "アップロード処理（拡張子・サイズ・保存パス・デシリアライズを確認）",
     re.compile(r"file_uploader\(")),
    ("ファイルアップロード", "streamlit.md §5",
     "ファイル名をパスに使っている可能性（パストラバーサル）",
     re.compile(r"open\([^)]*\.name\b|Path\([^)]*\.name\b|os\.path\.join\([^)]*\.name\b")),
    ("危険なデシリアライズ", "streamlit.md §5",
     "pickle 等の読み込み（信頼できない入力なら任意コード実行）",
     re.compile(r"pickle\.loads?\(|joblib\.load\(|torch\.load\(|read_pickle\(|dill\.loads?\(|yaml\.load\((?![^)]*SafeLoader)")),
    ("URL パラメータ", "streamlit.md §6",
     "クエリパラメータの利用（権限判定・プロンプト・パスに使っていないか）",
     re.compile(r"st\.query_params|experimental_get_query_params")),
    ("コード実行", "llm.md §2-3",
     "eval/exec（LLM 出力や入力が渡るなら任意コード実行）",
     re.compile(r"(?<![\w.])(?:eval|exec)\(")),
    ("コード実行", "llm.md §2",
     "シェル実行（引数に LLM 出力や入力が入らないか）",
     re.compile(r"subprocess\.|os\.system\(|os\.popen\(")),
    ("エージェント権限", "llm.md §2",
     "危険なツール・エージェント",
     re.compile(r"PythonREPLTool|PythonAstREPLTool|ShellTool|create_pandas_dataframe_agent|"
                r"create_csv_agent|create_sql_agent|SQLDatabaseChain|allow_dangerous_code|"
                r"allow_dangerous_requests|RequestsToolkit|FileManagementToolkit")),
    ("エージェント権限", "llm.md §2",
     "ツール呼び出しの定義（各ツールの権限を確認）",
     re.compile(r"\btools\s*=\s*\[|@tool\b|bind_tools\(|function_call|tool_choice")),
    ("SQL インジェクション", "llm.md §3",
     "f-string/format で組み立てた SQL",
     re.compile(r"(?i)execute\(\s*f[\"']|execute\([^)]*\.format\(|execute\([^)]*%\s")),
    ("SSRF", "llm.md §2",
     "外部 URL 取得（URL を利用者や LLM が決められないか）",
     re.compile(r"requests\.(?:get|post)\(|httpx\.|urllib\.request|urlopen\(|WebBaseLoader|"
                r"AsyncHtmlLoader|SeleniumURLLoader|PlaywrightURLLoader")),
    ("TLS 検証無効", "dependencies.md",
     "証明書検証の無効化",
     re.compile(r"verify\s*=\s*False")),
    ("リモートコード", "dependencies.md §5",
     "trust_remote_code（モデル取得時に任意コード実行）",
     re.compile(r"trust_remote_code\s*=\s*True")),
    ("入力長の上限", "llm.md §4",
     "上限なしのテキスト入力候補（max_chars 未指定）",
     re.compile(r"st\.(?:text_area|text_input|chat_input)\((?![^)]*max_chars)")),
]

TOML_RULES: list[tuple[str, str, str, re.Pattern[str]]] = [
    ("config.toml", "streamlit.md §2", "XSRF 保護の無効化",
     re.compile(r"(?i)enableXsrfProtection\s*=\s*false")),
    ("config.toml", "streamlit.md §2", "CORS 保護の無効化",
     re.compile(r"(?i)enableCORS\s*=\s*false")),
    ("config.toml", "streamlit.md §1", "待ち受けアドレスの設定（値を確認）",
     re.compile(r"(?i)^\s*address\s*=")),
    ("config.toml", "streamlit.md §2", "エラー詳細表示の設定（値を確認）",
     re.compile(r"(?i)showErrorDetails\s*=")),
    ("config.toml", "streamlit.md §2", "アップロード上限の設定（値を確認）",
     re.compile(r"(?i)maxUploadSize\s*=")),
]

LLM_CALL = re.compile(
    r"chat\.completions\.create|responses\.create|messages\.create|messages\.stream|"
    r"generate_content|ChatOpenAI\(|ChatAnthropic\(|ChatGoogleGenerativeAI\(|AzureChatOpenAI\(|"
    r"completion\(|\.invoke\(|\.stream\("
)
MAX_TOKENS = re.compile(r"max_tokens|max_output_tokens|max_completion_tokens|max_new_tokens")

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "env", "node_modules",
             "site-packages", ".claude", ".agents"}


def iter_files(root: Path, suffixes: set[str]):
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(p in SKIP_DIRS or p.endswith("-workspace") for p in rel.parts[:-1]):
            continue
        if path.is_file() and path.suffix.lower() in suffixes:
            yield path, rel


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    found: dict[tuple[str, str], list[str]] = defaultdict(list)

    for path, rel in iter_files(root, {".py"}):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        lines = text.splitlines()
        secret_vars = {m.group(1) for ln in lines if (m := SECRET_SOURCE.match(ln))}
        tainted = (re.compile(rf"value\s*=\s*(?:{'|'.join(map(re.escape, secret_vars))})\b")
                   if secret_vars else None)
        for lineno, line in enumerate(lines, 1):
            if line.lstrip().startswith("#"):
                continue
            for cat, ref, desc, pat in LINE_RULES:
                if pat.search(line):
                    found[(cat, ref)].append(f"{rel.as_posix()}:{lineno}\t{desc}\t| {line.strip()[:120]}")
            if tainted and tainted.search(line):
                found[("秘密のブラウザ送出", "secrets.md §3")].append(
                    f"{rel.as_posix()}:{lineno}\t環境変数/secrets 由来の変数をウィジェット初期値に渡している"
                    f"\t| {line.strip()[:120]}"
                )
        # ファイル単位: LLM 呼び出しがあるのに出力トークン上限の指定がない
        if LLM_CALL.search(text) and not MAX_TOKENS.search(text):
            found[("出力トークン上限", "llm.md §4")].append(
                f"{rel.as_posix()}\tLLM 呼び出しらしき箇所があるが max_tokens 系の指定が見当たらない"
                "（呼び出し側の別ファイルで指定していないかも確認）"
            )

    for path, rel in iter_files(root, {".toml"}):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for cat, ref, desc, pat in TOML_RULES:
                if pat.search(line):
                    found[(cat, ref)].append(f"{rel.as_posix()}:{lineno}\t{desc}\t| {line.strip()}")

    cfg = root / ".streamlit" / "config.toml"
    if not cfg.exists():
        found[("config.toml", "streamlit.md §1-2")].append(
            ".streamlit/config.toml なし\t既定設定で動作（server.address 未設定 = 全インターフェースで待ち受け）"
        )

    total = 0
    for (cat, ref), items in found.items():
        print(f"\n## {cat}  [参照: {ref}]")
        for it in items:
            print(f"  {it}")
        total += len(items)
    print(f"\n--- 危険パターン候補: {total} 件（すべて要確認の候補） ---")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
