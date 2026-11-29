#!/usr/bin/env python3
"""
Universal Downloader - ضع الرابط وسيحمّل
يدعم: فيديوهات (yt-dlp) | ملفات مباشرة (zip, exe, ...) | تورنت و magnet (aria2c)

تشغيل بواجهة:   python downloader.py
تشغيل بالأوامر: python downloader.py <link1> <link2> ...
"""
import os
import re
import sys
import shutil
import queue
import threading
import subprocess
from pathlib import Path
from urllib.parse import urlparse, unquote

if getattr(sys, "frozen", False):  # running as the built .exe
    SCRIPT_DIR = Path(sys.executable).resolve().parent
else:
    SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_DIR = Path.home() / "Downloads"

DIRECT_EXT = {
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".exe", ".msi", ".iso",
    ".dmg", ".pkg", ".deb", ".rpm", ".apk", ".pdf", ".doc", ".docx", ".xls",
    ".xlsx", ".ppt", ".pptx", ".mp4", ".mkv", ".avi", ".mov", ".webm", ".mp3",
    ".flac", ".wav", ".jpg", ".jpeg", ".png", ".gif", ".bin", ".img", ".jar",
}


# ---------------------------------------------------------------- helpers
def ensure(pkg, module=None):
    """Install a pip package automatically if it's missing."""
    try:
        __import__(module or pkg)
    except ImportError:
        print(f"Installing {pkg} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-U", pkg])


def fmt_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def classify(url):
    u = url.strip()
    if u.lower().startswith("magnet:"):
        return "torrent"
    path = urlparse(u).path.lower()
    if path.endswith(".torrent"):
        return "torrent"
    if os.path.splitext(path)[1] in DIRECT_EXT:
        return "direct"
    return "video"


def find_tool(name):
    found = shutil.which(name)
    if found:
        return found
    for cand in (SCRIPT_DIR / name, SCRIPT_DIR / f"{name}.exe",
                 SCRIPT_DIR / "bin" / name, SCRIPT_DIR / "bin" / f"{name}.exe"):
        if cand.exists():
            return str(cand)
    return None


def safe_name(name):
    name = re.sub(r'[\\/:*?"<>|]+', "_", name).strip()
    return name or "download.bin"


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------- direct files
def download_direct(url, outdir, cb, cancel):
    import requests
    import time

    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0"
    r = s.get(url, stream=True, timeout=30, allow_redirects=True)
    r.raise_for_status()

    name = None
    cd = r.headers.get("content-disposition", "")
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd, re.I)
    if m:
        name = unquote(m.group(1))
    if not name:
        name = unquote(os.path.basename(urlparse(r.url).path)) or "download.bin"
    name = safe_name(name)

    dest = Path(outdir) / name
    part = Path(str(dest) + ".part")
    total = int(r.headers.get("content-length") or 0)
    can_resume = r.headers.get("accept-ranges", "").lower() == "bytes"

    start = part.stat().st_size if part.exists() else 0
    mode = "wb"
    if start and can_resume and start < total:
        r.close()
        r = s.get(url, stream=True, timeout=30, headers={"Range": f"bytes={start}-"})
        if r.status_code == 206:
            mode = "ab"
        else:
            start = 0
    else:
        start = 0

    done = start
    t0, last, last_done = time.time(), time.time(), done
    with open(part, mode) as f:
        for chunk in r.iter_content(256 * 1024):
            if cancel.is_set():
                raise Cancelled()
            if not chunk:
                continue
            f.write(chunk)
            done += len(chunk)
            now = time.time()
            if now - last >= 0.5:
                speed = (done - last_done) / (now - last)
                pct = done / total * 100 if total else None
                cb(pct, f"{fmt_size(done)} / {fmt_size(total) if total else '?'}  -  {fmt_size(speed)}/s")
                last, last_done = now, done
    os.replace(part, dest)
    cb(100, f"Done: {dest.name}")


# ---------------------------------------------------------------- videos
def download_video(url, outdir, cb, cancel, audio_only=False):
    ensure("yt-dlp", "yt_dlp")
    import yt_dlp

    has_ffmpeg = bool(find_tool("ffmpeg"))

    def hook(d):
        if cancel.is_set():
            raise yt_dlp.utils.DownloadCancelled()
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            got = d.get("downloaded_bytes") or 0
            pct = got / total * 100 if total else None
            cb(pct, f"{fmt_size(got)} / {fmt_size(total) if total else '?'}  -  {fmt_size(d.get('speed') or 0)}/s")
        elif d["status"] == "finished":
            cb(100, "Processing...")

    opts = {
        "outtmpl": str(Path(outdir) / "%(title).150B [%(id)s].%(ext)s"),
        "progress_hooks": [hook],
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "continuedl": True,
        "retries": 10,
    }
    if audio_only:
        opts["format"] = "bestaudio/best"
        if has_ffmpeg:
            opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    else:
        opts["format"] = "bestvideo*+bestaudio/best" if has_ffmpeg else "best"
        if has_ffmpeg:
            opts["merge_output_format"] = "mp4"

    with yt_dlp.YoutubeDL(opts) as ydl:
        try:
            ydl.download([url])
        except yt_dlp.utils.DownloadCancelled:
            raise Cancelled()
    cb(100, "Done")


# ---------------------------------------------------------------- torrents
def download_torrent(url, outdir, cb, cancel):
    aria = find_tool("aria2c")
    if not aria:
        raise RuntimeError(
            "aria2c not found. Install it: Windows -> https://github.com/aria2/aria2/releases "
            "(put aria2c.exe next to this script) | Linux: sudo apt install aria2 | Mac: brew install aria2"
        )
    cmd = [aria, "--seed-time=0", "--summary-interval=1", "--console-log-level=warn",
           "--file-allocation=none", "--bt-stop-timeout=0", "-d", str(outdir), url]
    flags = 0x08000000 if sys.platform.startswith("win") else 0  # CREATE_NO_WINDOW
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, bufsize=1, creationflags=flags)
    try:
        for line in p.stdout:
            if cancel.is_set():
                p.terminate()
                raise Cancelled()
            m = re.search(r"\((\d+)%\)", line)
            if m:
                dl = re.search(r"DL:(\S+?)[\s\]]", line)
                cb(int(m.group(1)), f"{m.group(1)}%  -  {dl.group(1) + '/s' if dl else ''}")
        p.wait()
    finally:
        if p.poll() is None:
            p.terminate()
    if p.returncode not in (0, None) and not cancel.is_set():
        raise RuntimeError(f"aria2c exited with code {p.returncode}")
    cb(100, "Done")


# ---------------------------------------------------------------- dispatcher
def run_job(url, outdir, cb, cancel, audio_only=False):
    kind = classify(url)
    Path(outdir).mkdir(parents=True, exist_ok=True)
    if kind == "torrent":
        download_torrent(url, outdir, cb, cancel)
    elif kind == "direct":
        download_direct(url, outdir, cb, cancel)
    else:
        try:
            download_video(url, outdir, cb, cancel, audio_only)
        except Cancelled:
            raise
        except Exception as e:  # not a supported video page -> try as a plain file
            cb(None, "Trying direct download...")
            try:
                download_direct(url, outdir, cb, cancel)
            except Cancelled:
                raise
            except Exception:
                raise e


# ---------------------------------------------------------------- CLI
def cli(urls):
    ensure("requests")
    cancel = threading.Event()
    for u in urls:
        print(f"\n>>> {u}  [{classify(u)}]")
        try:
            run_job(u, DEFAULT_DIR,
                    lambda pct, txt: print(f"\r{'' if pct is None else f'{pct:5.1f}% '}{txt}      ", end=""),
                    cancel)
            print("\nOK")
        except Exception as e:
            print(f"\nFAILED: {e}")


# ---------------------------------------------------------------- GUI
def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog

    ensure("requests")

    root = tk.Tk()
    root.title("Universal Downloader")
    root.geometry("900x560")

    outdir = tk.StringVar(value=str(DEFAULT_DIR))
    audio = tk.BooleanVar(value=False)
    limiter = threading.Semaphore(3)  # max 3 parallel downloads
    ui_q = queue.Queue()
    cancels = {}

    top = ttk.Frame(root, padding=10)
    top.pack(fill="x")
    ttk.Label(top, text="Paste links (one per line):").pack(anchor="w")
    box = tk.Text(top, height=6)
    box.pack(fill="x", pady=4)

    row = ttk.Frame(top)
    row.pack(fill="x", pady=4)
    ttk.Label(row, text="Save to:").pack(side="left")
    ttk.Entry(row, textvariable=outdir, width=50).pack(side="left", padx=6)
    ttk.Button(row, text="Browse", command=lambda: outdir.set(filedialog.askdirectory() or outdir.get())).pack(side="left")
    ttk.Checkbutton(row, text="Audio only (MP3)", variable=audio).pack(side="left", padx=14)

    cols = ("url", "type", "progress", "status")
    tree = ttk.Treeview(root, columns=cols, show="headings")
    for c, w in zip(cols, (360, 70, 80, 340)):
        tree.heading(c, text=c.capitalize())
        tree.column(c, width=w, anchor="w")
    tree.pack(fill="both", expand=True, padx=10, pady=6)

    def worker(iid, url):
        cancel = cancels[iid]
        with limiter:
            if cancel.is_set():
                ui_q.put((iid, None, "Cancelled"))
                return
            ui_q.put((iid, 0, "Starting..."))
            try:
                run_job(url, outdir.get(),
                        lambda pct, txt: ui_q.put((iid, pct, txt)),
                        cancel, audio.get())
            except Cancelled:
                ui_q.put((iid, None, "Cancelled"))
            except Exception as e:
                ui_q.put((iid, None, f"Error: {str(e)[:150]}"))

    def start():
        for line in box.get("1.0", "end").splitlines():
            url = line.strip()
            if not url:
                continue
            iid = tree.insert("", "end", values=(url, classify(url), "0%", "Queued"))
            cancels[iid] = threading.Event()
            threading.Thread(target=worker, args=(iid, url), daemon=True).start()
        box.delete("1.0", "end")

    def cancel_selected():
        for iid in tree.selection():
            if iid in cancels:
                cancels[iid].set()

    btns = ttk.Frame(root, padding=(10, 0, 10, 10))
    btns.pack(fill="x")
    ttk.Button(btns, text="Download", command=start).pack(side="left")
    ttk.Button(btns, text="Cancel selected", command=cancel_selected).pack(side="left", padx=8)
    ttk.Button(btns, text="Open folder", command=lambda: open_folder(outdir.get())).pack(side="left")

    def open_folder(path):
        if sys.platform.startswith("win"):
            os.startfile(path)  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])

    def poll():
        try:
            while True:
                iid, pct, txt = ui_q.get_nowait()
                if not tree.exists(iid):
                    continue
                if pct is not None:
                    tree.set(iid, "progress", f"{pct:.0f}%")
                tree.set(iid, "status", txt)
        except queue.Empty:
            pass
        root.after(200, poll)

    poll()
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        cli(sys.argv[1:])
    else:
        gui()
