"""Stage 2C: External Channels Extractor (YouTube via yt-dlp & Public LinkedIn via Playwright)."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set

import certifi
import yt_dlp
from playwright.sync_api import sync_playwright

os.environ.setdefault("SSL_CERT_FILE", certifi.where())

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.processing.state_manager import update_stage

WEB_SCRAPE_DIR = ROOT / "Informasi" / "antigravity" / "web_scrape"
PROFILE_DIR = ROOT / ".browser_profile"

YT_QUERIES = [
    "Yayasan Cahaya Inspirasi Sofyan Tan",
    "YCIST Medan",
    "Harmony Cards YCIST",
    "Harmony Cards Sofyan Tan",
    "Gerak Dampak Academy YCIST",
    "InspirAction Satya Terra Bhinneka",
    "Sofyan Tan Scholarship",
    "Beasiswa Sofyan Tan",
]

LINKEDIN_QUERIES = [
    "Yayasan Cahaya Inspirasi Sofyan Tan",
    "YCIST",
    "Harmony Cards Sofyan Tan",
    "Gerak Dampak Academy Medan",
    "InspirAction Satya Terra Bhinneka",
]


def human_delay(low: float = 3.5, high: float = 7.5) -> None:
    time.sleep(random.uniform(low, high))


def is_ycist_text_relevant(text: str) -> bool:
    low = text.lower()
    if "yayasan cahaya inspirasi sofyan tan" in low or "cahaya inspirasi sofyan tan" in low:
        return True
    if "sofyan tan scholarship" in low or "beasiswa sofyan tan" in low:
        return True
    if re.search(r"\bycist\b", low) and any(
        k in low for k in ("medan", "sofyan tan", "sumatera utara", "harmony", "gerak dampak", "inspiraction", "indika")
    ):
        return True
    if "harmony cards" in low and ("sofyan tan" in low or "indika" in low or "medan" in low):
        return True
    if "inspiraction" in low and ("satya terra bhinneka" in low or "sofyan tan" in low):
        return True
    return False


def collect_youtube_videos(extra_video_urls: List[str]) -> List[Dict[str, Any]]:
    videos_by_id: Dict[str, Dict[str, Any]] = {}
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "skip_download": True,
        "extract_flat": False,
        "nocheckcertificate": True,
        "playlistend": 30,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for q in YT_QUERIES:
            print(f"  [YouTube search] {q}")
            try:
                info = ydl.extract_info(f"ytsearch20:{q}", download=False)
                entries = (info or {}).get("entries") or []
                for e in entries:
                    if not e:
                        continue
                    vid = e.get("id")
                    title = e.get("title") or ""
                    desc = e.get("description") or ""
                    channel = e.get("channel") or e.get("uploader") or ""
                    combined = f"{title}\n{desc}\n{channel}"
                    if not is_ycist_text_relevant(combined):
                        continue
                    raw_date = e.get("upload_date") or ""
                    iso_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}" if len(raw_date) == 8 else None
                    videos_by_id[vid] = {
                        "video_id": vid,
                        "url": e.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}",
                        "title": title,
                        "upload_date": iso_date,
                        "channel": channel,
                        "channel_url": e.get("channel_url") or e.get("uploader_url"),
                        "duration_seconds": e.get("duration"),
                        "view_count": e.get("view_count"),
                        "description": desc,
                        "tags": e.get("tags") or [],
                        "source_query": q,
                    }
            except Exception as exc:
                print(f"  [YouTube warn] {q}: {exc}")
            time.sleep(1.0)

        for vurl in extra_video_urls:
            # Skip generic root URLs or media channel homepages unrelated to YCIST
            if vurl.rstrip("/") in ("https://youtube.com", "https://www.youtube.com"):
                continue
            if not any(tok in vurl.lower() for tok in ("watch?v=", "youtu.be/", "/shorts/", "ypsim")):
                continue
            try:
                e = ydl.extract_info(vurl, download=False)
                if not e:
                    continue
                entries = e.get("entries") if "entries" in e else [e]
                for item in (entries or []):
                    if not item:
                        continue
                    vid = item.get("id")
                    if not vid or vid in videos_by_id:
                        continue
                    title = item.get("title") or ""
                    desc = item.get("description") or ""
                    channel = item.get("channel") or item.get("uploader") or ""
                    if not is_ycist_text_relevant(f"{title}\n{desc}\n{channel}"):
                        continue
                    raw_date = item.get("upload_date") or ""
                    iso_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}" if len(raw_date) == 8 else None
                    videos_by_id[vid] = {
                        "video_id": vid,
                        "url": item.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}",
                        "title": title,
                        "upload_date": iso_date,
                        "channel": channel,
                        "channel_url": item.get("channel_url") or item.get("uploader_url"),
                        "duration_seconds": item.get("duration"),
                        "view_count": item.get("view_count"),
                        "description": desc,
                        "tags": item.get("tags") or [],
                        "source_query": "web_discovery_link",
                    }
            except Exception as exc:
                print(f"  [YouTube extra url warn] {vurl}: {exc}")

    return list(videos_by_id.values())


def collect_linkedin(extra_linkedin_urls: List[str], targeted_only: bool = False) -> Dict[str, Any]:
    results: Dict[str, Any] = {
        "login_status": "UNKNOWN",
        "companies": [],
        "profiles": [],
        "posts": [],
        "errors": [],
    }
    seen_company_urls: Set[str] = set()
    seen_post_keys: Set[str] = set()
    target_in_profiles = [
        "https://www.linkedin.com/in/yayasan-cahaya-inspirasi-sofyan-tan-b22533292/",
    ]
    for u in extra_linkedin_urls:
        if "/in/" in u and u not in target_in_profiles:
            target_in_profiles.append(u)

    with sync_playwright() as p:
        launch_args = ["--disable-blink-features=AutomationControlled", "--start-maximized"]
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR.resolve()),
            channel="chrome",
            headless=False,
            args=launch_args,
            no_viewport=True,
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=35000)
            human_delay(3.5, 5.5)

            curr = page.url.lower()
            body_text = page.inner_text("body")[:2500].lower()
            if "login" in curr or "authwall" in curr or "checkpoint" in curr or "sign in" in body_text[:400]:
                results["login_status"] = "WAITING_FOR_LOGIN"
                return results
            results["login_status"] = "LOGGED_IN"

            # Visit official YCIST /in/ profile + its recent activity
            for prof_url in target_in_profiles:
                try:
                    page.goto(prof_url, wait_until="domcontentloaded", timeout=35000)
                    human_delay(3.5, 6.0)
                    main_txt = page.inner_text("main") if page.locator("main").count() > 0 else page.inner_text("body")
                    name = page.locator("h1").first.inner_text().strip() if page.locator("h1").count() > 0 else prof_url
                    ext_links = page.eval_on_selector_all("main a[href^='http']", "els => els.map(e => e.href)")
                    results["profiles"].append({
                        "url": prof_url,
                        "name": name,
                        "profile_text": main_txt[:8000],
                        "external_links": sorted(set(ext_links))[:20],
                    })

                    act_url = prof_url.rstrip("/") + "/recent-activity/all/"
                    page.goto(act_url, wait_until="domcontentloaded", timeout=35000)
                    human_delay(4.0, 6.0)
                    for _ in range(4):
                        page.mouse.wheel(0, 1500)
                        human_delay(3.5, 5.0)
                    act_posts = page.evaluate(
                        """() => {
                            const out = [];
                            document.querySelectorAll('div.feed-shared-update-v2, div[data-urn*="activity"], li.profile-creator-shared-feed-update__container').forEach(c => {
                                const txt = (c.innerText || '').trim();
                                const urn = c.getAttribute('data-urn') || '';
                                const links = Array.from(c.querySelectorAll('a[href]')).map(a => a.href);
                                if (txt.length > 20) out.push({urn, text: txt.slice(0, 3500), links: links.slice(0, 15)});
                            });
                            return out;
                        }"""
                    )
                    for ap in act_posts:
                        key = ap.get("urn") or ap["text"][:120]
                        if key not in seen_post_keys:
                            seen_post_keys.add(key)
                            results["posts"].append({
                                "query": f"profile_activity:{prof_url}",
                                "urn": ap.get("urn"),
                                "url": next((l for l in ap.get("links", []) if "linkedin.com/posts/" in l or "feed/update" in l), act_url),
                                "text": ap["text"],
                                "links": ap.get("links", []),
                            })
                except Exception as exc:
                    results["errors"].append(f"LinkedIn profile {prof_url}: {exc}")

            if not targeted_only:
                # Search Companies
                for q in LINKEDIN_QUERIES[:3]:
                    search_url = f"https://www.linkedin.com/search/results/companies/?keywords={q.replace(' ', '%20')}"
                    page.goto(search_url, wait_until="domcontentloaded", timeout=35000)
                    human_delay(3.5, 6.0)
                    links = page.eval_on_selector_all(
                        "a[href*='/company/'], a[href*='/school/']",
                        "els => els.map(e => ({href: e.href.split('?')[0], text: (e.innerText||'').trim()}))",
                    )
                    for item in links:
                        href = item.get("href", "")
                        if href and href not in seen_company_urls:
                            seen_company_urls.add(href)

            # Visit discovered + extra company URLs
            for u in extra_linkedin_urls + ["https://www.linkedin.com/company/yayasan-perguruan-sultan-iskandar-muda"]:
                if "/company/" in u or "/school/" in u:
                    seen_company_urls.add(u.split("?")[0].rstrip("/"))

            for c_url in sorted(seen_company_urls):
                try:
                    about_url = c_url.rstrip("/") + "/about/"
                    page.goto(about_url, wait_until="domcontentloaded", timeout=30000)
                    human_delay(3.5, 6.0)
                    text = page.inner_text("main") if page.locator("main").count() > 0 else page.inner_text("body")
                    name = page.locator("h1").first.inner_text().strip() if page.locator("h1").count() > 0 else c_url
                    ext_links = page.eval_on_selector_all(
                        "main a[href^='http']",
                        "els => els.map(e => e.href)",
                    )
                    results["companies"].append(
                        {
                            "url": c_url,
                            "name": name,
                            "about_text": text[:5000],
                            "external_links": sorted(set(ext_links))[:15],
                        }
                    )
                except Exception as exc:
                    results["errors"].append(f"LinkedIn company {c_url}: {exc}")

            if not targeted_only:
                # Search Content / Posts
                for q in LINKEDIN_QUERIES:
                    search_url = f"https://www.linkedin.com/search/results/content/?keywords={q.replace(' ', '%20')}"
                    page.goto(search_url, wait_until="domcontentloaded", timeout=35000)
                    human_delay(4.0, 6.5)
                    for _ in range(3):
                        page.mouse.wheel(0, 1400)
                        human_delay(3.5, 5.5)

                    posts = page.evaluate(
                        """() => {
                            const cards = document.querySelectorAll('div.feed-shared-update-v2, div[data-urn*="activity"]');
                            const out = [];
                            cards.forEach(c => {
                                const txt = (c.innerText || '').trim();
                                const urn = c.getAttribute('data-urn') || '';
                                const links = Array.from(c.querySelectorAll('a[href]')).map(a => a.href);
                                if (txt.length > 30) {
                                    out.push({urn, text: txt.slice(0, 3500), links: links.slice(0, 15)});
                                }
                            });
                            return out;
                        }"""
                    )
                    for p_item in posts:
                        txt = p_item.get("text", "")
                        if not is_ycist_text_relevant(txt):
                            continue
                        key = p_item.get("urn") or txt[:120]
                        if key in seen_post_keys:
                            continue
                        seen_post_keys.add(key)
                        post_url = next(
                            (l for l in p_item.get("links", []) if "linkedin.com/posts/" in l or "linkedin.com/feed/update/" in l),
                            search_url,
                        )
                        results["posts"].append(
                            {
                                "query": q,
                                "urn": p_item.get("urn"),
                                "url": post_url,
                                "text": txt,
                                "links": p_item.get("links", []),
                            }
                        )
        finally:
            context.close()

    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--youtube-only", action="store_true", help="Re-run YouTube only and preserve LinkedIn data")
    parser.add_argument("--ycist-linkedin", action="store_true", help="Visit official YCIST LinkedIn /in/ profile & preserve YouTube")
    args = parser.parse_args()

    WEB_SCRAPE_DIR.mkdir(parents=True, exist_ok=True)
    extra_yt: List[str] = []
    extra_li: List[str] = []
    for wf in sorted(WEB_SCRAPE_DIR.glob("*web_discovery.json")):
        with wf.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            continue
        for s in data.get("discovered_social_links", []):
            low = s.lower()
            if "youtube.com" in low or "youtu.be" in low:
                extra_yt.append(s)
            elif "linkedin.com" in low:
                extra_li.append(s)
        for rec in data.get("records", []):
            if rec.get("is_ycist_relevant"):
                u = rec.get("canonical_url") or ""
                if "youtube.com" in u.lower() or "youtu.be" in u.lower():
                    extra_yt.append(u)

    date_prefix = datetime.now().strftime("%Y-%m-%d")
    out_file = WEB_SCRAPE_DIR / f"{date_prefix}_youtube_linkedin.json"

    if args.ycist_linkedin and out_file.exists():
        existing = json.loads(out_file.read_text(encoding="utf-8"))
        yt_videos = existing.get("youtube_videos", [])
        print("Collecting targeted official YCIST LinkedIn profile via persistent Chrome profile...")
        li_data = collect_linkedin(sorted(set(extra_li)), targeted_only=True)
    else:
        print("Collecting YouTube videos...")
        yt_videos = collect_youtube_videos(sorted(set(extra_yt)))
        print(f"Found {len(yt_videos)} YCIST-relevant YouTube videos.")
        if args.youtube_only and out_file.exists():
            existing = json.loads(out_file.read_text(encoding="utf-8"))
            li_data = existing.get("linkedin", {"login_status": "SKIPPED", "companies": [], "profiles": [], "posts": [], "errors": []})
        else:
            print("Collecting LinkedIn via persistent Chrome profile...")
            li_data = collect_linkedin(sorted(set(extra_li)))
    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "summary": {
            "youtube_videos_count": len(yt_videos),
            "linkedin_login_status": li_data["login_status"],
            "linkedin_companies_count": len(li_data["companies"]),
            "linkedin_posts_count": len(li_data["posts"]),
        },
        "youtube_videos": yt_videos,
        "linkedin": li_data,
    }
    with out_file.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    rel_out = str(out_file.relative_to(ROOT)).replace("\\", "/")
    if li_data["login_status"] == "WAITING_FOR_LOGIN":
        update_stage(
            "stage_2",
            "WAITING_FOR_LOGIN",
            outputs=[rel_out],
            waiting_for_login={
                "platform": "LinkedIn",
                "url": "https://www.linkedin.com/login",
                "stage": "stage_2",
                "message": "Sesi LinkedIn di ./.browser_profile perlu login manual atau verifikasi keamanan.",
            },
            notes="YouTube finished; LinkedIn requires manual login.",
        )
        print("WAITING_FOR_LOGIN: LinkedIn requires manual login.")
        sys.exit(2)

    update_stage(
        "stage_2",
        "COMPLETED",
        outputs=[rel_out],
        metrics={
            "youtube_videos": len(yt_videos),
            "linkedin_companies": len(li_data["companies"]),
            "linkedin_posts": len(li_data["posts"]),
        },
        notes="Stage 2 (Web Discovery, PDF Extraction, YouTube & LinkedIn) COMPLETED.",
    )
    print(f"STAGE_2_COMPLETED: {out_file}")


if __name__ == "__main__":
    main()
