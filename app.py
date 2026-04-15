"""
app.py
Streamlitを使用したメール返信アシスタントのWeb UIアプリケーション。
"""
import streamlit as st
import os
import sys
from agent_logic import configure_gemini, get_gemini_model, generate_reply_and_advice, generate_research_instructions
import docx
from openpyxl import load_workbook
from pypdf import PdfReader
from PIL import Image
from PIL import Image
from agent_logic import generate_image_description
import auth
import drive_utils

# ページ設定
st.set_page_config(
    page_title="パワーハウス メール返信アシスタント",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# デプロイボタン等を隠すCSS
hide_streamlit_style = """
            <style>
            #MainMenu {visibility: hidden;}
            footer {visibility: hidden;}
            header {visibility: hidden;}
            .stDeployButton {display: none;}
            [data-testid="stDecoration"] {display: none;}
            [data-testid="stToolbar"] {visibility: hidden;}
            </style>
            """
st.markdown(hide_streamlit_style, unsafe_allow_html=True)

# タイトルと説明
st.title("🏠 パワーハウス メール返信＆営業アシスタント")
st.markdown("お客様からのメールを分析し、**リサーチアドバイス**と**返信メール案**を作成します。")

# パスワード認証 (Web用)
if not auth.check_password():
    st.stop()  # 認証されていない場合はここで停止

# 起動時にGoogle Driveから知識ベースを同期
# (キャッシュやセッションで無駄なダウンロードを抑える工夫も可能だが、まずは毎回同期)
company_context_path = "company_context.md" # 相対パスで扱う
if "drive_synced" not in st.session_state:
    drive_utils.download_file("company_context.md", company_context_path)
    st.session_state["drive_synced"] = True

# APIキーの埋め込み 
# (Web版では secrets.toml から取るのが理想だが、移行の簡単さ優先で既存コードを生かす。
#  ただし secrets があればそちらを優先するロジックを入れておく)
if "GOOGLE_API_KEY" in st.secrets:
    os.environ["GOOGLE_API_KEY"] = st.secrets["GOOGLE_API_KEY"]
else:
    # フォールバック (非推奨だがコード変更最小化のため)
    os.environ["GOOGLE_API_KEY"] = "AIzaSyBSNz3AzH7GdbCaXNw0y888W7bgdeGlnok"

# パス解決ヘルパー
def get_resource_path(filename):
    """
    実行ファイル化された場合(_MEIPASS)と、通常実行の場合でパスを使い分ける
    """
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, filename)
    return os.path.join(os.getcwd(), filename)

    return os.path.join(os.getcwd(), filename)

# Web版向けにパス解決を簡素化 (常にカレント)
def get_external_path(filename):
    return filename


# サイドバー：APIキー設定など
with st.sidebar:
    st.header("設定")
    
    # APIキー設定（埋め込み済みのため表示のみ、または非表示）
    st.success("✅ APIキーは設定済みです")
    
    # 完了ボタン
    if st.button("設定を更新"):
        configure_gemini()
        st.success("設定を更新しました")

    st.markdown("---")
    
    # 追加資料アップロード機能
    st.header("📚 知識ベースの更新")
    uploaded_file = st.file_uploader("追加資料をアップロード (PDF/TXT/Word/Excel/Image)", type=['pdf', 'txt', 'md', 'docx', 'xlsx', 'png', 'jpg', 'jpeg'])
    
    if uploaded_file is not None:
        if st.button("知識として取り込む"):
            with st.spinner("資料を読み込んでいます..."):
                try:
                    text_content = ""
                    if uploaded_file.name.endswith('.pdf'):
                        reader = PdfReader(uploaded_file)
                        text_content += f"\n\n# Added Content: {uploaded_file.name}\n"
                        for page in reader.pages:
                            text_content += page.extract_text() + "\n"
                    elif uploaded_file.name.lower().endswith(('.png', '.jpg', '.jpeg')):
                        # 画像の説明生成
                        image = Image.open(uploaded_file)
                        configure_gemini()
                        model = get_gemini_model()
                        description = generate_image_description(model, image)
                        st.info(f"生成された画像説明:\n{description}")
                        text_content += f"\n\n# Added Image Content: {uploaded_file.name}\n{description}\n"
                    elif uploaded_file.name.endswith('.docx'):
                        doc = docx.Document(uploaded_file)
                        text_content += f"\n\n# Added Content: {uploaded_file.name}\n"
                        for para in doc.paragraphs:
                            text_content += para.text + "\n"
                    elif uploaded_file.name.endswith('.xlsx'):
                        wb = load_workbook(uploaded_file, data_only=True)
                        text_content += f"\n\n# Added Content: {uploaded_file.name}\n"
                        for sheet in wb.sheetnames:
                            ws = wb[sheet]
                            text_content += f"\n## Sheet: {sheet}\n"
                            for row in ws.iter_rows(values_only=True):
                                # Noneを空文字にして結合
                                row_text = " ".join([str(cell) if cell is not None else "" for cell in row])
                                text_content += row_text + "\n"
                    else:
                        # Text or MD file
                        stringio = uploaded_file.getvalue().decode("utf-8")
                        text_content += f"\n\n# Added Content: {uploaded_file.name}\n" + stringio
                    
                    # 外部コンテキストファイルへの追記保存
                    company_context_path = "company_context.md"
                    
                    # もし外部ファイルがまだなければ（初回起動時など）、内部リソースからコピーして作成する
                    if not os.path.exists(company_context_path):
                         # Web版ではリソースパスの処理が異なる可能性があるが、一旦カレントになければ空作成なども考慮
                         # ここでは単純に追記モードで開くとファイルが作られるのでそのままいく
                         pass

                    # 追記
                    with open(company_context_path, "a", encoding="utf-8") as f:
                        f.write(text_content)
                    
                    # Google Driveへアップロード（更新）
                    drive_utils.update_file("company_context.md", company_context_path)

                    st.success(f"「{uploaded_file.name}」の内容を知識ベースに追加し、Google Driveに保存しました！")
                
                except Exception as e:
                    st.error(f"エラーが発生しました: {e}")

    st.markdown("---")
    
    # アプリ終了方法
    st.write("▼ アプリの終了")
    st.info("アプリを終了する際は、同時に立ち上がっている黒い画面（コマンドプロンプト）の「×」ボタンを押して閉じてください。")

# メインエリア (1カラム構成に変更)
st.subheader("📩 お客様からのメール / 訪問メモ")
mail_content = st.text_area(
    "内容をここに貼り付けてください",
    height=300,
    placeholder="例：\n氏名：〇〇 様\n住所：福岡市...\n問い合わせ内容：キッチンのリフォームを検討中..."
)

st.subheader("📷 添付画像 (現場写真など)")
uploaded_images = st.file_uploader("画像をアップロード（複数可）", type=['png', 'jpg', 'jpeg'], accept_multiple_files=True)
images_to_process = []
if uploaded_images:
    for img_file in uploaded_images:
        image = Image.open(img_file)
        images_to_process.append(image)
        st.image(image, caption=img_file.name, width=200)

st.subheader("🤔 営業担当者の意図")
user_intent = st.text_area(
    "返信の方向性や特記事項　※相見積の有無なども",
    height=100,
    placeholder="例：まずは現場調査のアポを取りたい。電話番号がわかるので電話もしたい。"
)

# 営業フェーズの選択
sales_stage = st.selectbox(
    "現在の営業フェーズを選択してください",
    [
        "ファーストコンタクト（メールまたは電話）",
        "質問・相談メール返信（現場調査へ誘導）",
        "AIに相談（営業アドバイスをもらう）"
    ],
    help="フェーズに合わせて、AIが検索指示やアドバイスの内容を調整します。"
)

# リサーチボタン
if st.button("１，リサーチアドバイスを生成"):
    if not mail_content:
        st.warning("メール内容を入力してください。")
    else:
        configure_gemini()
        model = get_gemini_model()
        with st.spinner("AIがリサーチ指示を考えています..."):
            instructions = generate_research_instructions(model, mail_content, sales_stage)
            st.session_state['research_instructions'] = instructions
            # アプリの構造が単純なため、rerunせずにそのまま表示フローへ進む方が自然だが、
            # instructionを見せた後に次の入力をしてほしいので、一度表示する。
            st.rerun()

# リサーチ指示の表示エリア
if 'research_instructions' in st.session_state:
    st.divider()
    st.subheader("🕵️ AIからのリサーチアドバイス")
    st.info(st.session_state['research_instructions'])

# リサーチ結果の入力
st.subheader("📝 リサーチ結果入力欄")

# プレースホルダーテキストの動的変更
research_placeholder = "リサーチで分かったこと（勤務先、出身校、趣味など）を入力してください。\n何もなければ「特になし」と入力してください。"
if sales_stage == "AIに相談（営業アドバイスをもらう）":
    research_placeholder = "ここに以下の情報を入力してください：\n1. 初回訪問で分かったこと\n2. 競合他社の動き\n3. 懸念点"
    
research_results = st.text_area(
    "リサーチ結果（または戦略立案のための情報）",
    height=150,
    placeholder=research_placeholder
)

# 企業コンテキストの読み込み
# 企業コンテキストの読み込み
company_context_path = "company_context.md"
# 外部ファイルがない場合は内部リソースを使う
if not os.path.exists(company_context_path):
    pass # ない場合は空で進むかデフォルト文言
    
if os.path.exists(company_context_path):
    with open(company_context_path, "r", encoding="utf-8") as f:
        company_context = f.read()
else:
    company_context = "企業情報が見つかりません。"

# 生成ボタン
generate_label = "２，アドバイス・メッセージを生成する"
if st.button(generate_label, type="primary"):
    if not mail_content:
        st.warning("メール内容を入力してください。")
    else:
        configure_gemini()
        model = get_gemini_model()
        with st.spinner("AIが最適な返信とアドバイスを作成中..."):
            response_text = generate_reply_and_advice(
                model, 
                mail_content, 
                user_intent, 
                research_results, 
                company_context,
                sales_stage,
                images=images_to_process
            )
            st.session_state['generated_response'] = response_text

# 生成結果の表示
if 'generated_response' in st.session_state:
    st.divider()
    st.subheader("🤖 生成結果")
    st.markdown(st.session_state['generated_response'])
