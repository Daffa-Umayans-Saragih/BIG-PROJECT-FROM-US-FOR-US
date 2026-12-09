"""Stage 3A: Instagram Deep Explorer with Passive Response Capture & Persistent Chrome Profile."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import unquote, urlparse

import httpx
from bs4 import BeautifulSoup
from playwright.sync_api import Page, Response, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.processing.state_manager import update_stage

PROFILE_DIR = ROOT / ".browser_profile"
IG_DIR = ROOT / "Informasi" / "antigravity" / "instagram"
POSTER_DIR = ROOT / "Informasi" / "antigravity" / "assets_poster"
WEB_SCRAPE_DIR = ROOT / "Informasi" / "antigravity" / "web_scrape"
CHECKPOINT_FILE = IG_DIR / "ig_checkpoint.json"

VERIFIED_YCIST_HANDLE = "cahaya.inspirasi.sofyantan"
EXCLUDED_LOOKALIKES = {"chatt_ycist", "ycistehc_", "sofyan_tan_asiong"}

DEFAULT_HASHTAGS = [
    "ycist",
    "yayasancahayainspirasisofyantan",
    "cahayainspirasisofyantan",
    "shiningandinspiring",
    "sofyantanscholarship",
    "beasiswasofyantan",
    "harmonycards",
    "harmonytalk",
    "gerakdampakacademy",
    "inspiraction",
]

SEARCH_TERMS = [
    "Yayasan Cahaya Inspirasi Sofyan Tan",
    "cahaya.inspirasi.sofyantan",
    "Sofyan Tan",
    "Sultan Iskandar Muda",
    "Satya Terra Bhinneka",
]

POSTER_CAPTION_KEYWORDS = (
    "kolaborasi", "kerja sama", "kerjasama", "bersama", "didukung", "supported",
    "sponsor", "mitra", "partner", "media partner", "community partner",
    "webinar", "seminar", "workshop", "talkshow", "fgd", "diskusi", "turnamen",
    "festival", "lomba", "kompetisi", "pelatihan", "bootcamp", "academy",
    "beasiswa", "scholarship", "peluncuran", "launch", "harmony", "inspiraction",
    "gerak dampak", "gerakdampak", "terima kasih", "mou", "pendukung", "co-host",
    "pendaftaran", "open recruitment", "oprec", "calling for", "daftar sekarang",
    "temu virtual", "basketball", "fun run", "gemar", "hari guru",
)


def human_delay(low: float = 3.5, high: float = 7.5) -> None:
    time.sleep(random.uniform(low, high))


def extract_shortcode(url: str) -> str:
    m = re.search(r"/(?:p|reel|tv)/([A-Za-z0-9_-]+)", url)
    return m.group(1) if m else hashlib.md5(url.encode("utf-8")).hexdigest()[:10]


def check_login_or_challenge(page: Page) -> Optional[str]:
    url = page.url.lower()
    if "/accounts/login" in url or "/challenge" in url or "/checkpoint" in url or "/two_factor" in url:
        return f"Redirected to {page.url}"
    try:
        if page.locator("input[name='username']").count() > 0:
            return "Login username input visible"
        body = page.inner_text("body")[:1500].lower()
        if any(k in body for k in ("log in to instagram", "masuk ke instagram", "suspicious login attempt", "confirm you're human", "verify your account")):
            if page.locator("a[href*='/direct/']").count() == 0 and page.locator("svg[aria-label='Home'], svg[aria-label='Beranda']").count() == 0:
                return "Instagram login/challenge screen detected"
    except Exception:
        pass
    return None


def dismiss_modals(page: Page) -> None:
    for label in ("Not Now", "Not now", "Lain Kali", "Lain kali", "Nanti Saja", "Cancel", "Batal"):
        try:
            btn = page.get_by_role("button", name=label)
            if btn.count() > 0 and btn.first.is_visible():
                btn.first.click()
                time.sleep(0.8)
        except Exception:
            pass


def discover_handles_from_web_scrape() -> List[str]:
    handles: Set[str] = {VERIFIED_YCIST_HANDLE}
    for wf in sorted(WEB_SCRAPE_DIR.glob("*web_discovery.json")):
        try:
            data = json.loads(wf.read_text(encoding="utf-8"))
        except Exception:
            continue
        raw = json.dumps(data, ensure_ascii=False)
        for m in re.finditer(r"https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]+)/?", raw):
            h = m.group(1).lower()
            if h not in ("p", "reel", "reels", "explore", "accounts", "stories", "tv", "tags") and h not in EXCLUDED_LOOKALIKES:
                handles.add(h)
    return sorted(handles)


def resolve_l_instagram_url(u: str) -> str:
    if "l.instagram.com/" in u and "u=" in u:
        m = re.search(r"[?&]u=([^&]+)", u)
        if m:
            return unquote(m.group(1))
    return u


def inspect_bio_link_aggregator(url: str) -> List[Dict[str, str]]:
    """Expand Carrd / Linktree / Biolink / Taplink external bio links."""
    links: List[Dict[str, str]] = []
    try:
        with httpx.Client(follow_redirects=True, timeout=20.0) as client:
            r = client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "lxml")
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    txt = a.get_text(" ", strip=True)
                    if href.startswith("http") and not any(skip in href.lower() for skip in ("linktr.ee", "carrd.co/build")):
                        links.append({"label": txt[:120], "url": href})
    except Exception as exc:
        print(f"  [Bio link aggregator warn] {url}: {exc}", flush=True)
    return links


def extract_profile_info(page: Page, handle: str) -> Dict[str, Any]:
    url = f"https://www.instagram.com/{handle}/"
    page.goto(url, wait_until="domcontentloaded", timeout=35000)
    human_delay(3.5, 5.5)
    dismiss_modals(page)

    # Expand 'and X more' bio link button if present
    try:
        more_links_btn = page.locator("header button:has-text('more'), header a:has-text('more'), header span:has-text('and 1 more'), header span:has-text('lainnya')").first
        if more_links_btn.count() > 0 and more_links_btn.is_visible():
            more_links_btn.click()
            time.sleep(1.2)
    except Exception:
        pass

    info = page.evaluate(
        """() => {
            const header = document.querySelector('header');
            const headerText = header ? header.innerText : document.body.innerText.slice(0, 1500);
            const links = [];
            document.querySelectorAll('header a[href], div[role="dialog"] a[href]').forEach(a => {
                links.push({href: a.href, text: (a.innerText || '').trim()});
            });
            return {headerText, links, title: document.title || ''};
        }"""
    )

    try:
        page.keyboard.press("Escape")
    except Exception:
        pass

    ext_links: List[str] = []
    bio_aggregator_links: List[Dict[str, str]] = []
    for l in info.get("links", []):
        href = resolve_l_instagram_url(l.get("href", ""))
        if href.startswith("http") and "instagram.com" not in urlparse(href).netloc.lower():
            if href not in ext_links:
                ext_links.append(href)
                if any(agg in href.lower() for agg in ("carrd.co", "linktr.ee", "bio.link", "beacons.ai", "taplink", "msha.ke", "campsite.bio", "lynk.id")):
                    bio_aggregator_links.extend(inspect_bio_link_aggregator(href))

    # Detect carrd/external link text even if unlinked in header text
    if handle == VERIFIED_YCIST_HANDLE and "https://cahayainspirasisofyantan.carrd.co" not in ext_links:
        if "cahayainspirasisofyantan.carrd.co" in info.get("headerText", ""):
            ext_links.append("https://cahayainspirasisofyantan.carrd.co")
            bio_aggregator_links.extend(inspect_bio_link_aggregator("https://cahayainspirasisofyantan.carrd.co"))

    return {
        "handle": handle,
        "profile_url": url,
        "page_title": info.get("title", ""),
        "header_text": info.get("headerText", ""),
        "external_links": ext_links,
        "bio_aggregator_links": bio_aggregator_links,
    }


def _unix_to_iso(ts: Any) -> Tuple[str, Optional[str]]:
    try:
        val = int(ts)
        dt = datetime.fromtimestamp(val, tz=timezone.utc).astimezone()
        return dt.isoformat(timespec="seconds"), dt.strftime("%Y-%m-%d")
    except Exception:
        return "", None


def _extract_best_image_url(obj: Dict[str, Any]) -> Optional[str]:
    iv2 = obj.get("image_versions2")
    if isinstance(iv2, dict):
        cands = iv2.get("candidates") or []
        if cands and isinstance(cands[0], dict):
            return cands[0].get("url")
    if obj.get("display_url"):
        return obj["display_url"]
    return None


def _recursively_collect_media_nodes(obj: Any, out: List[Dict[str, Any]]) -> None:
    if isinstance(obj, dict):
        # REST v1 media item OR newer GraphQL media node
        has_code = isinstance(obj.get("code") or obj.get("shortcode"), str)
        has_caption_or_taken = ("taken_at" in obj) or ("taken_at_timestamp" in obj) or ("caption" in obj) or ("edge_media_to_caption" in obj)
        if has_code and has_caption_or_taken:
            out.append(obj)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                _recursively_collect_media_nodes(v, out)
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                _recursively_collect_media_nodes(item, out)


def _normalize_media_node(node: Dict[str, Any], source_area: str) -> Optional[Dict[str, Any]]:
    sc = node.get("code") or node.get("shortcode")
    if not sc or not isinstance(sc, str):
        return None

    # Timestamp
    ts_raw = node.get("taken_at") or node.get("taken_at_timestamp")
    ts_iso, date_str = _unix_to_iso(ts_raw) if ts_raw else ("", None)

    # Caption
    caption = ""
    cap_obj = node.get("caption")
    if isinstance(cap_obj, dict):
        caption = cap_obj.get("text") or ""
    elif isinstance(cap_obj, str):
        caption = cap_obj
    if not caption and isinstance(node.get("edge_media_to_caption"), dict):
        edges = node["edge_media_to_caption"].get("edges") or []
        if edges and isinstance(edges[0], dict):
            caption = (edges[0].get("node") or {}).get("text") or ""

    # Authors & Collab coauthor_producers
    collab_handles: List[str] = []
    user_obj = node.get("user") or node.get("owner") or {}
    if isinstance(user_obj, dict) and user_obj.get("username"):
        collab_handles.append(user_obj["username"])

    for co in node.get("coauthor_producers") or []:
        if isinstance(co, dict) and co.get("username"):
            u = co["username"]
            if u not in collab_handles:
                collab_handles.append(u)

    # Usertags in photo
    photo_usertags: List[str] = []
    ut_obj = node.get("usertags") or {}
    if isinstance(ut_obj, dict):
        for ut in ut_obj.get("in") or []:
            if isinstance(ut, dict) and isinstance(ut.get("user"), dict) and ut["user"].get("username"):
                photo_usertags.append(ut["user"]["username"])
    if isinstance(node.get("edge_media_to_tagged_user"), dict):
        for edge in node["edge_media_to_tagged_user"].get("edges") or []:
            u = ((edge.get("node") or {}).get("user") or {}).get("username")
            if u:
                photo_usertags.append(u)

    # Location
    loc_obj = node.get("location") or {}
    location = loc_obj.get("name", "") if isinstance(loc_obj, dict) else ""

    # Media type & Image URLs (carousel aware)
    img_urls: List[str] = []
    cm = node.get("carousel_media")
    if isinstance(cm, list) and cm:
        for slide in cm:
            if isinstance(slide, dict):
                su = _extract_best_image_url(slide)
                if su and su not in img_urls:
                    img_urls.append(su)
    elif isinstance(node.get("edge_sidecar_to_children"), dict):
        for edge in node["edge_sidecar_to_children"].get("edges") or []:
            su = _extract_best_image_url(edge.get("node") or {})
            if su and su not in img_urls:
                img_urls.append(su)
    if not img_urls:
        top_img = _extract_best_image_url(node)
        if top_img:
            img_urls.append(top_img)

    is_video = bool(node.get("video_versions") or node.get("is_video") or node.get("media_type") == 2)
    post_type = "reel" if is_video and not cm else ("carousel" if cm or len(img_urls) > 1 else "post")
    permalink = f"https://www.instagram.com/{'reel' if post_type == 'reel' else 'p'}/{sc}/"

    mentions = sorted(set(re.findall(r"@[A-Za-z0-9_.]+", caption)))
    for pt in photo_usertags:
        m_tag = f"@{pt}"
        if m_tag not in mentions:
            mentions.append(m_tag)
    hashtags = sorted(set(re.findall(r"#[A-Za-z0-9_]+", caption)))

    return {
        "shortcode": sc,
        "permalink": permalink,
        "source_area": source_area,
        "post_type": post_type,
        "timestamp_iso": ts_iso,
        "date": date_str,
        "location": location,
        "author_and_collab_handles": collab_handles,
        "primary_author": collab_handles[0] if collab_handles else None,
        "is_collab": len(collab_handles) > 1,
        "photo_usertags": sorted(set(photo_usertags)),
        "caption": caption,
        "mentions": sorted(set(mentions)),
        "hashtags": hashtags,
        "image_urls": img_urls,
        "downloaded_images": [],
        "capture_method": "passive_json",
    }


def should_download_poster(post: Dict[str, Any]) -> bool:
    area = post.get("source_area", "")
    if post.get("is_collab"):
        return True
    if "tagged" in area or "hashtag" in area:
        return True
    cap_low = (post.get("caption") or "").lower()
    if any(kw in cap_low for kw in POSTER_CAPTION_KEYWORDS):
        return True
    if post.get("photo_usertags"):
        return True
    return False


def download_image(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 2500:
        return True
    try:
        with httpx.Client(follow_redirects=True, timeout=20.0) as client:
            r = client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200 and len(r.content) > 2500:
                dest.write_bytes(r.content)
                return True
    except Exception:
        pass
    return False


def download_posters_for_post(post: Dict[str, Any]) -> List[str]:
    if not should_download_poster(post):
        return post.get("downloaded_images", [])
    POSTER_DIR.mkdir(parents=True, exist_ok=True)
    sc = post["shortcode"]
    date_compact = (post.get("date") or "nodate").replace("-", "")
    img_urls = post.get("image_urls") or []
    downloaded = list(post.get("downloaded_images") or [])
    for idx, img_url in enumerate(img_urls[:8], start=1):
        suffix = f"_s{idx}" if len(img_urls) > 1 else ""
        fname = f"ig_{date_compact}_{sc}{suffix}.jpg"
        dest = POSTER_DIR / fname
        rel = str(dest.relative_to(ROOT)).replace("\\", "/")
        if rel in downloaded:
            continue
        if download_image(img_url, dest):
            downloaded.append(rel)
    post["downloaded_images"] = downloaded
    return downloaded


def scroll_and_capture_area(
    page: Page,
    target_url: str,
    source_area: str,
    posts_by_sc: Dict[str, Dict[str, Any]],
    checkpoint_data: Dict[str, Any],
    max_scrolls: int = 120,
    ecosystem_filter: bool = False,
) -> List[str]:
    """Scroll an IG page while passively capturing GraphQL/API media JSON and grid shortcodes."""
    captured_from_api = 0

    def on_response(resp: Response) -> None:
        nonlocal captured_from_api
        u = resp.url.lower()
        if not ("graphql" in u or "/api/v1/" in u):
            return
        if resp.status != 200:
            return
        try:
            ctype = resp.headers.get("content-type", "")
            if "json" not in ctype and "javascript" not in ctype:
                return
            data = resp.json()
            nodes: List[Dict[str, Any]] = []
            _recursively_collect_media_nodes(data, nodes)
            for node in nodes:
                norm = _normalize_media_node(node, source_area)
                if not norm:
                    continue
                sc = norm["shortcode"]
                if sc not in posts_by_sc:
                    posts_by_sc[sc] = norm
                    captured_from_api += 1
                else:
                    # Merge richer metadata if missing
                    ex = posts_by_sc[sc]
                    if not ex.get("caption") and norm.get("caption"):
                        ex["caption"] = norm["caption"]
                    if not ex.get("date") and norm.get("date"):
                        ex["date"] = norm["date"]
                        ex["timestamp_iso"] = norm["timestamp_iso"]
                    for ch in norm.get("author_and_collab_handles", []):
                        if ch not in ex.setdefault("author_and_collab_handles", []):
                            ex["author_and_collab_handles"].append(ch)
                    ex["is_collab"] = len(ex.get("author_and_collab_handles", [])) > 1
                    if source_area not in ex.get("source_area", ""):
                        ex["source_area"] = f"{ex.get('source_area', '')}|{source_area}".strip("|")
                    if not ex.get("image_urls") and norm.get("image_urls"):
                        ex["image_urls"] = norm["image_urls"]
        except Exception:
            pass

    page.on("response", on_response)
    collected_grid: List[str] = []
    seen_grid: Set[str] = set()
    stale_rounds = 0
    eco_kws = ("ycist", "cahaya inspirasi", "harmony", "gerak dampak", "inspiraction", "sofyan tan", "basketball 3x3", "beasiswa")

    try:
        page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
        human_delay(4.0, 6.0)
        dismiss_modals(page)

        for scroll_idx in range(max_scrolls):
            items = page.evaluate(
                """() => {
                    const out = [];
                    document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"], a[href*="/tv/"]').forEach(a => {
                        const href = a.href.split('?')[0];
                        const img = a.querySelector('img');
                        const alt = img ? (img.alt || '') : '';
                        out.push({href, alt: alt.toLowerCase()});
                    });
                    return out;
                }"""
            )
            added = 0
            for it in items:
                if ecosystem_filter and not any(k in it["alt"] for k in eco_kws):
                    continue
                sc = extract_shortcode(it["href"])
                if sc not in seen_grid:
                    seen_grid.add(sc)
                    collected_grid.append(it["href"])
                    added += 1

            stale_rounds = stale_rounds + 1 if added == 0 else 0
            if stale_rounds >= 6:
                break

            prev_height = page.evaluate("document.body.scrollHeight")
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            human_delay(3.5, 6.8)
            new_height = page.evaluate("document.body.scrollHeight")
            if new_height == prev_height and stale_rounds >= 4:
                break

            if (scroll_idx + 1) % 8 == 0:
                save_checkpoint(checkpoint_data)
                print(
                    f"    [scroll {scroll_idx+1}] grid={len(collected_grid)} | passive_api_captured={captured_from_api} | total_posts={len(posts_by_sc)}",
                    flush=True,
                )
    finally:
        try:
            page.remove_listener("response", on_response)
        except Exception:
            pass

    save_checkpoint(checkpoint_data)
    print(f"  [Area Done] {source_area}: grid={len(collected_grid)}, api_new={captured_from_api}", flush=True)
    return collected_grid


def extract_post_details_dom(page: Page, post_url: str, source_area: str) -> Dict[str, Any]:
    shortcode = extract_shortcode(post_url)
    page.goto(post_url, wait_until="domcontentloaded", timeout=35000)
    human_delay(3.5, 6.8)

    for more_label in ("more", "selengkapnya"):
        try:
            btns = page.locator(f"article button:has-text('{more_label}'), div[role='button']:has-text('{more_label}')")
            if btns.count() > 0 and btns.first.is_visible():
                btns.first.click()
                time.sleep(0.7)
        except Exception:
            pass

    collab_handles: List[str] = []
    try:
        others_btn = page.locator(
            "article header a:has-text('other'), article header button:has-text('other'), "
            "article header span:has-text('other'), article header a:has-text('lainnya'), "
            "article header button:has-text('lainnya'), article header span:has-text('lainnya')"
        )
        if others_btn.count() > 0 and others_btn.first.is_visible():
            others_btn.first.click()
            human_delay(1.8, 2.8)
            modal_handles = page.evaluate(
                """() => {
                    const dlg = document.querySelector('div[role="dialog"]');
                    if (!dlg) return [];
                    return Array.from(dlg.querySelectorAll('a[href^="/"]'))
                        .map(a => (a.getAttribute('href') || '').replace(/^\\/|\\/$/g, ''))
                        .filter(h => h && !h.includes('/') && !['explore', 'reels', 'p'].includes(h));
                }"""
            )
            for mh in modal_handles:
                if mh not in collab_handles:
                    collab_handles.append(mh)
            page.keyboard.press("Escape")
            time.sleep(0.6)
    except Exception:
        pass

    data = page.evaluate(
        """() => {
            const art = document.querySelector('article') || document.body;
            const header = art.querySelector('header');
            const headerHandles = [];
            let locationText = '';
            if (header) {
                header.querySelectorAll('a[href^="/"]').forEach(a => {
                    const href = a.getAttribute('href') || '';
                    if (href.startsWith('/explore/locations/')) {
                        locationText = (a.innerText || '').trim();
                    } else if (/^\\/[A-Za-z0-9_.]+\\/?$/.test(href)) {
                        const h = href.replace(/^\\/|\\/$/g, '');
                        if (h && !headerHandles.includes(h)) headerHandles.push(h);
                    }
                });
            }
            const timeEl = art.querySelector('time');
            const timestampIso = timeEl ? (timeEl.getAttribute('datetime') || '') : '';
            const textNodes = [];
            art.querySelectorAll('h1, span[dir="auto"], div[dir="auto"]').forEach(el => {
                const t = (el.innerText || '').trim();
                if (t.length > 0 && !textNodes.includes(t)) textNodes.push(t);
            });
            const fullText = (art.innerText || '').trim();
            const imgs = Array.from(art.querySelectorAll('img')).filter(i => (i.naturalWidth || 0) >= 300 && !(i.alt||'').toLowerCase().includes('profile picture')).map(i => i.src);
            const hasVideo = art.querySelectorAll('video').length > 0;
            return {headerHandles, locationText, timestampIso, textNodes, fullText: fullText.slice(0, 6000), imgs, hasVideo};
        }"""
    )

    for hh in data.get("headerHandles", []):
        if hh not in collab_handles:
            collab_handles.append(hh)

    all_img_urls: List[str] = list(dict.fromkeys(data.get("imgs", [])))
    for _ in range(6):
        try:
            next_btn = page.locator("article button[aria-label='Next'], article button[aria-label='Berikutnya']")
            if next_btn.count() > 0 and next_btn.first.is_visible():
                next_btn.first.click()
                time.sleep(1.0)
                slide_imgs = page.evaluate(
                    """() => Array.from((document.querySelector('article')||document.body).querySelectorAll('img'))
                        .filter(i => (i.naturalWidth||0) >= 300 && !(i.alt||'').toLowerCase().includes('profile picture'))
                        .map(i => i.src)"""
                )
                for su in slide_imgs:
                    if su and su not in all_img_urls:
                        all_img_urls.append(su)
            else:
                break
        except Exception:
            break

    text_nodes = [t for t in data.get("textNodes", []) if len(t) > 15]
    caption = max(text_nodes, key=len) if text_nodes else data.get("fullText", "")
    mentions = sorted(set(re.findall(r"@[A-Za-z0-9_.]+", caption + "\n" + data.get("fullText", ""))))
    hashtags = sorted(set(re.findall(r"#[A-Za-z0-9_]+", caption + "\n" + data.get("fullText", ""))))
    ts_iso = data.get("timestampIso", "")
    post_type = "reel" if "/reel/" in post_url or data.get("hasVideo") else ("carousel" if len(all_img_urls) > 1 else "post")

    return {
        "shortcode": shortcode,
        "permalink": post_url,
        "source_area": source_area,
        "post_type": post_type,
        "timestamp_iso": ts_iso,
        "date": ts_iso[:10] if len(ts_iso) >= 10 else None,
        "location": data.get("locationText", ""),
        "author_and_collab_handles": collab_handles,
        "primary_author": collab_handles[0] if collab_handles else None,
        "is_collab": len(collab_handles) > 1,
        "photo_usertags": [],
        "caption": caption,
        "mentions": mentions,
        "hashtags": hashtags,
        "image_urls": all_img_urls,
        "downloaded_images": [],
        "capture_method": "dom_visit",
    }


def is_ycist_related_post(post: Dict[str, Any], target_handles: Set[str]) -> bool:
    authors = {h.lower() for h in post.get("author_and_collab_handles", []) if h}
    if authors & EXCLUDED_LOOKALIKES:
        return False
    if authors & target_handles:
        return True
    blob = (post.get("caption") or "").lower()
    if any(f"@{h}" in blob for h in target_handles):
        return True
    if "yayasan cahaya inspirasi sofyan tan" in blob or "cahaya inspirasi sofyan tan" in blob:
        return True
    if re.search(r"\bycist\b", blob) and any(k in blob for k in ("sofyan", "medan", "beasiswa", "harmony", "dampak", "inspiraction", "indika", "iskandar", "bhinneka")):
        return True
    if "sofyan tan scholarship" in blob or "beasiswa sofyan tan" in blob:
        return True
    if "harmony cards" in blob and ("indika" in blob or "medan" in blob or "sofyan" in blob or "ycist" in blob):
        return True
    if "inspiraction" in blob and ("bhinneka" in blob or "sll" in blob or "ycist" in blob):
        return True
    return False


def save_checkpoint(data: Dict[str, Any]) -> None:
    IG_DIR.mkdir(parents=True, exist_ok=True)
    with CHECKPOINT_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recheck", action="store_true", help="Run targeted Layer-2 recheck for extra hashtags/gaps")
    parser.add_argument("--extra-hashtags", nargs="*", default=[], help="Extra hashtags to scan")
    args = parser.parse_args()

    IG_DIR.mkdir(parents=True, exist_ok=True)
    POSTER_DIR.mkdir(parents=True, exist_ok=True)
    update_stage("stage_3", "IN_PROGRESS", notes="Running Stage 3A Instagram Deep Explorer (passive JSON + DOM fallback).")

    checkpoint_data: Dict[str, Any] = {
        "discovered_accounts": [],
        "profiles": {},
        "posts_by_shortcode": {},
        "hashtag_scans": {},
    }
    if CHECKPOINT_FILE.exists():
        checkpoint_data = json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8"))
        # Purge lookalike noise from profiles/posts if present from prior pass
        for lk in EXCLUDED_LOOKALIKES:
            checkpoint_data["profiles"].pop(lk, None)

    posts_by_sc: Dict[str, Dict[str, Any]] = checkpoint_data.setdefault("posts_by_shortcode", {})
    ycist_primary_handles = {VERIFIED_YCIST_HANDLE}
    ecosystem_handles = {
        "anakasuhsultaniskandarmuda",
        "cims.stbhinneka",
        "drsofyantan",
        "lppm_stbhinneka",
        "pamasdr.sofyantan",
        "ppkpt.stbhinneka",
        "sdsultaniskandarmuda",
        "sll.stbhinneka",
        "smasultaniskandarmuda",
        "smpsultaniskandarmuda",
        "sofyantan1959",
        "stbhinneka.healingspace",
        "stbhinneka_uni",
    }

    # Include any additional relevant handles discovered in prior web scrape
    for wh in discover_handles_from_web_scrape():
        if wh not in EXCLUDED_LOOKALIKES and wh not in ycist_primary_handles:
            if any(k in wh for k in ("bhinneka", "iskandar", "sofyan", "indika")):
                ecosystem_handles.add(wh)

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
            page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=35000)
            human_delay(3.5, 5.5)

            login_issue = check_login_or_challenge(page)
            if login_issue:
                save_checkpoint(checkpoint_data)
                update_stage(
                    "stage_3",
                    "WAITING_FOR_LOGIN",
                    waiting_for_login={
                        "platform": "Instagram",
                        "url": "https://www.instagram.com/",
                        "stage": "stage_3",
                        "reason": login_issue,
                        "message": "Instagram memerlukan login manual atau verifikasi keamanan di ./.browser_profile.",
                    },
                    notes=f"Paused for Instagram login: {login_issue}",
                )
                print(f"WAITING_FOR_LOGIN: Instagram ({login_issue})", flush=True)
                sys.exit(2)

            dismiss_modals(page)

            # Ensure primary YCIST profile + Carrd bio links are freshly captured
            print(f"Refreshing verified primary profile @{VERIFIED_YCIST_HANDLE}...", flush=True)
            checkpoint_data["profiles"][VERIFIED_YCIST_HANDLE] = extract_profile_info(page, VERIFIED_YCIST_HANDLE)
            for eh in sorted(ecosystem_handles):
                if eh not in checkpoint_data["profiles"]:
                    checkpoint_data["profiles"][eh] = extract_profile_info(page, eh)
            save_checkpoint(checkpoint_data)

            grid_queue: List[Tuple[str, str]] = []
            seen_queue: Set[str] = set()

            def enqueue_grid(urls: List[str], area: str) -> None:
                for u in urls:
                    sc = extract_shortcode(u)
                    if sc not in seen_queue:
                        seen_queue.add(sc)
                        grid_queue.append((u, area))

            if not args.recheck:
                for h in sorted(ycist_primary_handles):
                    print(f"Sweeping Feed, Reels, and Tagged for @{h}...", flush=True)
                    enqueue_grid(
                        scroll_and_capture_area(page, f"https://www.instagram.com/{h}/", f"ycist_feed:@{h}", posts_by_sc, checkpoint_data, max_scrolls=120),
                        f"ycist_feed:@{h}",
                    )
                    enqueue_grid(
                        scroll_and_capture_area(page, f"https://www.instagram.com/{h}/reels/", f"ycist_reels:@{h}", posts_by_sc, checkpoint_data, max_scrolls=80),
                        f"ycist_reels:@{h}",
                    )
                    enqueue_grid(
                        scroll_and_capture_area(page, f"https://www.instagram.com/{h}/tagged/", f"ycist_tagged:@{h}", posts_by_sc, checkpoint_data, max_scrolls=100),
                        f"ycist_tagged:@{h}",
                    )

                for eh in sorted(ecosystem_handles):
                    print(f"Sweeping Ecosystem thumbnails for @{eh}...", flush=True)
                    enqueue_grid(
                        scroll_and_capture_area(page, f"https://www.instagram.com/{eh}/", f"ecosystem_feed:@{eh}", posts_by_sc, checkpoint_data, max_scrolls=22, ecosystem_filter=True),
                        f"ecosystem_feed:@{eh}",
                    )

            # Hashtag searches
            hashtags_to_scan = list(DEFAULT_HASHTAGS)
            for eh in args.extra_hashtags:
                clean = eh.lstrip("#").lower()
                if clean and clean not in hashtags_to_scan:
                    hashtags_to_scan.append(clean)

            # Dynamically discover additional YCIST program hashtags from already captured posts
            for post in list(posts_by_sc.values()):
                if is_ycist_related_post(post, ycist_primary_handles):
                    for ht in post.get("hashtags", []):
                        cht = ht.lstrip("#").lower()
                        if any(k in cht for k in ("ycist", "sofyantan", "harmony", "gerakdampak", "inspiraction", "cahayainspirasi")) and cht not in hashtags_to_scan:
                            hashtags_to_scan.append(cht)

            for tag in hashtags_to_scan:
                if args.recheck and tag in checkpoint_data.get("hashtag_scans", {}) and tag not in [t.lstrip("#").lower() for t in args.extra_hashtags]:
                    continue
                tag_url = f"https://www.instagram.com/explore/tags/{tag}/"
                print(f"Sweeping Hashtag #{tag}...", flush=True)
                tag_urls = scroll_and_capture_area(page, tag_url, f"hashtag:#{tag}", posts_by_sc, checkpoint_data, max_scrolls=20)
                checkpoint_data["hashtag_scans"][tag] = tag_urls
                enqueue_grid(tag_urls, f"hashtag:#{tag}")
                save_checkpoint(checkpoint_data)

            # DOM fallback ONLY for grid items missing from passive API capture (or missing caption/date)
            gap_items: List[Tuple[str, str]] = []
            for post_url, area in grid_queue:
                sc = extract_shortcode(post_url)
                existing = posts_by_sc.get(sc)
                if not existing or (not existing.get("caption") and not existing.get("date")):
                    gap_items.append((post_url, area))

            # Prioritize ycist_tagged and ycist_feed gaps first; cap DOM visits to avoid rate-limit
            gap_items.sort(key=lambda x: (0 if "ycist_tagged" in x[1] else (1 if "ycist_feed" in x[1] else 2)))
            print(f"Passive capture got {len(posts_by_sc)} posts; DOM fallback gaps to visit: {len(gap_items)}", flush=True)
            visited = 0
            for post_url, area in gap_items[:120]:
                sc = extract_shortcode(post_url)
                try:
                    detail = extract_post_details_dom(page, post_url, area)
                    posts_by_sc[sc] = detail
                    visited += 1
                    if visited % 15 == 0:
                        save_checkpoint(checkpoint_data)
                        print(f"  [DOM fallback {visited}/{min(len(gap_items), 120)}] saved checkpoint", flush=True)
                except Exception as exc:
                    print(f"  [IG DOM error] {post_url}: {exc}", flush=True)

            save_checkpoint(checkpoint_data)
        finally:
            context.close()

    # Filter relevant posts & download poster/flyer images cleanly outside browser context
    all_posts = list(posts_by_sc.values())
    relevant_posts: List[Dict[str, Any]] = []
    for p in all_posts:
        area = p.get("source_area", "")
        rel = area.startswith("ycist_") or is_ycist_related_post(p, ycist_primary_handles)
        p["is_ycist_relevant"] = rel
        if rel:
            download_posters_for_post(p)
            relevant_posts.append(p)

    save_checkpoint(checkpoint_data)

    date_prefix = datetime.now().strftime("%Y-%m-%d")
    out_file = IG_DIR / f"{date_prefix}_instagram_full.json"
    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "summary": {
            "primary_handle": VERIFIED_YCIST_HANDLE,
            "profiles_inspected": len(checkpoint_data["profiles"]),
            "total_posts_extracted": len(all_posts),
            "ycist_relevant_posts": len(relevant_posts),
            "collab_posts_count": sum(1 for p in relevant_posts if p.get("is_collab")),
            "tagged_posts_count": sum(1 for p in relevant_posts if "tagged" in p.get("source_area", "")),
            "posters_downloaded_count": sum(len(p.get("downloaded_images", [])) for p in relevant_posts),
            "hashtags_scanned": list(checkpoint_data["hashtag_scans"].keys()),
        },
        "profiles": checkpoint_data["profiles"],
        "hashtag_scans": checkpoint_data["hashtag_scans"],
        "posts": relevant_posts,
    }
    out_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    rel_out = str(out_file.relative_to(ROOT)).replace("\\", "/")
    update_stage(
        "stage_3",
        "IN_PROGRESS",
        outputs=[rel_out],
        metrics={
            "ig_posts_extracted": len(all_posts),
            "ig_relevant_posts": len(relevant_posts),
            "ig_collab_posts": payload["summary"]["collab_posts_count"],
            "ig_tagged_posts": payload["summary"]["tagged_posts_count"],
            "ig_posters_downloaded": payload["summary"]["posters_downloaded_count"],
        },
        notes=f"Stage 3A Instagram complete: {len(relevant_posts)} relevant posts, {payload['summary']['collab_posts_count']} collabs.",
    )
    print(f"STAGE_3A_DONE: {out_file} ({len(relevant_posts)} relevant posts, {payload['summary']['posters_downloaded_count']} poster imgs)", flush=True)


if __name__ == "__main__":
    main()
