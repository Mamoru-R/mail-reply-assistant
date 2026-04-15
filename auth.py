import streamlit as st
import hmac

def check_password():
    """
    パスワード認証を行う関数。
    st.secrets["password"] に設定されたパスワードと一致するか確認する。
    """
    
    # パスワードが設定されていない（開発環境など）場合はスキップするか、
    # あるいはデフォルトパスワードを設定するか。
    # ここでは、secretsに設定がなければ認証なしとする（または警告を出す）。
    if "password" not in st.secrets:
        st.warning("⚠️ .streamlit/secrets.toml に 'password' が設定されていません。")
        return True

    def password_entered():
        """パスワード入力後のチェック"""
        if hmac.compare_digest(st.session_state["password"], st.secrets["password"]):
            st.session_state["password_correct"] = True
            del st.session_state["password"]  # パスワードをセッションから削除
        else:
            st.session_state["password_correct"] = False

    # セッション状態の初期化
    if "password_correct" not in st.session_state:
        st.session_state["password_correct"] = False

    # 認証済みならTrueを返す
    if st.session_state["password_correct"]:
        return True

    # 未認証なら入力画面を表示
    st.text_input(
        "パスワードを入力してください", type="password", on_change=password_entered, key="password"
    )
    
    if "password_correct" in st.session_state and st.session_state["password_correct"] is False:
        st.error("😕 パスワードが違います")

    return False
