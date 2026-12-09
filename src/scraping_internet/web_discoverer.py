"""Stage 2A: Hybrid Multi-Query, Portal Search & Snowball Web Discovery for YCIST."""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse

import httpx
import trafilatura
from bs4 import BeautifulSoup
from ddgs import DDGS
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.processing.state_manager import update_stage

WEB_SCRAPE_DIR = ROOT / "Informasi" / "antigravity" / "web_scrape"
CHECKPOINT_FILE = WEB_SCRAPE_DIR / "web_discovery_checkpoint.json"
STATS_FILE = WEB_SCRAPE_DIR / "web_discovery_stats.json"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:132.0) Gecko/20100101 Firefox/132.0",
]

# High-yield DDGS supplement queries (fast timeout=6)
DDGS_SUPPLEMENT_QUERIES: List[str] = [
    "Yayasan Cahaya Inspirasi Sofyan Tan",
    "YCIST Medan",
    "Harmony Cards Sofyan Tan",
    "Gerak Dampak Academy Medan",
    "InspirAction Satya Terra Bhinneka",
    "Beasiswa Sofyan Tan",
    "Sofyan Tan Scholarship",
    "Menemukan Diri Menggerakkan Negeri Indika Foundation",
]

# Direct site-search templates on Sumut & national portals discovered in seed pass
PORTAL_SEARCH_DOMAINS: List[Tuple[str, str]] = [
    ("https://waspada.id/?s={q}", "waspada.id"),
    ("https://waspadaaceh.com/?s={q}", "waspadaaceh.com"),
    ("https://rmolsumut.id/?s={q}", "rmolsumut.id"),
    ("https://www.lensamedan.co.id/?s={q}", "lensamedan.co.id"),
    ("https://prosumut.com/?s={q}", "prosumut.com"),
    ("https://armadaberita.com/?s={q}", "armadaberita.com"),
    ("https://kitakininews.co.id/?s={q}", "kitakininews.co.id"),
    ("https://seputarsumut.com/?s={q}", "seputarsumut.com"),
    ("https://sumutcyber.com/?s={q}", "sumutcyber.com"),
    ("https://www.gesuri.id/search?q={q}", "gesuri.id"),
    ("https://satyaterrabhinneka.ac.id/?s={q}", "satyaterrabhinneka.ac.id"),
    ("https://indikafoundation.org/?s={q}", "indikafoundation.org"),
    ("https://greenberita.com/?s={q}", "greenberita.com"),
    ("https://www.kuliahan.com/?s={q}", "kuliahan.com"),
    ("https://analisadaily.com/?s={q}", "analisadaily.com"),
    ("https://mistar.id/?s={q}", "mistar.id"),
]

PORTAL_SEARCH_TERMS = [
    "Cahaya Inspirasi Sofyan Tan",
    "YCIST",
    "Harmony Cards",
    "Harmony Talk",
    "InspirAction",
    "Gerak Dampak Academy",
]

INDONESIAN_MONTHS = {
    "januari": "01", "jan": "01", "februari": "02", "feb": "02",
    "maret": "03", "mar": "03", "april": "04", "apr": "04",
    "mei": "05", "may": "05", "juni": "06", "jun": "06",
    "juli": "07", "jul": "07", "agustus": "08", "agu": "08", "ags": "08", "aug": "08",
    "september": "09", "sep": "09", "sept": "09",
    "oktober": "10", "okt": "10", "oct": "10",
    "november": "11", "nov": "11", "desember": "12", "des": "12", "dec": "12",
}

SHARE_DOMAINS = (
    "twitter.com", "x.com", "t.me", "telegram.me", "addtoany.com",
    "pinterest.com", "api.whatsapp.com", "wa.me", "orion.mncportal.id",
)

SOCIAL_DOMAINS = (
    "instagram.com", "facebook.com", "fb.com", "youtube.com",
    "youtu.be", "linkedin.com", "linktr.ee", "tiktok.com",
)

ORG_PREFIX_PATTERN = re.compile(
    r"\b("
    r"(?:Universitas|Institut|Sekolah Tinggi|Politeknik|Akademi|Yayasan|Perguruan|SMA|SMK|SMP|SD|Madrasah|"
    r"Kementerian|Kemenpora|Kemdikbud|Kemendikbudristek|Dinas|Pemerintah|Pemko|Pemprov|DPR RI|Komisi X|BRIN|PSSI|PERBASI|KONI|"
    r"Komunitas|Lembaga|Forum|Aliansi|Jaringan|Gerakan|Perhimpunan|Asosiasi|Ikatan|PT|CV|Bank|"
    r"Sustainability Living Lab|Indika Foundation|RISE|Media|Harian|Portal)\s+"
    r"[A-Z][A-Za-z0-9&.,'\-]+(?:\s+[A-Z0-9][A-Za-z0-9&.,'\-]+){0,6}"
    r")\b"
)

SOCIAL_HANDLE_PATTERN = re.compile(r"(?:^|[\s(])(@[A-Za-z0-9_.]{3,40})")

ANTI_BOT_MARKERS = (
    "cf-browser-verification", "challenge-platform", "just a moment...",
    "attention required! | cloudflare", "verify you are human",
    "g-recaptcha", "hcaptcha", "turnstile",
)


def normalize_url(url: str) -> str:
    if not url:
        return ""
    url = url.strip()
    parsed = urlparse(url)
    if not parsed.scheme:
        return ""
    query_dict = parse_qs(parsed.query, keep_blank_values=False)
    filtered = {
        k: v
        for k, v in query_dict.items()
        if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid", "mc_cid", "mc_eid"}
    }
    query_str = "&".join(f"{k}={v[0]}" for k, v in sorted(filtered.items())) if filtered else ""
    path = parsed.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}" + (f"?{query_str}" if query_str else "")


def is_pdf_url(url: str, content_type: str = "") -> bool:
    return "application/pdf" in content_type.lower() or urlparse(url.lower()).path.endswith(".pdf")


def is_binary_asset_url(url: str) -> bool:
    path = urlparse(url.lower()).path
    return any(path.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".mp4", ".mp3", ".zip", ".rar", ".docx", ".xlsx"))


def resolve_redirect_url(client: httpx.Client, url: str) -> str:
    if "vertexaisearch.cloud.google.com" not in url and "goo.gl" not in url and "bit.ly" not in url:
        return url
    for attempt in range(3):
        try:
            resp = client.get(url, follow_redirects=True, timeout=18.0)
            return str(resp.url)
        except Exception:
            time.sleep(1.0 * (attempt + 1))
    return url


def parse_indonesian_date(text: str) -> Optional[str]:
    if not text:
        return None
    m_iso = re.search(r"\b(20\d{2}|19\d{2})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b", text)
    if m_iso:
        return m_iso.group(0)
    m_id = re.search(
        r"\b(\d{1,2})\s+(" + "|".join(INDONESIAN_MONTHS.keys()) + r")\s+(20\d{2}|19\d{2})\b",
        text,
        flags=re.IGNORECASE,
    )
    if m_id:
        return f"{m_id.group(3)}-{INDONESIAN_MONTHS[m_id.group(2).lower()]}-{int(m_id.group(1)):02d}"
    m_my = re.search(
        r"\b(" + "|".join(INDONESIAN_MONTHS.keys()) + r")\s+(20\d{2}|19\d{2})\b",
        text,
        flags=re.IGNORECASE,
    )
    if m_my:
        return f"{m_my.group(2)}-{INDONESIAN_MONTHS[m_my.group(1).lower()]}"
    return None


def extract_publish_date(soup: BeautifulSoup, meta_date: Optional[str], text: str) -> Optional[str]:
    if meta_date:
        parsed = parse_indonesian_date(str(meta_date))
        if parsed:
            return parsed
        if re.match(r"^(20\d{2}|19\d{2})", str(meta_date)):
            return str(meta_date)[:10]
    for tag, attrs in [
        ("meta", {"property": "article:published_time"}),
        ("meta", {"property": "og:updated_time"}),
        ("meta", {"name": "publish_date"}),
        ("meta", {"name": "pubdate"}),
        ("meta", {"name": "date"}),
        ("meta", {"itemprop": "datePublished"}),
    ]:
        el = soup.find(tag, attrs=attrs)
        if el and el.get("content"):
            parsed = parse_indonesian_date(el["content"])
            if parsed:
                return parsed
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or ""
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', raw)
        if m:
            parsed = parse_indonesian_date(m.group(1))
            if parsed:
                return parsed
    time_el = soup.find("time")
    if time_el:
        cand = time_el.get("datetime") or time_el.get_text(" ", strip=True)
        parsed = parse_indonesian_date(cand)
        if parsed:
            return parsed
    return parse_indonesian_date(text[:800])


def detect_anti_bot(html: str, status_code: int) -> bool:
    if status_code in (403, 429, 503):
        lower = html.lower()
        if any(m in lower for m in ANTI_BOT_MARKERS):
            return True
    lower = html[:8000].lower()
    return any(m in lower for m in ANTI_BOT_MARKERS)


def is_ycist_relevant(title: str, text: str, url: str) -> Tuple[bool, List[str]]:
    combined = f"{title}\n{text}\n{url}".lower()
    reasons: List[str] = []
    if "yayasan cahaya inspirasi sofyan tan" in combined:
        reasons.append("exact_full_name")
    if "cahaya inspirasi sofyan tan" in combined:
        reasons.append("cahaya_inspirasi_sofyan_tan")
    if "sofyan tan scholarship" in combined or "beasiswa sofyan tan" in combined:
        reasons.append("sofyan_tan_scholarship")
    if re.search(r"\bycist\b", combined):
        indo_context = any(
            kw in combined
            for kw in (
                "sofyan tan", "medan", "sumatera utara", "sumut", "sultan iskandar muda",
                "satya terra bhinneka", "indika foundation", "harmony cards", "harmony talk",
                "gerak dampak", "inspiraction", "beasiswa", "yayasan cahaya inspirasi",
                "kebhinekaan", "toleransi", "davin harjatanaya",
            )
        )
        if indo_context:
            reasons.append("ycist_with_indo_context")
    if "harmony cards" in combined and ("sofyan tan" in combined or "medan" in combined or "indika" in combined):
        reasons.append("harmony_cards_context")
    if "harmony talk" in combined and ("sofyan tan" in combined or "sultan iskandar muda" in combined or "medan" in combined):
        reasons.append("harmony_talk_context")
    if "inspiraction" in combined and ("satya terra bhinneka" in combined or "sofyan tan" in combined):
        reasons.append("inspiraction_ustb_context")
    if "gerak dampak academy" in combined and ("sofyan tan" in combined or "medan" in combined or "sumut" in combined or "sumatera utara" in combined):
        reasons.append("gda_sumut_context")
    if "basketball 3x3" in combined and "sofyan tan" in combined:
        reasons.append("basketball_3x3_sofyan_tan")
    return (len(reasons) > 0), reasons


def extract_entities_and_links(base_url: str, soup: BeautifulSoup, text: str) -> Dict[str, Any]:
    outbound_links: List[str] = []
    same_domain_article_links: List[str] = []
    pdf_links: List[str] = []
    social_links: List[str] = []
    candidate_images: List[str] = []
    base_netloc = urlparse(base_url).netloc.lower()

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "javascript:", "tel:")):
            continue
        abs_url = urljoin(base_url, href)
        parsed = urlparse(abs_url)
        if parsed.scheme not in ("http", "https"):
            continue
        norm = normalize_url(abs_url)
        if not norm:
            continue
        if is_pdf_url(norm):
            if norm not in pdf_links:
                pdf_links.append(norm)
        elif any(sd in parsed.netloc.lower() for sd in SHARE_DOMAINS):
            continue
        elif any(sd in parsed.netloc.lower() for sd in SOCIAL_DOMAINS):
            if norm not in social_links:
                social_links.append(norm)
        elif parsed.netloc.lower() == base_netloc:
            link_txt = a.get_text(" ", strip=True).lower()
            if any(k in norm.lower() or k in link_txt for k in ("ycist", "cahaya-inspirasi", "sofyan-tan", "harmony", "inspiraction", "gerak-dampak", "beasiswa", "basketball")):
                if norm not in same_domain_article_links:
                    same_domain_article_links.append(norm)
        else:
            if norm not in outbound_links:
                outbound_links.append(norm)

    og_img = soup.find("meta", attrs={"property": "og:image"})
    if og_img and og_img.get("content"):
        candidate_images.append(urljoin(base_url, og_img["content"].strip()))
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
        if not src or src.startswith("data:"):
            continue
        abs_img = urljoin(base_url, src.strip())
        low = abs_img.lower()
        if any(skip in low for skip in ("avatar", "icon", "favicon", "1x1", "pixel", "ads")):
            continue
        if abs_img not in candidate_images:
            candidate_images.append(abs_img)

    orgs = sorted(set(m.group(1).strip(" .,;:") for m in ORG_PREFIX_PATTERN.finditer(text)))
    handles = sorted(set(m.group(1).strip(" .,;:") for m in SOCIAL_HANDLE_PATTERN.finditer(text)))

    return {
        "outbound_links": outbound_links[:80],
        "same_domain_related_links": same_domain_article_links[:25],
        "pdf_links": pdf_links[:40],
        "social_links": social_links[:40],
        "candidate_poster_images": candidate_images[:20],
        "candidate_organizations": orgs[:60],
        "mentioned_handles": handles[:40],
    }


def check_wayback(client: httpx.Client, url: str) -> Optional[str]:
    try:
        r = client.get("https://archive.org/wayback/available", params={"url": url}, timeout=12.0)
        if r.status_code == 200:
            snap = r.json().get("archived_snapshots", {}).get("closest", {})
            if snap.get("available") and snap.get("url"):
                return snap["url"]
    except Exception:
        pass
    return None


def parse_html_content(url: str, html: str) -> Dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")
    extracted = trafilatura.bare_extraction(html, url=url, include_links=False, include_tables=True)
    title = ""
    text = ""
    meta_date = None
    author = None
    sitename = None

    if extracted:
        title = extracted.title or ""
        text = extracted.text or ""
        meta_date = extracted.date
        author = extracted.author
        sitename = extracted.sitename

    if not title and soup.title:
        title = soup.title.get_text(" ", strip=True)

    if len(text.strip()) < 200:
        paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all(["p", "article", "li", "h1", "h2", "h3"])]
        fallback_text = "\n".join(p for p in paragraphs if len(p) > 20)
        if len(fallback_text) > len(text):
            text = fallback_text

    publish_date = extract_publish_date(soup, meta_date, text)
    entities = extract_entities_and_links(url, soup, text)
    return {
        "title": title.strip(),
        "publish_date": publish_date,
        "author": author,
        "sitename": sitename,
        "full_text": text.strip(),
        **entities,
    }


def fetch_with_playwright(url: str) -> Tuple[Optional[str], Optional[str]]:
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(user_agent=USER_AGENTS[0], viewport={"width": 1366, "height": 900})
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=28000)
            try:
                page.wait_for_load_state("networkidle", timeout=6000)
            except Exception:
                pass
            html = page.content()
            final_url = page.url
            context.close()
            browser.close()
            return html, final_url
    except Exception as exc:
        return None, str(exc)


def fetch_and_extract_url(client: httpx.Client, url: str, source_queries: List[str]) -> Dict[str, Any]:
    domain = urlparse(url).netloc.lower()
    record: Dict[str, Any] = {
        "url": url,
        "canonical_url": url,
        "domain": domain,
        "source_queries": source_queries,
        "fetch_status": "PENDING",
        "fetch_method": None,
        "http_status": None,
        "used_wayback": False,
        "wayback_url": None,
        "is_pdf": False,
        "is_ycist_relevant": False,
        "relevance_reasons": [],
        "title": "",
        "publish_date": None,
        "author": None,
        "sitename": None,
        "full_text": "",
        "outbound_links": [],
        "same_domain_related_links": [],
        "pdf_links": [],
        "social_links": [],
        "candidate_poster_images": [],
        "candidate_organizations": [],
        "mentioned_handles": [],
        "error": None,
    }

    if is_binary_asset_url(url):
        record["fetch_status"] = "SKIPPED_BINARY"
        return record
    if is_pdf_url(url):
        record["is_pdf"] = True
        record["fetch_status"] = "PDF_LINK_DETECTED"
        record["pdf_links"] = [url]
        record["is_ycist_relevant"] = True
        record["relevance_reasons"] = ["direct_pdf_url"]
        return record

    html = ""
    status_code = 0
    final_url = url
    last_err = None

    for attempt in range(2):
        try:
            headers = {"User-Agent": random.choice(USER_AGENTS), "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8"}
            resp = client.get(url, headers=headers, follow_redirects=True, timeout=20.0)
            status_code = resp.status_code
            final_url = str(resp.url)
            ctype = resp.headers.get("content-type", "")
            if is_pdf_url(final_url, ctype):
                record["is_pdf"] = True
                record["canonical_url"] = final_url
                record["fetch_status"] = "PDF_LINK_DETECTED"
                record["pdf_links"] = [final_url]
                record["is_ycist_relevant"] = True
                record["relevance_reasons"] = ["resolved_pdf_url"]
                return record
            html = resp.text
            if status_code < 400 and not detect_anti_bot(html, status_code):
                record["fetch_method"] = "httpx"
                break
            last_err = f"HTTP {status_code}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(1.0 + attempt)

    record["http_status"] = status_code
    record["canonical_url"] = final_url
    record["domain"] = urlparse(final_url).netloc.lower()

    parsed_data: Dict[str, Any] = {}
    if html and status_code < 400 and not detect_anti_bot(html, status_code):
        parsed_data = parse_html_content(final_url, html)

    if (not parsed_data or len(parsed_data.get("full_text", "")) < 220) and not detect_anti_bot(html, status_code) and status_code in (0, 200):
        pw_html, _ = fetch_with_playwright(final_url)
        if pw_html and not detect_anti_bot(pw_html, 200):
            pw_parsed = parse_html_content(final_url, pw_html)
            if len(pw_parsed.get("full_text", "")) > len(parsed_data.get("full_text", "")):
                parsed_data = pw_parsed
                record["fetch_method"] = "playwright_headless"

    if not parsed_data or len(parsed_data.get("full_text", "")) < 150 or detect_anti_bot(html, status_code) or status_code >= 400:
        wb_url = check_wayback(client, url)
        if wb_url:
            try:
                wb_resp = client.get(wb_url, follow_redirects=True, timeout=20.0)
                if wb_resp.status_code == 200:
                    wb_parsed = parse_html_content(final_url, wb_resp.text)
                    if len(wb_parsed.get("full_text", "")) > len(parsed_data.get("full_text", "")):
                        parsed_data = wb_parsed
                        record["used_wayback"] = True
                        record["wayback_url"] = wb_url
                        record["fetch_method"] = "wayback_archive"
            except Exception as exc:
                last_err = f"{last_err}; wayback_err={exc}"

    if parsed_data and parsed_data.get("full_text"):
        record.update(parsed_data)
        record["fetch_status"] = "SUCCESS"
        rel, reasons = is_ycist_relevant(record["title"], record["full_text"], record["canonical_url"])
        record["is_ycist_relevant"] = rel
        record["relevance_reasons"] = reasons
    else:
        record["fetch_status"] = "BLOCKED" if detect_anti_bot(html, status_code) else "FAILED"
        record["error"] = last_err or f"Insufficient content (status={status_code})"

    return record


def portal_internal_search(client: httpx.Client) -> Dict[str, Set[str]]:
    """Query Indonesian local & partner WordPress/portal search pages directly."""
    discovered: Dict[str, Set[str]] = {}
    for tmpl, domain in PORTAL_SEARCH_DOMAINS:
        for term in PORTAL_SEARCH_TERMS[:3]:
            search_url = tmpl.format(q=quote_plus(term))
            try:
                r = client.get(search_url, headers={"User-Agent": USER_AGENTS[0]}, follow_redirects=True, timeout=12.0)
                if r.status_code != 200:
                    continue
                soup = BeautifulSoup(r.text, "lxml")
                count = 0
                for a in soup.find_all("a", href=True):
                    abs_u = urljoin(str(r.url), a["href"].strip())
                    parsed = urlparse(abs_u)
                    if domain not in parsed.netloc.lower():
                        continue
                    path = parsed.path.lower()
                    if any(skip in path for skip in ("/tag/", "/category/", "/author/", "/page/", "/wp-content/")):
                        continue
                    if path in ("/", ""):
                        continue
                    txt = a.get_text(" ", strip=True).lower()
                    if any(k in txt or k in path for k in ("ycist", "cahaya", "sofyan", "harmony", "inspiraction", "dampak", "beasiswa", "basket")):
                        norm = normalize_url(abs_u)
                        if norm:
                            discovered.setdefault(norm, set()).add(f"portal_search:{domain}:{term}")
                            count += 1
                if count > 0:
                    print(f"  [portal] {domain} ({term}) -> {count} candidate links", flush=True)
            except Exception:
                pass
    return discovered


def ddgs_supplement(queries: List[str]) -> Dict[str, Set[str]]:
    discovered: Dict[str, Set[str]] = {}
    ddgs = DDGS(timeout=6)
    for q in queries:
        try:
            for item in ddgs.text(q, region="id-id", max_results=15):
                href = item.get("href") or ""
                if href:
                    discovered.setdefault(href, set()).add(f"ddgs:{q}")
        except Exception:
            pass
    return discovered


def save_checkpoint(records_by_url: Dict[str, Dict[str, Any]]) -> None:
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with CHECKPOINT_FILE.open("w", encoding="utf-8") as f:
        json.dump(list(records_by_url.values()), f, indent=2, ensure_ascii=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    WEB_SCRAPE_DIR.mkdir(parents=True, exist_ok=True)
    update_stage("stage_2", "IN_PROGRESS", notes="Running Stage 2A hybrid seed + portal + snowball web discovery.")

    records_by_url: Dict[str, Dict[str, Any]] = {}
    if args.resume and CHECKPOINT_FILE.exists():
        for item in json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8")):
            k = normalize_url(item.get("canonical_url") or item.get("url", ""))
            if k:
                records_by_url[k] = item

    raw_queue: Dict[str, Set[str]] = {}
    seed_files = sorted(WEB_SCRAPE_DIR.glob("seed_urls*.json"))
    for sf in seed_files:
        data = json.loads(sf.read_text(encoding="utf-8"))
        for entry in data.get("entries", []):
            u = entry.get("url", "")
            q = entry.get("query", sf.stem)
            if u:
                raw_queue.setdefault(u, set()).add(f"search_web:{q}")
    print(f"Loaded {len(raw_queue)} unique raw seed URLs from {len(seed_files)} seed files.", flush=True)

    print("Running fast DDGS supplement...", flush=True)
    for u, qs in ddgs_supplement(DDGS_SUPPLEMENT_QUERIES).items():
        raw_queue.setdefault(u, set()).update(qs)

    canonical_queue: Dict[str, Set[str]] = {}
    with httpx.Client(headers={"User-Agent": USER_AGENTS[0]}, verify=True) as client:
        print(f"Resolving redirects for {len(raw_queue)} raw URLs...", flush=True)
        for idx, (raw_u, qs) in enumerate(raw_queue.items(), start=1):
            resolved = resolve_redirect_url(client, raw_u)
            norm = normalize_url(resolved)
            if norm:
                canonical_queue.setdefault(norm, set()).update(qs)
            if idx % 20 == 0:
                print(f"  resolved {idx}/{len(raw_queue)} -> {len(canonical_queue)} unique canonical URLs", flush=True)

        print("Running direct Indonesian portal internal searches...", flush=True)
        for u, qs in portal_internal_search(client).items():
            canonical_queue.setdefault(u, set()).update(qs)

        print(f"Round 1 crawling {len(canonical_queue)} unique URLs...", flush=True)
        processed = 0
        for norm_url, qs in sorted(canonical_queue.items()):
            if norm_url in records_by_url:
                existing_qs = set(records_by_url[norm_url].get("source_queries", []))
                records_by_url[norm_url]["source_queries"] = sorted(existing_qs | qs)
                continue
            rec = fetch_and_extract_url(client, norm_url, sorted(qs))
            records_by_url[norm_url] = rec
            processed += 1
            tag = "REL" if rec["is_ycist_relevant"] else rec["fetch_status"]
            print(f"  [{processed}/{len(canonical_queue)}] {tag} | {norm_url[:85]}", flush=True)
            if processed % 15 == 0:
                save_checkpoint(records_by_url)

        save_checkpoint(records_by_url)

        # Round 2 Snowball: follow relevant same-domain links + relevant outbound non-social links discovered in Round 1
        r2_queue: Dict[str, Set[str]] = {}
        for rec in records_by_url.values():
            if not rec.get("is_ycist_relevant"):
                continue
            for rel_u in rec.get("same_domain_related_links", []):
                norm = normalize_url(rel_u)
                if norm and norm not in records_by_url:
                    r2_queue.setdefault(norm, set()).add(f"snowball_related_from:{rec['domain']}")
            for out_u in rec.get("outbound_links", []):
                low = out_u.lower()
                if any(sd in urlparse(low).netloc for sd in SHARE_DOMAINS):
                    continue
                if any(k in low for k in ("ycist", "cahaya-inspirasi", "sofyan-tan", "harmony", "inspiraction", "gerak-dampak", "indikafoundation.org", "satyaterrabhinneka.ac.id")):
                    norm = normalize_url(out_u)
                    if norm and norm not in records_by_url:
                        r2_queue.setdefault(norm, set()).add(f"snowball_outbound_from:{rec['domain']}")

        print(f"Round 2 Snowball crawling {len(r2_queue)} newly discovered related links...", flush=True)
        r2_done = 0
        for norm_url, qs in sorted(r2_queue.items()):
            rec = fetch_and_extract_url(client, norm_url, sorted(qs))
            records_by_url[norm_url] = rec
            r2_done += 1
            tag = "REL" if rec["is_ycist_relevant"] else rec["fetch_status"]
            print(f"  [R2 {r2_done}/{len(r2_queue)}] {tag} | {norm_url[:85]}", flush=True)
            if r2_done % 15 == 0:
                save_checkpoint(records_by_url)

    save_checkpoint(records_by_url)

    all_records = list(records_by_url.values())
    relevant_records = [r for r in all_records if r.get("is_ycist_relevant")]
    failed_records = [r for r in all_records if r.get("fetch_status") in ("FAILED", "BLOCKED")]
    all_pdf_links = sorted({p for r in relevant_records for p in r.get("pdf_links", [])})
    all_social_links = sorted({s for r in relevant_records for s in r.get("social_links", [])})

    date_prefix = datetime.now().strftime("%Y-%m-%d")
    out_file = WEB_SCRAPE_DIR / f"{date_prefix}_web_discovery.json"
    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "summary": {
            "seed_files_count": len(seed_files),
            "ddgs_supplement_queries_count": len(DDGS_SUPPLEMENT_QUERIES),
            "portal_search_domains_count": len(PORTAL_SEARCH_DOMAINS),
            "total_unique_urls_crawled": len(all_records),
            "relevant_records_count": len(relevant_records),
            "failed_or_blocked_count": len(failed_records),
            "discovered_pdf_links_count": len(all_pdf_links),
            "discovered_social_links_count": len(all_social_links),
        },
        "discovered_pdf_links": all_pdf_links,
        "discovered_social_links": all_social_links,
        "records": all_records,
    }
    out_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    stats_payload = {
        "generated_at": payload["generated_at"],
        "summary": payload["summary"],
        "failed_or_blocked_urls": [
            {"url": r["url"], "status": r["fetch_status"], "http_status": r["http_status"], "error": r["error"]}
            for r in failed_records
        ],
    }
    STATS_FILE.write_text(json.dumps(stats_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    rel_out = str(out_file.relative_to(ROOT)).replace("\\", "/")
    update_stage(
        "stage_2",
        "IN_PROGRESS",
        outputs=[rel_out, "Informasi/antigravity/web_scrape/web_discovery_stats.json"],
        metrics={
            "web_urls_crawled": len(all_records),
            "web_relevant_articles": len(relevant_records),
            "web_failed_or_blocked": len(failed_records),
            "discovered_pdf_links": len(all_pdf_links),
            "discovered_social_links": len(all_social_links),
        },
        notes=f"Stage 2A complete: {len(relevant_records)} relevant pages out of {len(all_records)} crawled.",
    )
    print(f"STAGE_2A_DONE: {out_file} ({len(relevant_records)} relevant / {len(all_records)} total)", flush=True)


if __name__ == "__main__":
    main()
