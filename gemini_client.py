"""Gemini API を薄くラップするクライアント。

google-genai SDK を利用する。API キーは引数 or 環境変数 GEMINI_API_KEY から取得。
"""
from __future__ import annotations

from typing import Iterator

from google import genai
from google.genai import types


# 利用可能なモデル（新しい・高性能なものを優先）
AVAILABLE_MODELS = [
    "gemini-3.5-flash",       # 速くて高品質。日常用途の既定（2.5-flash の後継）
    "gemini-3.1-pro-preview", # 高品質。長文・難しい生成向け（プレビュー）
    "gemini-3.1-flash-lite",  # 安価・低レイテンシの予備
]
DEFAULT_MODEL = AVAILABLE_MODELS[0]


class GeminiClient:
    """テキスト生成用のシンプルなラッパー。"""

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("API キーが指定されていません。")
        self._client = genai.Client(api_key=api_key)

    def stream(
        self,
        prompt: str,
        *,
        model: str = DEFAULT_MODEL,
        system_instruction: str | None = None,
        temperature: float = 0.7,
    ) -> Iterator[str]:
        """生成テキストをチャンク単位で逐次返す（ストリーミング）。"""
        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction,
        )
        response = self._client.models.generate_content_stream(
            model=model,
            contents=prompt,
            config=config,
        )
        for chunk in response:
            if chunk.text:
                yield chunk.text

    def generate(
        self,
        prompt: str,
        *,
        model: str = DEFAULT_MODEL,
        system_instruction: str | None = None,
        temperature: float = 0.7,
    ) -> str:
        """生成テキストを一括で返す。"""
        return "".join(
            self.stream(
                prompt,
                model=model,
                system_instruction=system_instruction,
                temperature=temperature,
            )
        )
