"""ライティング機能の定義。

各機能を Feature として宣言的に定義し、app.py 側でフォームを自動生成する。
新しい機能を足したいときはこのファイルに Feature を1つ追加するだけでよい。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Literal


@dataclass
class Field:
    """入力フォームの1項目。"""
    key: str
    label: str
    kind: Literal["text_area", "text_input", "select", "slider"] = "text_area"
    placeholder: str = ""
    help: str = ""
    required: bool = False
    options: list[str] = field(default_factory=list)   # select 用
    default: object = None                              # select / slider の初期値
    height: int = 160                                   # text_area の高さ
    min: int = 0                                        # slider 用
    max: int = 100                                      # slider 用
    step: int = 1                                       # slider 用


@dataclass
class Feature:
    """1つのライティング機能。"""
    id: str
    name: str
    icon: str
    description: str
    fields: list[Field]
    build_prompt: Callable[[dict], str]
    system_instruction: str = (
        "あなたは優秀な日本語のプロライターです。"
        "自然で読みやすく、目的に的確に沿った文章を作成します。"
        "余計な前置きや自己言及はせず、成果物だけを出力してください。"
    )
    temperature: float = 0.7


# 共通で使うトーンの選択肢
TONES = ["フォーマル / 丁寧", "カジュアル / 親しみやすい", "ビジネス", "熱意のある", "淡々と客観的"]


# --- 各機能のプロンプト生成関数 -------------------------------------------------

def _blog_prompt(v: dict) -> str:
    return f"""次の条件でブログ記事を執筆してください。

# テーマ
{v['topic']}

# 含めたいキーワード
{v.get('keywords') or '（指定なし）'}

# 想定読者
{v.get('audience') or '一般読者'}

# トーン
{v['tone']}

# 目安の文字数
約 {v['length']} 字

# 出力の要件
- 読者を引き込む導入で始める
- Markdown の見出し（##）で章立てし、構成を分かりやすく
- 必要に応じて箇条書きや具体例を使う
- 最後に簡潔なまとめを入れる
"""


def _email_prompt(v: dict) -> str:
    return f"""次のメールに対する返信文を作成してください。

# 受け取ったメール本文
{v['original']}

# 返信で伝えたい内容・要点
{v['points']}

# トーン
{v['tone']}

# 出力の要件
- 件名（Re: 付き）と本文を出す
- 適切な宛名・挨拶・結びを含める
- 簡潔かつ失礼のない表現にする
"""


def _summary_prompt(v: dict) -> str:
    return f"""次の文章を要約してください。

# 対象の文章
{v['text']}

# 出力形式
{v['format']}

# 分量
{v['length']}

# 出力の要件
- 元の文章の重要な論点を漏らさない
- 事実を歪めず、原文にない情報を足さない
"""


def _proofread_prompt(v: dict) -> str:
    return f"""次の文章を校正・推敲してください。

# 対象の文章
{v['text']}

# 出力の要件
- まず「修正後の文章」を全文で提示する
- その後に「## 主な修正点」として、誤字脱字・文法・言い回しの改善点を箇条書きで説明する
- 元の意味やニュアンスは変えない
"""


def _rewrite_prompt(v: dict) -> str:
    return f"""次の文章を、指定したトーンに合わせてリライトしてください。

# 元の文章
{v['text']}

# 目指すトーン
{v['tone']}

# 追加の指示
{v.get('instruction') or '（特になし）'}

# 出力の要件
- 内容・主旨は保ったまま、表現・語調のみを調整する
- リライト後の文章のみを出力する
"""


def _sns_prompt(v: dict) -> str:
    return f"""次のテーマで SNS 投稿文を作成してください。

# テーマ・伝えたいこと
{v['topic']}

# プラットフォーム
{v['platform']}

# トーン
{v['tone']}

# 出力の要件
- プラットフォームの文化・文字数感に合わせる
- 目を引く書き出しにする
- 適切なハッシュタグを数個添える
- パターン違いを3案提示する
"""


def _title_prompt(v: dict) -> str:
    return f"""次の内容に対するタイトル・見出し案を作成してください。

# 内容・本文
{v['content']}

# 用途
{v['purpose']}

# 出力の要件
- 魅力的で内容を的確に表すものを10案
- クリックしたくなる表現を意識する
- 番号付きリストで出力する
"""


def _translate_prompt(v: dict) -> str:
    return f"""次の文章を翻訳してください。

# 対象の文章
{v['text']}

# 翻訳先の言語
{v['target_lang']}

# 出力の要件
- 自然でこなれた表現にする（直訳を避ける）
- 文脈・トーンを保つ
- 翻訳結果のみを出力する
"""


def _idea_prompt(v: dict) -> str:
    return f"""次のテーマについて、アイデア・切り口をブレインストーミングしてください。

# テーマ
{v['topic']}

# 目的・背景
{v.get('context') or '（特になし）'}

# 出力の要件
- 多様な角度から {v['count']} 個のアイデアを出す
- 各アイデアに一言の補足を添える
- 番号付きリストで出力する
"""


# --- 機能一覧 -----------------------------------------------------------------

FEATURES: list[Feature] = [
    Feature(
        id="blog",
        name="ブログ記事執筆",
        icon="📝",
        description="テーマとキーワードから、構成のととのったブログ記事を執筆します。",
        build_prompt=_blog_prompt,
        fields=[
            Field("topic", "記事のテーマ", "text_input", required=True,
                  placeholder="例：初心者向けの朝活のはじめ方"),
            Field("keywords", "含めたいキーワード", "text_input",
                  placeholder="例：習慣化, 早起き, 生産性", help="カンマ区切りなど自由に"),
            Field("audience", "想定読者", "text_input",
                  placeholder="例：忙しい社会人"),
            Field("tone", "トーン", "select", options=TONES, default=TONES[1]),
            Field("length", "目安の文字数", "slider",
                  default=1500, min=300, max=5000, step=100),
        ],
    ),
    Feature(
        id="email",
        name="メール返信",
        icon="✉️",
        description="受け取ったメールと伝えたい要点から、返信文を作成します。",
        build_prompt=_email_prompt,
        temperature=0.5,
        fields=[
            Field("original", "受け取ったメール本文", required=True,
                  placeholder="返信したいメールを貼り付けてください", height=180),
            Field("points", "返信で伝えたい要点", required=True,
                  placeholder="例：日程は水曜でOK。資料は明日送る。", height=120),
            Field("tone", "トーン", "select", options=TONES, default=TONES[2]),
        ],
    ),
    Feature(
        id="summary",
        name="文章要約",
        icon="📄",
        description="長い文章を、指定した形式・分量に要約します。",
        build_prompt=_summary_prompt,
        temperature=0.3,
        fields=[
            Field("text", "要約したい文章", required=True,
                  placeholder="要約したい文章を貼り付けてください", height=240),
            Field("format", "出力形式", "select",
                  options=["箇条書き（要点整理）", "3行まとめ", "1段落の文章", "見出し付きの構造化要約"],
                  default="箇条書き（要点整理）"),
            Field("length", "分量", "select",
                  options=["ごく短く", "標準", "やや詳しく"], default="標準"),
        ],
    ),
    Feature(
        id="proofread",
        name="校正・推敲",
        icon="🔍",
        description="誤字脱字・文法・言い回しをチェックし、改善案を示します。",
        build_prompt=_proofread_prompt,
        temperature=0.2,
        fields=[
            Field("text", "チェックしたい文章", required=True,
                  placeholder="校正したい文章を貼り付けてください", height=240),
        ],
    ),
    Feature(
        id="rewrite",
        name="リライト・トーン調整",
        icon="🎨",
        description="内容を保ったまま、文章の語調・トーンを変えます。",
        build_prompt=_rewrite_prompt,
        fields=[
            Field("text", "元の文章", required=True,
                  placeholder="リライトしたい文章を貼り付けてください", height=200),
            Field("tone", "目指すトーン", "select", options=TONES, default=TONES[0]),
            Field("instruction", "追加の指示", "text_input",
                  placeholder="例：もっと短く、専門用語を減らして"),
        ],
    ),
    Feature(
        id="sns",
        name="SNS投稿文",
        icon="📣",
        description="テーマから、各SNS向けの投稿文を複数案つくります。",
        build_prompt=_sns_prompt,
        temperature=0.9,
        fields=[
            Field("topic", "テーマ・伝えたいこと", required=True,
                  placeholder="例：新しくブログを始めたことの告知", height=120),
            Field("platform", "プラットフォーム", "select",
                  options=["X (Twitter)", "Instagram", "Facebook", "LinkedIn", "Threads"],
                  default="X (Twitter)"),
            Field("tone", "トーン", "select", options=TONES, default=TONES[1]),
        ],
    ),
    Feature(
        id="title",
        name="タイトル・見出し生成",
        icon="🏷️",
        description="本文や概要から、魅力的なタイトル案を複数出します。",
        build_prompt=_title_prompt,
        temperature=0.9,
        fields=[
            Field("content", "内容・本文", required=True,
                  placeholder="タイトルを付けたい内容や本文を貼り付けてください", height=200),
            Field("purpose", "用途", "select",
                  options=["ブログ記事", "YouTube動画", "プレゼン資料", "メルマガ", "その他"],
                  default="ブログ記事"),
        ],
    ),
    Feature(
        id="translate",
        name="翻訳",
        icon="🌐",
        description="自然でこなれた表現で、文章を翻訳します。",
        build_prompt=_translate_prompt,
        temperature=0.3,
        fields=[
            Field("text", "翻訳したい文章", required=True,
                  placeholder="翻訳したい文章を貼り付けてください", height=200),
            Field("target_lang", "翻訳先の言語", "select",
                  options=["英語", "日本語", "中国語（簡体字）", "韓国語", "フランス語", "スペイン語", "ドイツ語"],
                  default="英語"),
        ],
    ),
    Feature(
        id="idea",
        name="アイデア出し",
        icon="💡",
        description="テーマからネタ・切り口をブレインストーミングします。",
        build_prompt=_idea_prompt,
        temperature=1.0,
        fields=[
            Field("topic", "テーマ", "text_input", required=True,
                  placeholder="例：ブログの記事ネタ"),
            Field("context", "目的・背景", "text_input",
                  placeholder="例：副業ブログ、読者は20代会社員"),
            Field("count", "アイデアの数", "slider",
                  default=10, min=3, max=30, step=1),
        ],
    ),
]


def get_feature(feature_id: str) -> Feature | None:
    return next((f for f in FEATURES if f.id == feature_id), None)
