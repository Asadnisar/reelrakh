import os, tempfile, shutil
from urllib.parse import urlparse
from flask import Flask, request, jsonify, send_file, after_this_request
import yt_dlp

app = Flask(__name__, static_folder="static", static_url_path="")
ALLOWED = ("facebook.com", "fb.watch", "instagram.com", "tiktok.com")
IMAGES = (".jpg", ".jpeg", ".png", ".webp")

def allowed(url):
    p = urlparse(url)
    h = p.hostname or ""
    return p.scheme == "https" and any(h == d or h.endswith("." + d) for d in ALLOWED)

@app.get("/")
def home():
    return app.send_static_file("index.html")

def fetch_video(url, folder):
    opts = {
        "outtmpl": os.path.join(folder, "%(id)s.%(ext)s"),
        # TikTok ka "download" format watermark wala hota hai, usay chhor dete hain
        "format": "b[format_id!=download][ext=mp4]/b[format_id!=download]",
        "noplaylist": True,
        "quiet": True,
    }
    with yt_dlp.YoutubeDL(opts) as y:
        y.download([url])

def fetch_image(url, folder):
    import subprocess, sys
    subprocess.run([sys.executable, "-m", "gallery_dl", "--range", "1", "-D", folder, url],
                   timeout=90, check=True)

@app.post("/download")
def download():
    url = (request.get_json(silent=True) or {}).get("url", "").strip()
    if not allowed(url):
        return jsonify(error="Sirf Facebook, Instagram ya TikTok ka https link paste karein."), 400
    folder = tempfile.mkdtemp()
    for method in (fetch_video, fetch_image):
        try:
            method(url, folder)
        except Exception as e:
            app.logger.warning("%s failed: %s", method.__name__, e)
        files = [f for f in os.listdir(folder) if f.lower().endswith(IMAGES + (".mp4", ".webm"))]
        if files:
            break
    else:
        shutil.rmtree(folder, ignore_errors=True)
        return jsonify(error="File nahi mili. Post public honi chahiye. Kuch Instagram/Facebook posts login maangti hain."), 422

    @after_this_request
    def cleanup(resp):
        resp.call_on_close(lambda: shutil.rmtree(folder, ignore_errors=True))
        return resp

    return send_file(os.path.join(folder, files[0]), as_attachment=True, download_name=files[0])

if __name__ == "__main__":
    app.run(port=5000)
