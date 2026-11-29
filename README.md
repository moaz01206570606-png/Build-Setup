# Universal Downloader

برنامج تحميل بواجهة رسومية: ضع الرابط وسيحمّل.
Paste a link and it downloads.

- 🎬 Videos (YouTube, Facebook, TikTok and 1000+ sites) via yt-dlp, with MP3 option
- 📦 Direct files (zip, exe, rar, iso, pdf ...) with resume support
- 🧲 Torrents and magnet links via aria2

## Install (Windows)

**Easiest:** go to the [Releases](../../releases) page, download `UniversalDownloader_Setup.exe` and run it.
(Windows SmartScreen may warn because the app is not code-signed: click *More info → Run anyway*.)

**From source:**
```
git clone https://github.com/USERNAME/UniversalDownloader.git
cd UniversalDownloader
install.bat
```
or run directly:
```
pip install -r requirements.txt
python downloader.py
```

CLI: `python downloader.py "link1" "link2"`

## Build the Setup yourself
Push a tag and GitHub Actions builds and publishes the Setup:
```
git tag v1.0
git push origin v1.0
```

Only download content you have the right to download.
