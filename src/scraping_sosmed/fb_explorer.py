"""Stage 3B: Facebook Deep Explorer using Playwright Persistent Chrome Profile."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse

import httpx
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.processing.state_manager import update_stage

PROFILE_DIR = ROOT / ".browser_profile"
FB_DIR = ROOT / "Informasi" / "antigravity" / "facebook"
POSTER_DIR = ROOT / "Informasi" / "antigravity" / "assets_poster"
WEB_SCRAPE_DIR = ROOT / "Informasi" / "antigravity" / "web_scrape"
IG_DIR = ROOT / "Informasi" / "antigravity" / "instagram"
CHECKPOINT_FILE = FB_DIR / "fb_checkpoint.json"

FB_PAGE_SEARCH_QUERIES = [
    "Yayasan Cahaya Inspirasi Sofyan Tan",
    "YCIST",
]

FB_POST_SEARCH_QUERIES = [
    "Yayasan Cahaya Inspirasi Sofyan Tan",
    "YCIST Medan",
    "Harmony Cards Sofyan Tan",
    "Gerak Dampak Academy Medan",
    "InspirAction Satya Terra Bhinneka",
    "Sofyan Tan Scholarship",
]


def human_delay(low: float = 3.5, high: float = 8.0) -> None:
    time.sleep(random.uniform(low, high))


def check_login_or_challenge(page: Page) -> Optional[str]:
    url = page.url.lower()
    if "/login" in url or "checkpoint" in url or "recover" in url:
        return f"Redirected to {page.url}"
    try:
        if page.locator("input[name='email']").count() > 0 and page.locator("input[name='pass']").count() > 0:
            return "Facebook login form visible"
        body = page.inner_text("body")[:1500].lower()
        if any(k in body for k in ("log into facebook", "masuk ke facebook", "confirm your identity", "security check", "we suspended your account")):
            if page.locator("a[aria-label='Home'], a[aria-label='Beranda'], div[role='navigation']").count() == 0:
                return "Facebook login or security checkpoint detected"
    except Exception:
        pass
    return None


def discover_fb_urls_from_prior_stages() -> List[str]:
    urls: Set[str] = set()
    skip_segments = ("/sharer", "/plugins/", "/groups/", "/events/", "/watch/", "/share/", "/login", "/photo", "/reel/", "/stories/", "/search/")
    for folder in (WEB_SCRAPE_DIR, IG_DIR):
        for jf in sorted(folder.glob("*.json")):
            try:
                raw = jf.read_text(encoding="utf-8")
                for m in re.finditer(r"https?://(?:www\.|m\.|web\.)?facebook\.com/[A-Za-z0-9_.\-/=?&]+", raw):
                    u = m.group(0).split('"')[0].split("\\")[0].split("?")[0].rstrip(".,;)/")
                    low = u.lower()
                    if any(seg in low for seg in skip_segments):
                        continue
                    parsed = urlparse(low)
                    parts = [pt for pt in parsed.path.split("/") if pt]
                    if len(parts) == 1 and parts[0] not in ("home.php", "profile.php", "pg", "pages"):
                        urls.add(f"https://www.facebook.com/{parts[0]}")
            except Exception:
                pass
    return sorted(urls)


def is_ycist_relevant_fb(text: str, page_name: str = "") -> bool:
    low = f"{page_name}\n{text}".lower()
    if "yayasan cahaya inspirasi sofyan tan" in low or "cahaya inspirasi sofyan tan" in low:
        return True
    if "sofyan tan scholarship" in low or "beasiswa sofyan tan" in low:
        return True
    if re.search(r"\bycist\b", low) and any(k in low for k in ("sofyan", "medan", "beasiswa", "harmony", "dampak", "inspiraction", "indika", "bhinneka")):
        return True
    if "harmony cards" in low and ("indika" in low or "medan" in low or "sofyan" in low):
        return True
    if "inspiraction" in low and ("satya terra bhinneka" in low or "sofyan" in low):
        return True
    return False


def download_fb_image(url: str, fname: str) -> Optional[str]:
    POSTER_DIR.mkdir(parents=True, exist_ok=True)
    dest = POSTER_DIR / fname
    if dest.exists() and dest.stat().st_size > 2500:
        return str(dest.relative_to(ROOT)).replace("\\", "/")
    try:
        with httpx.Client(follow_redirects=True, timeout=25.0) as client:
            r = client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200 and len(r.content) > 2500:
                dest.write_bytes(r.content)
                return str(dest.relative_to(ROOT)).replace("\\", "/")
    except Exception:
        pass
    return None


def expand_see_more(page: Page) -> None:
    try:
        page.evaluate(
            """() => {
                document.querySelectorAll('div[role="button"], span[role="button"]').forEach(el => {
                    const t = (el.innerText || '').trim().toLowerCase();
                    if (t === 'see more' || t === 'lihat selengkapnya' || t === 'selengkapnya') {
                        try { el.click(); } catch (e) {}
                    }
                });
            }"""
        )
    except Exception:
        pass


def search_fb_pages(page: Page) -> List[Dict[str, str]]:
    found: Dict[str, Dict[str, str]] = {}
    for q in FB_PAGE_SEARCH_QUERIES:
        url = f"https://www.facebook.com/search/pages/?q={q.replace(' ', '%20')}"
        page.goto(url, wait_until="domcontentloaded", timeout=35000)
        human_delay(4.0, 6.5)
        for _ in range(3):
            page.mouse.wheel(0, 1200)
            human_delay(3.5, 5.0)

        items = page.evaluate(
            """() => {
                const out = [];
                document.querySelectorAll('div[role="article"] a[href], a[role="presentation"][href]').forEach(a => {
                    const href = a.href.split('?')[0];
                    const txt = (a.innerText || '').trim();
                    if (href.includes('facebook.com/') && !href.includes('/search/') && txt.length > 2) {
                        out.push({href, text: txt});
                    }
                });
                return out;
            }"""
        )
        for it in items:
            href = it["href"].rstrip("/")
            txt_low = it["text"].lower()
            if any(k in txt_low or k in href.lower() for k in ("cahaya inspirasi", "ycist", "sofyan tan", "sultan iskandar muda", "satya terra bhinneka")):
                found[href] = {"url": href, "name": it["text"], "query": q}
    return list(found.values())


def extract_page_about(page: Page, page_url: str) -> Dict[str, Any]:
    about_sections: Dict[str, str] = {}
    external_links: List[str] = []
    for suffix in ("/about", "/about_contact_and_basic_info", "/about_profile_transparency"):
        target = page_url.rstrip("/") + suffix
        try:
            page.goto(target, wait_until="domcontentloaded", timeout=30000)
            human_delay(3.5, 5.5)
            txt = page.inner_text("div[role='main']") if page.locator("div[role='main']").count() > 0 else page.inner_text("body")
            about_sections[suffix] = txt[:5000]
            links = page.eval_on_selector_all(
                "div[role='main'] a[href^='http']",
                "els => els.map(e => e.href)",
            )
            for l in links:
                if "facebook.com" not in urlparse(l).netloc.lower() and l not in external_links:
                    external_links.append(l)
        except Exception:
            pass

    return {
        "page_url": page_url,
        "about_sections": about_sections,
        "external_links": external_links[:30],
    }


def extract_timeline_posts(page: Page, target_url: str, source_tag: str, max_scrolls: int = 55) -> List[Dict[str, Any]]:
    page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
    human_delay(4.0, 6.5)

    posts_map: Dict[str, Dict[str, Any]] = {}
    stale = 0
    for s_idx in range(max_scrolls):
        expand_see_more(page)
        time.sleep(0.8)
        batch = page.evaluate(
            """() => {
                const arts = document.querySelectorAll('div[role="article"]');
                const out = [];
                arts.forEach(art => {
                    const txt = (art.innerText || '').trim();
                    if (txt.length < 25) return;
                    const links = Array.from(art.querySelectorAll('a[href]')).map(a => ({
                        href: a.href,
                        text: (a.innerText || '').trim()
                    }));
                    const imgs = Array.from(art.querySelectorAll('img'))
                        .filter(i => (i.naturalWidth || 0) >= 250)
                        .map(i => i.src);
                    out.push({text: txt.slice(0, 6000), links: links.slice(0, 30), imgs: imgs.slice(0, 8)});
                });
                return out;
            }"""
        )

        added = 0
        for b in batch:
            links = b.get("links", [])
            permalink = ""
            tagged_links: List[Dict[str, str]] = []
            date_hint = ""
            for l in links:
                href = l["href"]
                if any(p in href for p in ("/posts/", "/permalink/", "/videos/", "/reel/", "/photo", "story_fbid=")) and not permalink:
                    permalink = href.split("&__cft__")[0]
                    if len(l["text"]) >= 3 and len(l["text"]) <= 40:
                        date_hint = l["text"]
                elif "facebook.com/" in href and l["text"] and not any(x in href for x in ("/hashtag/", "/sharer", "/photo")):
                    tagged_links.append({"name": l["text"], "url": href.split("?")[0]})

            key = permalink or hashlib.sha1(b["text"][:200].encode("utf-8")).hexdigest()
            if key not in posts_map:
                added += 1
                img_files: List[str] = []
                for idx, iurl in enumerate(b.get("imgs", [])[:4], start=1):
                    short_h = hashlib.md5(f"{key}_{idx}".encode("utf-8")).hexdigest()[:10]
                    saved = download_fb_image(iurl, f"fb_post_{short_h}.jpg")
                    if saved:
                        img_files.append(saved)

                posts_map[key] = {
                    "source_tag": source_tag,
                    "permalink": permalink or target_url,
                    "date_hint": date_hint,
                    "text": b["text"],
                    "tagged_accounts": tagged_links,
                    "downloaded_images": img_files,
                }

        stale = stale + 1 if added == 0 else 0
        if stale >= 6:
            break
        page.mouse.wheel(0, 1800)
        human_delay(3.5, 7.5)
        if (s_idx + 1) % 10 == 0:
            print(f"    [FB scroll {s_idx+1}] collected {len(posts_map)} posts on {source_tag}")

    return list(posts_map.values())


def extract_events(page: Page, page_url: str) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    event_urls: Set[str] = set()
    for suffix in ("/events", "/past_hosted_events"):
        try:
            page.goto(page_url.rstrip("/") + suffix, wait_until="domcontentloaded", timeout=30000)
            human_delay(3.5, 5.5)
            # Click Past Events tab/button if visible
            past_btn = page.locator("a:has-text('Past'), span:has-text('Past Events'), span:has-text('Acara Lalu')")
            if past_btn.count() > 0 and past_btn.first.is_visible():
                try:
                    past_btn.first.click()
                    human_delay(3.0, 5.0)
                except Exception:
                    pass
            for _ in range(4):
                links = page.eval_on_selector_all(
                    "a[href*='/events/']",
                    "els => els.map(e => e.href.split('?')[0])",
                )
                for l in links:
                    if re.search(r"/events/\d+", l):
                        event_urls.add(l)
                page.mouse.wheel(0, 1200)
                human_delay(3.5, 5.0)
        except Exception:
            pass

    for eu in sorted(event_urls):
        try:
            page.goto(eu, wait_until="domcontentloaded", timeout=30000)
            human_delay(3.5, 5.5)
            expand_see_more(page)
            ev_data = page.evaluate(
                """() => {
                    const main = document.querySelector('div[role="main"]') || document.body;
                    const title = (main.querySelector('h1, h2')?.innerText || '').trim();
                    const text = (main.innerText || '').trim();
                    const links = Array.from(main.querySelectorAll('a[href]')).map(a => ({
                        href: a.href.split('?')[0],
                        text: (a.innerText || '').trim()
                    }));
                    const imgs = Array.from(main.querySelectorAll('img')).filter(i => (i.naturalWidth||0) >= 300).map(i => i.src);
                    return {title, text: text.slice(0, 5000), links: links.slice(0, 40), imgs: imgs.slice(0, 4)};
                }"""
            )
            poster_files: List[str] = []
            ev_id = re.search(r"/events/(\d+)", eu).group(1)
            for idx, iurl in enumerate(ev_data.get("imgs", [])[:2], start=1):
                saved = download_fb_image(iurl, f"fb_event_{ev_id}_s{idx}.jpg")
                if saved:
                    poster_files.append(saved)

            events.append(
                {
                    "event_url": eu,
                    "title": ev_data.get("title", ""),
                    "full_text": ev_data.get("text", ""),
                    "links_in_event": ev_data.get("links", []),
                    "downloaded_images": poster_files,
                }
            )
        except Exception as exc:
            print(f"  [FB event warn] {eu}: {exc}")

    return events


def extract_photos_and_albums(page: Page, page_url: str) -> List[Dict[str, Any]]:
    photos: List[Dict[str, Any]] = []
    for suffix in ("/photos", "/photos_albums"):
        try:
            page.goto(page_url.rstrip("/") + suffix, wait_until="domcontentloaded", timeout=30000)
            human_delay(3.5, 5.5)
            for _ in range(4):
                page.mouse.wheel(0, 1400)
                human_delay(3.5, 5.0)
            imgs = page.evaluate(
                """() => {
                    return Array.from(document.querySelectorAll('div[role="main"] img'))
                        .filter(i => (i.naturalWidth||0) >= 350)
                        .map(i => ({
                            src: i.src,
                            alt: i.alt || '',
                            link: i.closest('a') ? i.closest('a').href.split('&')[0] : ''
                        }));
                }"""
            )
            for idx, im in enumerate(imgs[:30]):
                h = hashlib.md5(im["src"].encode("utf-8")).hexdigest()[:10]
                saved = download_fb_image(im["src"], f"fb_album_{h}.jpg")
                if saved:
                    photos.append(
                        {
                            "source_tab": suffix,
                            "photo_url": im.get("link") or (page_url.rstrip("/") + suffix),
                            "alt_text": im.get("alt", ""),
                            "downloaded_image": saved,
                        }
                    )
        except Exception:
            pass
    return photos


def save_checkpoint(data: Dict[str, Any]) -> None:
    FB_DIR.mkdir(parents=True, exist_ok=True)
    with CHECKPOINT_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recheck", action="store_true", help="Run targeted Layer-2 recheck")
    args = parser.parse_args()

    FB_DIR.mkdir(parents=True, exist_ok=True)
    POSTER_DIR.mkdir(parents=True, exist_ok=True)
    update_stage("stage_3", "IN_PROGRESS", notes="Running Stage 3B Facebook Deep Explorer.")

    checkpoint: Dict[str, Any] = {
        "discovered_pages": [],
        "about_pages": {},
        "timeline_posts": [],
        "events": [],
        "photos_albums": [],
        "public_search_posts": [],
    }
    if CHECKPOINT_FILE.exists():
        checkpoint = json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8"))

    prior_fb_urls = discover_fb_urls_from_prior_stages()
    print(f"FB URLs found in prior stages: {prior_fb_urls}")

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
            page.goto("https://www.facebook.com/", wait_until="domcontentloaded", timeout=35000)
            human_delay(4.0, 6.0)

            login_issue = check_login_or_challenge(page)
            if login_issue:
                save_checkpoint(checkpoint)
                update_stage(
                    "stage_3",
                    "WAITING_FOR_LOGIN",
                    waiting_for_login={
                        "platform": "Facebook",
                        "url": "https://www.facebook.com/",
                        "stage": "stage_3",
                        "reason": login_issue,
                        "message": "Facebook memerlukan login manual atau verifikasi keamanan di ./.browser_profile.",
                    },
                    notes=f"Paused for Facebook login: {login_issue}",
                )
                print(f"WAITING_FOR_LOGIN: Facebook ({login_issue})")
                sys.exit(2)

            if not args.recheck or not checkpoint["discovered_pages"]:
                pages_found = search_fb_pages(page)
                for pu in prior_fb_urls:
                    if "/posts/" not in pu and "/videos/" not in pu:
                        pages_found.append({"url": pu.rstrip("/"), "name": pu, "query": "prior_stage"})
                # Deduplicate pages
                uniq_pages = {p["url"]: p for p in pages_found}
                checkpoint["discovered_pages"] = list(uniq_pages.values())
                save_checkpoint(checkpoint)

            ycist_pages = [
                p["url"]
                for p in checkpoint["discovered_pages"]
                if any(k in (p.get("name", "") + " " + p.get("url", "")).lower() for k in ("cahaya", "ycist", "sofyantan", "sofyan.tan"))
            ]
            print(f"Primary YCIST Facebook pages: {ycist_pages}")

            for p_url in ycist_pages:
                if p_url not in checkpoint["about_pages"]:
                    print(f"Extracting FB About for {p_url}...")
                    checkpoint["about_pages"][p_url] = extract_page_about(page, p_url)
                    save_checkpoint(checkpoint)

                if not args.recheck:
                    print(f"Extracting FB Timeline Posts for {p_url}...")
                    t_posts = extract_timeline_posts(page, p_url, f"fb_page:{p_url}", max_scrolls=55)
                    checkpoint["timeline_posts"].extend(t_posts)
                    save_checkpoint(checkpoint)

                print(f"Extracting FB Events & Past Events for {p_url}...")
                evs = extract_events(page, p_url)
                existing_ev_urls = {e["event_url"] for e in checkpoint["events"]}
                for e in evs:
                    if e["event_url"] not in existing_ev_urls:
                        checkpoint["events"].append(e)
                save_checkpoint(checkpoint)

                print(f"Extracting FB Photos & Albums for {p_url}...")
                phs = extract_photos_and_albums(page, p_url)
                existing_ph_srcs = {ph["downloaded_image"] for ph in checkpoint["photos_albums"]}
                for ph in phs:
                    if ph["downloaded_image"] not in existing_ph_srcs:
                        checkpoint["photos_albums"].append(ph)
                save_checkpoint(checkpoint)

            # Public Post Search for partner posts & program mentions
            print("Searching Facebook public posts for YCIST & programs...")
            existing_search_keys = {p.get("permalink") or p.get("text", "")[:120] for p in checkpoint["public_search_posts"]}
            for q in FB_POST_SEARCH_QUERIES:
                search_url = f"https://www.facebook.com/search/posts/?q={q.replace(' ', '%20')}"
                found_posts = extract_timeline_posts(page, search_url, f"fb_search:{q}", max_scrolls=12)
                for fp in found_posts:
                    if not is_ycist_relevant_fb(fp.get("text", "")):
                        continue
                    k = fp.get("permalink") or fp.get("text", "")[:120]
                    if k not in existing_search_keys:
                        existing_search_keys.add(k)
                        checkpoint["public_search_posts"].append(fp)
                save_checkpoint(checkpoint)
        finally:
            context.close()

    # Deduplicate timeline_posts
    seen_tp: Dict[str, Dict[str, Any]] = {}
    for tp in checkpoint["timeline_posts"]:
        k = tp.get("permalink") or hashlib.sha1(tp.get("text", "")[:150].encode("utf-8")).hexdigest()
        seen_tp[k] = tp

    date_prefix = datetime.now().strftime("%Y-%m-%d")
    out_file = FB_DIR / f"{date_prefix}_facebook_full.json"
    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "summary": {
            "discovered_pages_count": len(checkpoint["discovered_pages"]),
            "ycist_pages_about_count": len(checkpoint["about_pages"]),
            "timeline_posts_count": len(seen_tp),
            "events_count": len(checkpoint["events"]),
            "photos_albums_count": len(checkpoint["photos_albums"]),
            "public_search_posts_count": len(checkpoint["public_search_posts"]),
        },
        "discovered_pages": checkpoint["discovered_pages"],
        "about_pages": checkpoint["about_pages"],
        "timeline_posts": list(seen_tp.values()),
        "events": checkpoint["events"],
        "photos_albums": checkpoint["photos_albums"],
        "public_search_posts": checkpoint["public_search_posts"],
    }
    with out_file.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    rel_out = str(out_file.relative_to(ROOT)).replace("\\", "/")
    update_stage(
        "stage_3",
        "IN_PROGRESS",
        outputs=[rel_out],
        metrics={
            "fb_timeline_posts": len(seen_tp),
            "fb_events": len(checkpoint["events"]),
            "fb_public_search_posts": len(checkpoint["public_search_posts"]),
        },
        notes=f"Stage 3B Facebook complete: {len(seen_tp)} timeline posts, {len(checkpoint['events'])} events, {len(checkpoint['public_search_posts'])} search posts.",
    )
    print(f"STAGE_3B_DONE: {out_file}")


if __name__ == "__main__":
    main()
