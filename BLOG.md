# 「機能を足すのが一瞬」なAIライティングツールの作り方 — Streamlit × Gemini の設計を読み解く

## この記事で作る（読む）もの

ブログ執筆、メール返信、要約、校正、翻訳、SNS投稿文…といった **9種類のAIライティング機能** を、サイドバーで切り替えて使える個人用Webアプリです。UIは [Streamlit](https://streamlit.io/)、文章生成は Google の **Gemini API** が担当します。

でも、この記事で一番おもしろいのは機能の数ではありません。**「新しい機能を追加するとき、画面のコードには一切触らなくていい」** という設計です。ここを軸に読み解いていきます。

---

## 全体像：たった3つのファイル

このアプリは3ファイルで、依存の向きが一方向に整理されています。

```
app.py  ──►  features.py     （何を作るか＝機能の定義）
   │
   └─────►  gemini_client.py  （どう生成するか＝AIとの通信）
```

役割を一言で言うと、こうです。

| ファイル | 役割 | たとえるなら |
|---|---|---|
| `features.py` | 機能の「中身」を定義する | 料理の**レシピ集** |
| `app.py` | 画面を描く汎用シェル | レシピ通りに動く**キッチン** |
| `gemini_client.py` | Gemini APIとの通信担当 | 食材を運ぶ**配達業者** |

ポイントは、**キッチン（app.py）はレシピの中身を知らない** こと。レシピが増えても、キッチンの作りは変えなくていい。この分離が全ての鍵です。

---

## 主役 `features.py`：機能を「データ」として宣言する

普通のアプリだと「ブログ機能の画面を作る関数」「要約機能の画面を作る関数」…と、機能ごとに画面コードを書きがちです。このアプリはそうしません。**機能を"データ"として書きます。**

### 2つの設計図（データクラス）

まず、部品となる箱が2つ定義されています。

**`Field`** = 入力フォームの1項目（テキスト欄、選択肢、スライダーなど）

```python
@dataclass
class Field:
    key: str        # プロンプトから値を取り出すときのキー
    label: str      # 画面に表示するラベル
    kind: Literal["text_area", "text_input", "select", "slider"] = "text_area"
    required: bool = False   # 必須入力か
    options: list[str] = ...  # select の選択肢
    # ... 他にも placeholder, default, min/max など
```

**`Feature`** = 1つの機能まるごと

```python
@dataclass
class Feature:
    id: str
    name: str                            # 「ブログ記事執筆」など
    icon: str                            # 「📝」
    fields: list[Field]                  # 入力フォームの構成
    build_prompt: Callable[[dict], str]  # 入力値からプロンプト文を組み立てる関数
    system_instruction: str = "あなたは優秀な日本語のプロライターです。…"
    temperature: float = 0.7             # 生成の"ふり幅"
```

注目したいのは `build_prompt` が **「関数そのもの」を値として持っている** ところです。Python では関数もデータのように変数に入れられるので、「この機能は入力値をこう料理してプロンプトにする」という手順を、機能定義の中に同梱できるわけです。

### 実際の機能定義を見てみる

たとえば「ブログ記事執筆」機能はこう書かれています。

```python
Feature(
    id="blog",
    name="ブログ記事執筆",
    icon="📝",
    build_prompt=_blog_prompt,          # ← プロンプトの作り方
    fields=[
        Field("topic", "記事のテーマ", "text_input", required=True, ...),
        Field("keywords", "含めたいキーワード", "text_input", ...),
        Field("tone", "トーン", "select", options=TONES, default=TONES[1]),
        Field("length", "目安の文字数", "slider", default=1500, min=300, max=5000, step=100),
    ],
),
```

そして、対応するプロンプト生成関数はこんな感じ。入力された値（`v`）を日本語の指示文に流し込んでいるだけです。

```python
def _blog_prompt(v: dict) -> str:
    return f"""次の条件でブログ記事を執筆してください。

# テーマ
{v['topic']}

# トーン
{v['tone']}
...
"""
```

ここで **規約が1つ** あります。`Field("topic", ...)` の `"topic"` と、プロンプト側の `v['topic']` は **同じキーで揃える** こと。フォームで入力された値が `values["topic"]` に入り、それがプロンプト関数に渡るので、キーが一致していないと繋がりません。

### 機能ごとの"性格"は temperature で調整

`temperature`（温度）は、AIの回答の"ばらけ具合"を決めるパラメータです。このアプリは機能ごとに賢く使い分けています。

- **低め（0.2〜0.3）**：校正・要約・翻訳 → 事実を歪めず、堅実に
- **標準（0.7）**：ブログ・リライト → バランス型
- **高め（0.9〜1.0）**：SNS・アイデア出し → 発想を広げて

同じAIでも、「正確さが欲しいタスク」と「面白さが欲しいタスク」で振る舞いを変えている、という設計思想が読み取れます。

---

## 縁の下 `gemini_client.py`：AIとの通信を薄く包む

このファイルは Gemini API の SDK（`google-genai`）を、使いやすい形に **薄くラップ** しているだけです。核心は `stream()` メソッド。

```python
def stream(self, prompt, *, model, system_instruction, temperature) -> Iterator[str]:
    config = types.GenerateContentConfig(
        temperature=temperature,
        system_instruction=system_instruction,
    )
    response = self._client.models.generate_content_stream(...)
    for chunk in response:
        if chunk.text:
            yield chunk.text      # ← 生成された文字を少しずつ返す
```

`yield` に注目してください。これは「全部できあがってから返す」のではなく、**AIが書いた端から文字を少しずつ流す** 仕組み（ストリーミング）です。ChatGPT などで文字がパラパラっと出てくる、あの体験を実現している部分です。

`generate()` という一括版もありますが、中身は `stream()` の結果を繋げているだけ。基本はストリーミングで使う設計です。

> ⚠️ ちなみに設計メモとして重要なのが、ここで使っているのは **新しい `google-genai`**（`from google import genai`）という点。名前がそっくりな旧SDK `google-generativeai` とはAPIが別物なので、ネットのサンプルを貼るときは注意が必要です。

---

## キッチン `app.py`：機能を知らない、汎用の画面

いよいよ主役級の「賢さ」が詰まった `app.py` です。何度も言いますが、このファイルには **「ブログ用の処理」も「要約用の処理」も一切ありません**。`FEATURES` に書かれた内容を、機械的に画面へ変換するだけです。

### ① フォームを自動生成する `render_field`

`Field.kind`（種類）を見て、対応するStreamlitの部品に振り分けます。

```python
def render_field(f: Field):
    if f.kind == "text_input":
        return st.text_input(...)
    if f.kind == "select":
        return st.selectbox(...)
    if f.kind == "slider":
        return st.slider(...)
    return st.text_area(...)   # 既定は複数行テキスト
```

これが「翻訳」的な役割です。**「slider という種類」→「Streamlitのスライダー部品」** と対応づけているだけ。だから機能側は "slider" と書くだけで、実際のウィジェットは知らなくていい。

### ② フォームを組み立て、必須チェックする `render_form`

機能の `fields` を順に回して入力欄を並べ、「✨ 生成する」が押されたら値を集めます。

```python
for f in feature.fields:
    values[f.key] = render_field(f)   # キーごとに値を格納

# 必須項目が空なら警告して止める
missing = [f.label for f in feature.fields
           if f.required and not str(values.get(f.key, "")).strip()]
if missing:
    st.warning("次の項目を入力してください： " + " / ".join(missing))
    return None
```

`required=True` の項目が空欄なら、そこで処理を止めて警告を出す。この検証も **全機能で共通** の仕組みで自動的に効きます。

### ③ 全体を束ねる `main`

流れはとてもシンプルで、読むと処理の全体像がそのまま分かります。

```python
def main():
    feature, api_key, model = render_sidebar()   # ① 機能・APIキー・モデルを選ぶ
    values = render_form(feature)                # ② フォームを描いて入力を取る
    if values is None: return                    #    （未送信 or 必須未入力なら止まる）

    prompt = feature.build_prompt(values)        # ③ 機能ごとのプロンプトを組み立てる

    client = GeminiClient(api_key)
    result = st.write_stream(                    # ④ 生成結果をリアルタイム表示
        client.stream(prompt, model=model,
                      system_instruction=feature.system_instruction,
                      temperature=feature.temperature)
    )

    st.download_button("⬇️ テキストを保存", data=result, ...)  # ⑤ 保存ボタン
```

`st.write_stream()` が、先ほどの「文字を少しずつ流す」`stream()` を受け取って、画面にリアルタイムで書き出してくれます。ここで `app.py` と `gemini_client.py` が噛み合うわけです。

### わざと「雑」にしているエラー処理

生成部分は、あえて広めに例外をキャッチして、原因をそのまま画面に出しています。

```python
except Exception as e:  # noqa: BLE001 — 個人用ツールとして、原因をそのまま表示
    st.error(f"生成中にエラーが発生しました：{e}")
```

一般的には「なんでもキャッチ」は避けるべき書き方ですが、これは **個人用ツールとしてデバッグしやすさを優先した意図的な設計** です。エラーの中身が丸見えな方が、自分で使うぶんには直しやすい、という判断ですね。

---

## この設計の"うまみ"：機能追加が一瞬になる

ここまで読むと、冒頭の「機能を足すのが一瞬」の意味が分かります。たとえば「敬語変換」機能を新しく足したくなったら——

1. `features.py` に `Feature(...)` を **1つ追加** する
2. プロンプトを作る関数を **1つ書く**

これだけ。フォームの描画も、必須チェックも、ストリーミング表示も、ダウンロードボタンも、**`app.py` が自動で面倒を見てくれます。** `app.py` は一切触りません。

これは **「データ駆動設計（宣言的設計）」** と呼ばれる考え方です。「どう動かすか（手続き）」を毎回書くのではなく、「何であるか（データ）」を宣言すれば、共通の仕組みがよしなに動かしてくれる。同じパターンの機能がたくさん並ぶアプリで、絶大な効果を発揮します。

---

## まとめ

| 学べたポイント | 中身 |
|---|---|
| **関心の分離** | 「機能定義」「画面」「API通信」を3ファイルにきれいに分けた |
| **一方向の依存** | `app.py → features / gemini_client`。逆向きの依存がなく見通しがいい |
| **データ駆動設計** | 機能を"データ"で宣言し、画面は機械的に生成。追加が激ラク |
| **ストリーミング** | `yield` と `st.write_stream` で文字をリアルタイム表示 |
| **意図的な割り切り** | エラーを握って丸見えにするなど、個人用ならではの現実的な判断 |

「機能ごとに画面を書く」のではなく「機能をデータで書いて、画面は1つに共通化する」。この発想の転換が、このアプリの設計の核心でした。
