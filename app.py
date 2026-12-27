import os
import tempfile

import streamlit as st
import yt_dlp

st.set_page_config(page_title="ダウンローダー", page_icon="⬇️")

# アプリ内パスワード（Streamlit secrets の APP_PASSWORD）
password = st.secrets.get("APP_PASSWORD", "")
if password and not st.session_state.get("authed"):
    st.title("ダウンローダー")
    pw = st.text_input("パスワード", type="password")
    if st.button("入る"):
        if pw == password:
            st.session_state["authed"] = True
            st.rerun()
        else:
            st.error("パスワードが違います")
    st.stop()

st.title("ダウンローダー")
url = st.text_input("URL", placeholder="動画のURLを貼る")
fmt = st.radio("形式", ["mp4", "mp3"], horizontal=True)

if st.button("ダウンロード", type="primary"):
    if not url.strip():
        st.error("URLを入れてください")
        st.stop()
    outdir = tempfile.mkdtemp(prefix="dl-")
    opts = {
        "outtmpl": os.path.join(outdir, "%(title).80s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    if fmt == "mp3":
        opts.update(
            format="bestaudio/best",
            postprocessors=[
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ],
        )
    else:
        opts.update(
            format="bv*[height<=1080]+ba/b[height<=1080]/b",
            merge_output_format="mp4",
        )
    try:
        with st.spinner("ダウンロード中…"):
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url.strip(), download=True)
                path = ydl.prepare_filename(info)
    except Exception as e:
        st.error(f"ダウンロード失敗: {e}")
        st.stop()
    if fmt == "mp3":
        path = os.path.splitext(path)[0] + ".mp3"
    if not os.path.exists(path):
        files = [os.path.join(outdir, f) for f in os.listdir(outdir)]
        if not files:
            st.error("ファイルが作られませんでした")
            st.stop()
        path = max(files, key=os.path.getsize)
    with open(path, "rb") as f:
        data = f.read()
    st.success("できた")
    st.download_button(
        "ファイルを保存",
        data=data,
        file_name=os.path.basename(path),
        mime="audio/mpeg" if fmt == "mp3" else "video/mp4",
    )
