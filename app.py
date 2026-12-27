import os
import socket
import subprocess
import tempfile
import time

import streamlit as st
import yt_dlp

st.set_page_config(page_title="ダウンローダー", page_icon="⬇️")

# bgutil PO Token providerを同居起動（失敗しても通常試行へフォールバック）
@st.cache_resource
def start_pot_provider():
    home = os.path.expanduser("~/bgutil-ytdlp-pot-provider")
    server = os.path.join(home, "server")
    try:
        if not os.path.exists(os.path.join(server, "build", "main.js")):
            if not os.path.exists(home):
                subprocess.run(["git", "clone", "--single-branch", "--branch", "1.2.2",
                                "https://github.com/Brainicism/bgutil-ytdlp-pot-provider.git", home],
                               check=True, timeout=300, capture_output=True)
            subprocess.run(["npm", "install"], cwd=server, check=True, timeout=600, capture_output=True)
            subprocess.run(["npx", "tsc"], cwd=server, check=True, timeout=300, capture_output=True)
        proc = subprocess.Popen(["node", "build/main.js", "--port", "4416"], cwd=server,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                with socket.create_connection(("127.0.0.1", 4416), timeout=1):
                    return True
            except OSError:
                if proc.poll() is not None:
                    return False
                time.sleep(1)
    except Exception:
        return False
    return False

POT_READY = start_pot_provider()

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
    # クッキー（secretsのYT_COOKIES、Netscape形式）。同時実行の競合を避け実行ごとにコピー
    cookies_text = st.secrets.get("YT_COOKIES", "")
    # 403/DRM/No video formats対策: クライアントを変えて順に試す
    # クッキー有りは既定/web優先（mweb単独だと形式が返らないことがある）。
    # PO Token providerはweb/mweb系で効くのでその組み合わせを前に置く。
    # tvはDRM判定になりやすいので最後
    if cookies_text:
        clients = [None, ["web"], ["web_safari"], ["mweb"], ["android_vr"], ["visionos"], ["tv"]]
    else:
        clients = [["mweb"], ["web_safari"], ["android_vr"], ["visionos"], None, ["tv"]]
    retry_keys = (
        "403", "429", "bot", "Sign in", "DRM", "protected",
        "format is not available", "Requested format", "not available",
        "No video formats", "no video formats",
        "HTTP Error", "Unable to download", "unable to download",
    )
    info = path = None
    last_err = None
    with st.spinner("ダウンロード中…"):
        for client in clients:
            trial = dict(opts)
            if cookies_text:
                fd, cookie_path = tempfile.mkstemp(prefix="cookies-", suffix=".txt")
                with os.fdopen(fd, "w") as f:
                    f.write(cookies_text)
                trial["cookiefile"] = cookie_path
            if client:
                trial["extractor_args"] = {"youtube": {"player_client": client}}
            try:
                with yt_dlp.YoutubeDL(trial) as ydl:
                    info = ydl.extract_info(url.strip(), download=True)
                    path = ydl.prepare_filename(info)
                break
            except Exception as e:
                last_err = e
                msg = str(e)
                if not any(k in msg for k in retry_keys):
                    break
    if info is None:
        st.error(f"ダウンロード失敗: {last_err}")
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
