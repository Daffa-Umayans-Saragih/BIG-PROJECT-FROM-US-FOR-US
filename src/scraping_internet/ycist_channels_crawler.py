"""Stage 2/3 Supplement: Crawl Official YPSIM Website (ypsim.com) and Full YCIST/YPSIM YouTube Channels."""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set
from urllib.parse import urljoin, urlparse

import certifi
import httpx
import trafilatura
import yt_dlp
from bs4 import BeautifulSoup

os.environ.setdefault("SSL_CERT_FILE", certifi.where())

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

WEB_SCRAPE_DIR = ROOT / "Informasi" / "antigravity" / "web_scrape"

YPSIM_SEED_URLS = [
    "https://www.ypsim.com/",
    "https://www.ypsim.com/tentang",
    "https://www.ypsim.com/tentang-kami",
    "https://www.ypsim.com/profil",
    "https://www.ypsim.com/visi-misi",
    "https://www.ypsim.com/berita",
    "https://www.ypsim.com/beasiswa",
    "https://www.ypsim.com/?s=Cahaya+Inspirasi",
    "https://www.ypsim.com/?s=YCIST",
    "https://www.ypsim.com/?s=Sofyan+Tan+Scholarship",
]

YOUTUBE_CHANNEL_PLAYLISTS = [
    ("https://www.youtube.com/channel/UCzu-HsfObwIsmgd8wgZfGUw/videos", "ycist_channel_1", True),
    ("https://www.youtube.com/channel/UCB0ZdUFDTiClszGrquaTWwQ/videos", "ycist_channel_2", True),
    ("https://www.youtube.com/channel/UCWg9rrNtejv3SGOxe0azZ1g/videos", "ypsim_channel", False),
]


def crawl_ypsim_site() -> Dict[str, Any]:
    visited: Set[str] = set()
    queue: List[str] = list(YPSIM_SEED_URLS)
    pages: List[Dict[str, Any]] = []
    ycist_mentions: List[Dict[str, Any]] = []
    social_links: Set[str] = set()
    pdf_links: Set[str] = set()

    with httpx.Client(follow_redirects=True, timeout=20.0, headers={"User-Agent": "Mozilla/5.0"}) as client:
        while queue and len(visited) < 40:
            url = queue.pop(0)
            norm = url.split("#")[0].rstrip("/")
            if norm in visited:
                continue
            visited.add(norm)
            try:
                r = client.get(url)
                if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
                    continue
                soup = BeautifulSoup(r.text, "lxml")
                ext = trafilatura.bare_extraction(r.text, url=str(r.url))
                title = (ext.title if ext else "") or (soup.title.get_text(" ", strip=True) if soup.title else "")
                text = (ext.text if ext else "") or ""
                if len(text) < 150:
                    text = "\n".join(p.get_text(" ", strip=True) for p in soup.find_all(["p", "h1", "h2", "h3", "li"]) if len(p.get_text(strip=True)) > 15)

                for a in soup.find_all("a", href=True):
                    absu = urljoin(str(r.url), a["href"].strip())
                    low = absu.lower()
                    if any(s in low for s in ("instagram.com/", "facebook.com/", "youtube.com/", "linkedin.com/", "tiktok.com/")):
                        social_links.add(absu)
                    elif low.endswith(".pdf"):
                        pdf_links.add(absu)
                    elif "ypsim.com" in urlparse(absu).netloc.lower() and not any(skip in low for skip in (".jpg", ".png", ".jpeg", "/wp-content/")):
                        txt = a.get_text(" ", strip=True).lower()
                        if any(k in low or k in txt for k in ("tentang", "profil", "visi", "misi", "beasiswa", "cahaya", "ycist", "mitra", "kerja", "berita", "sejarah", "paabs")):
                            if absu.split("#")[0].rstrip("/") not in visited:
                                queue.append(absu)

                rec = {"url": str(r.url), "title": title, "text": text[:10000]}
                pages.append(rec)
                if any(k in text.lower() or k in title.lower() for k in ("cahaya inspirasi", "ycist", "sofyan tan scholarship", "harmony", "gerak dampak", "inspiraction")):
                    ycist_mentions.append(rec)
            except Exception as exc:
                print(f"  [ypsim warn] {url}: {exc}", flush=True)

    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "pages_crawled": len(pages),
        "ycist_relevant_pages": len(ycist_mentions),
        "social_links": sorted(social_links),
        "pdf_links": sorted(pdf_links),
        "pages": pages,
    }


def crawl_youtube_channels() -> List[Dict[str, Any]]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "skip_download": True,
        "extract_flat": False,
        "nocheckcertificate": True,
        "playlistend": 100,
    }
    videos_by_id: Dict[str, Dict[str, Any]] = {}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for ch_url, tag, keep_all in YOUTUBE_CHANNEL_PLAYLISTS:
            print(f"  [YouTube channel] {tag} -> {ch_url}", flush=True)
            try:
                info = ydl.extract_info(ch_url, download=False)
                for e in (info or {}).get("entries") or []:
                    if not e:
                        continue
                    vid = e.get("id")
                    title = e.get("title") or ""
                    desc = e.get("description") or ""
                    combined = f"{title}\n{desc}".lower()
                    if not keep_all and not any(k in combined for k in ("cahaya inspirasi", "ycist", "sofyan tan scholarship", "harmony", "gerak dampak", "inspiraction")):
                        continue
                    raw_date = e.get("upload_date") or ""
                    iso_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}" if len(raw_date) == 8 else None
                    videos_by_id[vid] = {
                        "video_id": vid,
                        "url": e.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}",
                        "title": title,
                        "upload_date": iso_date,
                        "channel": e.get("channel") or e.get("uploader") or "",
                        "channel_url": e.get("channel_url") or e.get("uploader_url"),
                        "duration_seconds": e.get("duration"),
                        "view_count": e.get("view_count"),
                        "description": desc,
                        "tags": e.get("tags") or [],
                        "source_query": tag,
                    }
            except Exception as exc:
                print(f"  [YouTube channel warn] {ch_url}: {exc}", flush=True)
    return list(videos_by_id.values())


def main() -> None:
    WEB_SCRAPE_DIR.mkdir(parents=True, exist_ok=True)
    print("Crawling https://www.ypsim.com/ ...", flush=True)
    ypsim_data = crawl_ypsim_site()
    ypsim_out = WEB_SCRAPE_DIR / "ypsim_official_crawl.json"
    ypsim_out.write_text(json.dumps(ypsim_data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"YPSIM crawl done: {ypsim_data['pages_crawled']} pages, {ypsim_data['ycist_relevant_pages']} YCIST mentions.", flush=True)

    print("Crawling official YCIST & YPSIM YouTube channels...", flush=True)
    yt_videos = crawl_youtube_channels()
    ytli_files = sorted(WEB_SCRAPE_DIR.glob("*youtube_linkedin.json"))
    if ytli_files:
        ytli_path = ytli_files[-1]
        ytli_data = json.loads(ytli_path.read_text(encoding="utf-8"))
        by_id = {v["video_id"]: v for v in ytli_data.get("youtube_videos", []) if v.get("video_id")}
        for v in yt_videos:
            by_id[v["video_id"]] = v
        ytli_data["youtube_videos"] = list(by_id.values())
        ytli_data["summary"]["youtube_videos_count"] = len(ytli_data["youtube_videos"])
        ytli_path.write_text(json.dumps(ytli_data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Merged YouTube channels into {ytli_path.name}: total {len(ytli_data['youtube_videos'])} videos.", flush=True)


if __name__ == "__main__":
    main()
