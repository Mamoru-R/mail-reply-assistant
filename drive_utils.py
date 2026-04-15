import os
import streamlit as st
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaInMemoryUpload
import io

# 必要であればスコープを変更
SCOPES = ['https://www.googleapis.com/auth/drive']

def get_drive_service():
    """
    Google Drive APIのServiceオブジェクトを取得する。
    st.secrets から認証情報を読み込む。
    """
    if "gcp_service_account" not in st.secrets:
        # Development mode or not configured
        return None
    
    # st.secretsから認証情報を辞書形式で取得
    service_account_info = st.secrets["gcp_service_account"]
    creds = service_account.Credentials.from_service_account_info(
        service_account_info, scopes=SCOPES
    )
    service = build('drive', 'v3', credentials=creds)
    return service

def download_file(file_name, local_path):
    """
    指定されたファイル名のファイルをGoogle Driveから探し、local_pathにダウンロードする。
    ファイルがない場合は何もしない（初回起動時など）。
    """
    service = get_drive_service()
    if not service:
        print("Drive Service not configured. Using local file only.")
        return

    try:
        # ファイルIDを検索
        results = service.files().list(
            q=f"name = '{file_name}' and trashed = false",
            fields="files(id, name)").execute()
        files = results.get('files', [])

        if not files:
            print(f"File '{file_name}' not found in Drive. Will use local default.")
            return

        file_id = files[0]['id']
        request = service.files().get_media(fileId=file_id)
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while done is False:
            status, done = downloader.next_chunk()
        
        # ローカルに保存
        with open(local_path, "wb") as f:
            f.write(fh.getbuffer())
        
        print(f"Downloaded '{file_name}' from Drive.")

    except Exception as e:
        st.error(f"Google Drive sync error (download): {e}")

def update_file(file_name, local_path):
    """
    ローカルファイルのコンテンツで、Google Drive上の同名ファイルを更新する。
    ファイルがなければ新規作成する。
    """
    service = get_drive_service()
    if not service:
        return

    try:
        # ファイルIDを検索
        results = service.files().list(
            q=f"name = '{file_name}' and trashed = false",
            fields="files(id, name)").execute()
        files = results.get('files', [])

        media = MediaInMemoryUpload(open(local_path, 'rb').read(), resumable=True)

        if not files:
            # 新規作成
            file_metadata = {'name': file_name}
            service.files().create(body=file_metadata, media_body=media, fields='id').execute()
            print(f"Created '{file_name}' in Drive.")
        else:
            # 更新 (最初の1つだけ)
            file_id = files[0]['id']
            # updateメソッドはmetadataのみ更新する場合もあるので、media_bodyでコンテンツ更新
            service.files().update(fileId=file_id, media_body=media).execute()
            print(f"Updated '{file_name}' in Drive.")

    except Exception as e:
        st.error(f"Google Drive sync error (update): {e}")
