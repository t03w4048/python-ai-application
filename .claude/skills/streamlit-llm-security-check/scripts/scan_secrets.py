"""リポジトリ内の秘密情報らしき文字列を探す簡易スキャナ（標準ライブラリのみ）。

使い方: python scan_secrets.py [アプリのルート]

主要な LLM プロバイダ・クラウドのキー形式と、汎用の key/secret 代入を検出する。
ヒットした値は先頭 6 文字以外を伏せて表示する（レポートへの転記で漏らさないため）。
結果は「候補」なので、実キーかダミーかは文脈を読んで判断すること。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

PATTERNS: dict[str, re.Pattern[str]] = {
    "Anthropic キー": re.compile(r"sk-ant-[A-Za-z0-9]+-[A-Za-z0-9_\-]{20,}"),
    "OpenAI キー": re.compile(r"sk-(?:proj-|svcacct-|admin-)?(?!ant-)[A-Za-z0-9_\-]{20,}"),
    "Google/Gemini キー": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "Groq キー": re.compile(r"gsk_[A-Za-z0-9]{40,}"),
    "Hugging Face トークン": re.compile(r"hf_[A-Za-z0-9]{30,}"),
    "xAI キー": re.compile(r"xai-[A-Za-z0-9]{40,}"),
    "LangSmith キー": re.compile(r"lsv2_(?:pt|sk)_[a-f0-9]{32}_[a-f0-9]{10}"),
    "Replicate トークン": re.compile(r"r8_[A-Za-z0-9]{30,}"),
    "Pinecone キー": re.compile(r"pcsk_[A-Za-z0-9_]{30,}"),
    "AWS アクセスキー": re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    "GitHub トークン": re.compile(r"(?:ghp|gho|ghs|ghu)_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{50,}"),
    "Slack トークン": re.compile(r"xox[abprs]-[A-Za-z0-9\-]{10,}"),
    "秘密鍵": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "汎用の key/secret 代入": re.compile(
        r"(?i)\b([a-z_]*(?:api[_-]?key|secret|token|password|passwd))\b\s*[:=]\s*['\"]?([^\s'\"#,]{12,})"
    ),
}
# 汎用パターンでダミー・コード参照とみなすもの
DUMMY = re.compile(
    r"(?i)your[_-]|example|placeholder|dummy|changeme|xxxx|\*\*\*|<[^>]*>|"
    r"os\.getenv|os\.environ|st\.secrets|getpass|\$\{"
)
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "env", "node_modules",
             ".mypy_cache", ".pytest_cache", "site-packages", "skills"}
SKIP_SUFFIX = {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip",
               ".whl", ".so", ".dll", ".exe", ".lock", ".svg", ".woff", ".woff2"}
MAX_BYTES = 2_000_000


def mask(s: str) -> str:
    return s[:6] + "*" * min(max(0, len(s) - 6), 24)


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    hits = 0
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(p in SKIP_DIRS or p.endswith("-workspace") for p in rel.parts[:-1]):
            continue
        if not path.is_file() or path.suffix.lower() in SKIP_SUFFIX:
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            seen: set[str] = set()
            for label, pat in PATTERNS.items():
                for m in pat.finditer(line):
                    value = m.group(m.lastindex) if m.lastindex else m.group(0)
                    if label.startswith("汎用"):
                        # ダミー値・コード（関数呼び出し/属性参照）・既に固有パターンで検出済みは除外
                        if DUMMY.search(line) or re.search(r"[().\[]", value) or value in seen:
                            continue
                        if any(value in s or s in value for s in seen):
                            continue
                    seen.add(value)
                    hits += 1
                    print(f"{rel.as_posix()}:{lineno}\t{label}\t{mask(value)}")
    print(f"--- 秘密情報候補: {hits} 件 ---")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
