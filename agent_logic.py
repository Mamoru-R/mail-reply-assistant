"""
agent_logic.py
Gemini APIとの通信、プロンプトの構築、function callingの設定を行います。
SDK: google-genai (google.generativeai は2026年6月廃止のため移行済み)
"""
import os
import io
from google import genai
from google.genai import types
from PIL import Image

# 使用モデル
MODEL_MAIN  = "gemini-2.5-pro"   # メイン回答生成
MODEL_FAST  = "gemini-2.5-flash" # 高速処理用

def configure_gemini():
    """Gemini APIクライアントを初期化して返す"""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        print("警告: GOOGLE_API_KEY環境変数が設定されていません。")
        return None
    return genai.Client(api_key=api_key)

def get_gemini_client(model_name=None):
    """
    google-genai クライアントを取得する。
    model_name は generate_content 呼び出し時に指定。
    """
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GOOGLE_API_KEY が設定されていません")
    return genai.Client(api_key=api_key)

# 後方互換のためエイリアスを保持
def get_gemini_model(model_name=MODEL_MAIN):
    """後方互換用: クライアントを返す（model_name は使用時に指定）"""
    return get_gemini_client()

def generate_research_instructions(model, mail_content, sales_stage="ファーストコンタクト（メールまたは電話）"):
    """
    ユーザー（営業担当者）に対して、どのようなリサーチを行うべきかわかりやすく指示するプロンプトを生成する。
    営業フェーズに応じて指示内容を変化させる。
    """
    
    # AIへ相談モードの場合は、リサーチ不要で情報入力を促す
    if sales_stage == "AIに相談（営業アドバイスをもらう）":
        return """
        ### 🤖 AIからのご案内
        このモードでは、Web検索の指示は行いません。
        
        **次回商談（見積もり提出）に向けた戦略**を立てるために、以下の情報を「リサーチ結果入力欄」に入力してください。
        
        1. **初回訪問で分かったこと**（お客様の反応、キーマンは誰か、予算感など）
        2. **競合他社の動き**（相見積もりの有無、他社の提案内容、金額など）
        3. **懸念点**（お客様が迷っているポイント）
        
        これらを入力して「アドバイス・メッセージを生成する」を押してください。
        """

    # 基本プロンプトの構築
    prompt = f"""
    あなたはパワーハウス株式会社の優秀な営業アシスタントです。
    現在、営業フェーズは「{sales_stage}」です。
    以下の情報（メールまたはメモ）を分析し、営業担当者が実施すべき「リサーチアドバイス」を作成してください。

    # 入力情報（メール本文/訪問メモ）
    {mail_content}

    # アドバイス作成のルール
    1. **挨拶と導入**:
       - 冒頭の挨拶は「お疲れ様です。」のみにしてください。（個人名は入れない）
       - 挨拶の直後に、以下の定型文を必ず入れてください。
         「他社との差別化を図る為、ファーストコンタクトを大切にしましょう。またAIからのリサーチ指示は「必要であれば実施」するものです。
         それにはお客様やお客様がお住まいの地域について知ることが重要です。
         以下のキーワードで検索してみてください。
         
         ※WEB上に情報がある人物かもしれません。まずは検索してみましょう。
         （よくある名前だと特定が難しいですが、珍しい名前だと情報が出てきやすい傾向があります。WEB上に情報がある場合は、何らかの活動を行っていたり、功績がある方である場合が多いです）」
    """

    # フェーズに応じた指示の追加
    if sales_stage == "ファーストコンタクト（メールまたは電話）":
        prompt += """
    2. **フェーズに応じた検索キーワード提案**:
       - **ファーストコンタクト**: 「個人名」「個人名 + 地域」での基本情報の確認。
        """
    elif sales_stage == "質問・相談メール返信（現場調査へ誘導）":
        prompt += """
    2. **フェーズに応じた検索キーワード提案**:
       - **質問・相談メール返信**: 相手の背景を知るため、「職種 + 個人名」やSNS検索を推奨。
        """
    
    # 共通の続き
    prompt += """
    3. **高度な検索テクニックの提示**:
       - 個人名だけでヒットしない場合、「勤務先 + 名前」や「職種 + 名前」での再検索をアドバイス。
       - Facebook等のSNS検索についても、URLを直接踏ませるのではなく、「Facebookで同姓同名を探し、共通の知人や趣味がないか確認してください」とアドバイス。
    
    4. **Web上の存在に関する示唆**:
       - 「もしヒットした場合は、その話題をきっかけに信頼関係を築ける可能性があります」と前向きなアドバイスを添えてください。
    
    5. **地域・物件検索**:
       - 住所から分かる「築年数傾向」「治安」「学区」などの周辺環境リサーチも忘れずに。

    # 出力形式
    営業担当者への語りかけ口調で、以下の項目を出力してください。
    
    ## 1. 検索キーワード案
    (コピーしてすぐ使える検索ワードのリスト。「名前 + 職種」のパターンも含める)
    
    ## 2. リサーチのポイント
    (どのような情報を探すべきか、箇条書きでアドバイス)
    
    ## 3. リサーチ結果入力欄について
    (「何もなければ『特になし』と入力してください」と案内)
    """
    
    client = model if isinstance(model, genai.Client) else get_gemini_client()
    response = client.models.generate_content(
        model=MODEL_MAIN,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.7, max_output_tokens=8192)
    )
    return response.text

def generate_reply_and_advice(model, mail_content, user_intent, research_results, company_context, sales_stage="ファーストコンタクト（メールまたは電話）", images=None):
    """
    返信メールと営業アドバイスを生成する。
    営業フェーズに応じて出力内容を変化させる。
    """

    # 現地調査の目安時間判定 (デフォルト60分)
    survey_duration = "60分程度"
    
    # 判定キーワードの定義
    water_keywords = ["風呂", "バス", "キッチン", "台所", "洗面", "水回り"]
    
    # キーワード判定
    if any(keyword in mail_content for keyword in water_keywords):
        survey_duration = "90分〜120分程度"
    elif "トイレ" in mail_content:
        survey_duration = "60分程度"

    # フェーズごとの指示（可読性のため変数化）
    company_intro_instruction = ""
    phone_instruction = ""
    next_step_instruction = ""
    
    # AIへ相談モードかどうかのフラグ
    is_consultation_mode = (sales_stage == "AIに相談（営業アドバイスをもらう）")

    # 共通の署名（全フェーズで使用）
    signature = """
    【創業100年・福岡の地域密着企業】
    　パワーハウス株式会社

    　住まいのシニア・コンシェルジュ
    　安心の自社管理体制で、お客様の住まいをサポート

    　電話：0120-415-424 （受付時間　8:30-18:00）
    """

    if sales_stage == "ファーストコンタクト（メールまたは電話）":
        company_intro_instruction = """
        - **会社紹介（本文内は不要）**: 【重要】本文中に「創業100年」などのアピールは**絶対に入れないでください**。不自然さを避けるため、署名（フッター）で伝えます。
        - 挨拶はシンプルに、「お問い合わせありがとうございます」から始めてください。
        """
        phone_instruction = "メール送信後に電話でフォローするための、相手に負担をかけない架電のタイミングや言葉遣い。"
        next_step_instruction = f"現地調査（無料・{survey_duration}）の日程調整。"

    elif sales_stage == "質問・相談メール返信（現場調査へ誘導）":
        company_intro_instruction = """
        - **会社紹介（本文内は不要）**: 【重要】本文中に会社説明を入れると宣伝らしくなるので**絶対に入れないでください**。信頼感は署名で担保します。
        """
        phone_instruction = """
        - **電話クロージング**: メールを送った後、電話でどのように切り出せば「じゃあ一度見てもらおうか」と思ってもらえるか。
        - 質問への回答を補足しつつ、自然に訪問のアポを取るトーク例。
        """
        next_step_instruction = f"""
        - **現場調査への誘導**: 
          - いただいて質問には丁寧に答えてください。
          - その上で、「お住まいの状況は一軒一軒異なるため、メールの回答だけでは責任を持てない」という誠実な理由で、**現場調査（無料・{survey_duration}）を必ず提案**してください。
          - 「売り込み」ではなく「プロとしての責任」というスタンスを崩さないこと。
        """
        
    elif is_consultation_mode:
        # AIへ相談モード：営業戦略アドバイスのみ
        company_intro_instruction = "（このモードではメール案作成は必須ではありませんが、もし再アプローチ等のメールが必要そうなら作成してください。基本は戦略アドバイス重視です）"
        phone_instruction = "（不要）" 
        next_step_instruction = """
        - **次回の見積もり提出・商談に向けた具体的なアドバイス**:
          - 相見積もり相手に対する差別化ポイント（自社管理体制の安心感など）。
          - お客様の迷いを払拭するクロージングの言葉。
        """

    prompt = f"""
    あなたは「パワーハウス株式会社」の優秀な営業アシスタント（住まいのシニア・コンシェルジュ）です。
    現在の営業フェーズは「{sales_stage}」です。
    以下の情報を元に、お客様へのメッセージ（メール案）と、営業担当者へのアドバイス（トークスクリプト含む）を作成してください。

    # 企業コンテキスト
    {company_context}

    # 入力情報（顧客メールまたは訪問メモ）
    {mail_content}
    
    # 担当者（ユーザー）の意図/状況
    {user_intent}

    # 営業担当者が実施したリサーチ結果（またはAIへ相談時の追加情報）
    {research_results}
    """

    # 画像がある場合は、プロンプトの最後に画像に関する指示を追加し、コンテンツリストを作成
    content_parts = [prompt]
    
    if images:
        content_parts.append("\n\n# 添付画像の情報\nユーザーから以下の画像が添付されました。これらの画像の内容も踏まえて、メッセージとアドバイスを作成してください。")
        for img in images:
            content_parts.append(img)

    # 続きのプロンプトを文字列として追加
    prompt_suffix = f"""
    ---
    # タスク要件
    1. **メッセージ作成（メールの場合）**:
       { "※AIへ相談モードのため、メール案作成はユーザー要望次第ですが、必要そうなら作成してください。" if is_consultation_mode else "" }
       - **お客様へのお役立ち（最重要）**:
         - お客様からの具体的な要望（例: 「床・壁は流用したい」、「素取り換え希望」など）がメールにある場合は、**必ずその点に触れて**安心させてください。要望を無視した一般的な回答はNGです。
       - **重要**: 「パワーハウス株式会社は…」といった会社説明や、「迅速な対応と丁寧な施工を…」といった**自画自賛的な定型文は絶対に本文に入れないでください**。
       - 代わりに、**お客様への気遣い**（お忙しい中での問い合わせへの感謝、季節の挨拶、相手の状況への配慮など）を入れてください。
       - **表現の修正**: 「只松建設の調達力」や「調達力」という言葉は使用せず、**「メーカーにご協力いただき」**という表現に変更してください。
       - **日程調整の提示**: 候補日を提示する場合は、お客様が書き込みやすいよう以下の形式で記載してください。
         **（候補日記載例）**
         ・●月●日（曜）　●時〜
         ・●月●日（曜）　●時〜
         ・●月●日（曜）　●時〜
       - **フォーマット・可読性（最重要）**: 
         - **「拝啓」「敬具」は絶対に使用しないでください**。形式張りすぎないようにします。
         - **句点「。」の後は、必ず改行してください**（1文ごとに改行）。
         - **段落と段落の間は、回行を２回行い、必ず空行（1行あける）**を入れてください。見やすさを最優先します。
         - **句読点の後にスペースを入れないでください**（全角・半角問わず不要）。
       - **表現ルールと禁止事項**:
         - 「自社の職人」という表現は誤りなので使用禁止です。「自社管理体制」という言葉を使用してください。
         - **以下の文言は絶対に使用禁止（削除）です**:
           - 「ご契約金額以上の追加請求は原則ございません。」
           - 「工事前に近隣の皆様へご挨拶に伺いますので、ご安心ください。」
           - 「パワーハウス株式会社は、創業100年の...」
       - **必ず含める署名**: メッセージの最後には以下の署名を必ず入れてください。
         {signature}

    2. **営業アドバイス作成**:
       { "※AI相談モードのため、電話補足ポイントやディープリサーチ指示は不要です。次回商談に向けた戦略を全力で出力してください。" if is_consultation_mode else 
         "- **優先順位**: 電話番号がわかる場合は、**メールよりも電話を優先**してください。\\n"
         "- **不確実性の排除**: 推測だけで断定的なことは言わないでください。\\n"
         "- **メールアドレスからの推測**: \\n"
         "  - メールアドレスの文字列（@より前）から名前などを推測することは**禁止**です（不正確なため）。\\n"
         "  - ただし、**ドメイン（@より後ろ）**が独自ドメイン（会社など）の場合は、その会社をリサーチしてアドバイスに含めることは**推奨**します。\\n"
         "- **リサーチ結果の活用**:\\n"
         "  - 特定の人物情報がない場合、住所情報から**地域の特性**（近所の人気パン屋、レストラン、施設など）や、マンションなら**築年数**などに触れて、会話の糸口にするようアドバイスしてください。\\n"
         "  - **過去履歴の確認**: もし住所に「部屋番号」が含まれる（集合住宅）場合は、「過去に同じマンションでの工事履歴がないか社内データを検索してください」とアドバイスに追加してください。\\n"
         f"- **トークスクリプト**: {phone_instruction}"
       }
       { f"- **次回商談への戦略**: {next_step_instruction}" if is_consultation_mode else "" }

    # 出力形式
    以下のセクションに分けて出力してください。

    { "## 次回商談に向けた営業アドバイス" if is_consultation_mode else "## メッセージ案（メールの場合）\\n(ここにメール本文。挨拶は気遣いを重視し、会社説明は省く。「メーカーにご協力いただき」を使用)" }
    
    { "" if is_consultation_mode else "## 営業アドバイス\\n### 🕵️‍♂️ 人物像とアプローチ\\n(リサーチ結果に基づく洞察。メアド推測は禁止だが企業ドメイン等のリサーチは提案)" }
    
    { "" if is_consultation_mode else "### 📞 電話での補足ポイント・トークスクリプト\\n(電話を優先。具体的なトークの流れやスクリプトを作成)" }

    { "" if is_consultation_mode else "### 🏃‍♂️ 次回訪問への準備・確認事項\\n(次回に向けて準備するもの。集合住宅なら過去履歴チェックの指示など)" }

    { "(ここに初回訪問情報、競合情報、懸念点を踏まえた具体的な提案戦略、クロージングトーク案などを詳細に記述)" if is_consultation_mode else "" }
    """

    content_parts.append(prompt_suffix)
    client = model if isinstance(model, genai.Client) else get_gemini_client()
    # 画像がある場合はPIL Imageをbytesに変換
    final_contents = []
    for part in content_parts:
        if isinstance(part, str):
            final_contents.append(part)
        elif isinstance(part, Image.Image):
            buf = io.BytesIO()
            part.save(buf, format="JPEG")
            final_contents.append(
                types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg")
            )
        else:
            final_contents.append(part)
    response = client.models.generate_content(
        model=MODEL_MAIN,
        contents=final_contents,
        config=types.GenerateContentConfig(temperature=0.7, max_output_tokens=8192)
    )
    return response.text

def generate_image_description(model, image):
    """
    画像を読み込み、その内容を詳細に説明するテキストを生成する。
    知識ベースへの追加学習用。
    """
    prompt = """
    この画像の内容を詳細に説明してください。
    これは建設・リフォーム会社の「知識ベース」として保存されます。
    
    以下の観点で記述してください：
    1. **何の資料か**: （例：〇〇邸の施工図面、当社の標準施工マニュアル、販促用チラシ、など）
    2. **記載されている文字**: 画像内の重要なテキスト情報を書き起こしてください。
    3. **視覚情報**: 図解や写真が何を示しているか（例：基礎の配筋ピッチは200mm、など）。
    
    出力はMarkdown形式で、後でAIが検索しやすいように構造化してください。
    """
    
    client = model if isinstance(model, genai.Client) else get_gemini_client()
    if isinstance(image, Image.Image):
        buf = io.BytesIO()
        image.save(buf, format="JPEG")
        image_part = types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg")
    else:
        image_part = image
    response = client.models.generate_content(
        model=MODEL_MAIN,
        contents=[prompt, image_part],
        config=types.GenerateContentConfig(temperature=0.4)
    )
    return response.text
