"""Stage 4: Deep Partner Profiler (Official Websites, About/Visi-Misi/Motto/Values, Secondary Sources)."""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse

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
CANDIDATES_FILE = WEB_SCRAPE_DIR / "curated_partner_candidates.json"
CHECKPOINT_FILE = WEB_SCRAPE_DIR / "partner_profiler_checkpoint.json"

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

ABOUT_PATHS = [
    "",
    "/about",
    "/about-us",
    "/tentang",
    "/tentang-kami",
    "/profil",
    "/profile",
    "/visi-misi",
    "/vision-mission",
    "/values",
    "/nilai",
    "/nilai-kami",
    "/sejarah",
]

VALUE_KEYWORDS = {
    "Kebhinekaan & Pluralisme": ("kebhinekaan", "kebhinnekaan", "keberagaman", "bhinneka", "pluralisme", "multikultural", "pembauran", "keberagaman"),
    "Perdamaian & Toleransi": ("toleransi", "perdamaian", "damai", "peace", "kerukunan", "harmoni", "anti-kekerasan", "inklusif", "inklusivitas", "kesetaraan"),
    "Pendidikan & Beasiswa": ("pendidikan", "beasiswa", "literasi", "pembelajaran", "sekolah", "kampus", "akademik", "scholarship", "cerdas", "tridharma"),
    "Lingkungan & Keberlanjutan": ("lingkungan", "iklim", "climate", "keberlanjutan", "sustainability", "hijau", "ekologi", "sdgs"),
    "Kepemudaan & Kepemimpinan": ("pemuda", "kepemudaan", "generasi muda", "kepemimpinan", "leadership", "youth", "agen perubahan", "agent of change"),
    "Kesehatan & Olahraga": ("kesehatan", "olahraga", "bugar", "kebugaran", "sport", "basket", "stunting", "gizi"),
    "Pemberdayaan Sosial & Ekonomi": ("sosial", "kemanusiaan", "pemberdayaan", "ekonomi", "masyarakat", "gotong royong", "filantropi", "donasi", "kemiskinan"),
    "Inovasi & Kewirausahaan": ("inovasi", "riset", "kewirausahaan", "entrepreneurship", "teknologi", "kreatif"),
    "Media & Informasi Publik": ("jurnalistik", "media", "informasi", "berita", "publikasi", "transparansi", "edukasi publik"),
}


def find_official_site_and_profiles(partner_name: str, hints: Dict[str, Any]) -> Dict[str, Any]:
    candidate_urls: List[str] = []
    if hints.get("website_resmi") and hints["website_resmi"] != "TIDAK_TERCANTUM":
        candidate_urls.append(hints["website_resmi"])
    for pre_u in hints.get("candidate_urls", []):
        if pre_u and pre_u not in candidate_urls:
            candidate_urls.append(pre_u)

    queries = [
        f'"{partner_name}" profil tentang kami visi misi',
        f'"{partner_name}" official website',
        f'"{partner_name}" motto semboyan nilai',
        f'"{partner_name}" site:linkedin.com OR site:instagram.com OR site:wikipedia.org',
    ]

    search_snippets: List[Dict[str, str]] = list(hints.get("search_snippets", []))
    if hints.get("search_web_summary"):
        search_snippets.append({
            "query": "agent_search_web",
            "url": hints.get("website_resmi") or "",
            "title": partner_name,
            "snippet": hints["search_web_summary"],
        })

    if not candidate_urls:
        ddgs = DDGS(timeout=5)
        for q in queries[:2]:
            try:
                for item in ddgs.text(q, region="id-id", max_results=6):
                    href = item.get("href") or ""
                    title = item.get("title") or ""
                    body = item.get("body") or ""
                    if href:
                        candidate_urls.append(href)
                        search_snippets.append({"query": q, "url": href, "title": title, "snippet": body})
            except Exception:
                pass
            time.sleep(0.3)

    # Deduplicate candidate_urls preserving order
    unique_urls: List[str] = []
    seen: Set[str] = set()
    for u in candidate_urls:
        nu = u.split("#")[0].rstrip("/")
        if nu and nu not in seen:
            seen.add(nu)
            unique_urls.append(nu)

    return {"candidate_urls": unique_urls[:18], "search_snippets": search_snippets}


def fetch_page_text(client: httpx.Client, url: str) -> Dict[str, str]:
    html = ""
    final_url = url
    try:
        r = client.get(url, follow_redirects=True, timeout=20.0)
        if r.status_code == 200 and "text/html" in r.headers.get("content-type", ""):
            html = r.text
            final_url = str(r.url)
    except Exception:
        pass

    text = ""
    title = ""
    if html:
        ext = trafilatura.bare_extraction(html, url=final_url)
        if ext:
            text = ext.text or ""
            title = ext.title or ""
        if len(text) < 150:
            soup = BeautifulSoup(html, "lxml")
            if not title and soup.title:
                title = soup.title.get_text(" ", strip=True)
            text = "\n".join(p.get_text(" ", strip=True) for p in soup.find_all(["p", "h1", "h2", "h3", "li"]) if len(p.get_text(strip=True)) > 15)

    # SPA fallback only when empty/very thin
    if len(text) < 120 and not any(s in urlparse(url).netloc.lower() for s in ("instagram.com", "facebook.com", "linkedin.com")):
        try:
            with sync_playwright() as p:
                b = p.chromium.launch(headless=True)
                ctx = b.new_context(user_agent=USER_AGENT)
                pg = ctx.new_page()
                pg.goto(url, wait_until="domcontentloaded", timeout=25000)
                pg.wait_for_timeout(2000)
                pw_html = pg.content()
                final_url = pg.url
                ctx.close()
                b.close()
            ext2 = trafilatura.bare_extraction(pw_html, url=final_url)
            if ext2 and len(ext2.text or "") > len(text):
                text = ext2.text or ""
                title = ext2.title or title
        except Exception:
            pass

    return {"url": final_url, "title": title, "text": text[:12000], "html": html[:40000]}


def pick_official_website(partner_name: str, candidate_urls: List[str]) -> Optional[str]:
    tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", partner_name) if t.lower() not in ("yayasan", "universitas", "kementerian", "pt", "komunitas", "media", "sumatera", "utara", "medan", "indonesia")]
    social_or_agg = ("instagram.com", "facebook.com", "linkedin.com", "youtube.com", "tiktok.com", "wikipedia.org", "linktr.ee", "google.com")
    for u in candidate_urls:
        netloc = urlparse(u).netloc.lower()
        if any(s in netloc for s in social_or_agg):
            continue
        if any(t in netloc for t in tokens):
            return f"{urlparse(u).scheme}://{urlparse(u).netloc}"
    for u in candidate_urls:
        netloc = urlparse(u).netloc.lower()
        if any(s in netloc for s in social_or_agg):
            continue
        if any(ext in netloc for ext in (".ac.id", ".go.id", ".or.id", ".org", ".sch.id")):
            return f"{urlparse(u).scheme}://{urlparse(u).netloc}"
    return None


def extract_sections_from_texts(pages: List[Dict[str, str]], snippets: List[Dict[str, str]]) -> Dict[str, Any]:
    combined = "\n\n".join(p["text"] for p in pages if p.get("text"))
    if not combined and snippets:
        combined = "\n".join(f"{s['title']}: {s['snippet']}" for s in snippets)

    lines = [ln.strip() for ln in combined.splitlines() if ln.strip()]

    # Extract Visi & Misi
    visi_misi_lines: List[str] = []
    for i, ln in enumerate(lines):
        low = ln.lower()
        if any(k in low for k in ("visi", "misi", "vision", "mission", "tujuan", "purpose", "tentang kami", "about us")):
            chunk = " ".join(lines[i : min(len(lines), i + 5)])
            if len(chunk) > 25 and chunk not in visi_misi_lines:
                visi_misi_lines.append(chunk)
        if len(visi_misi_lines) >= 6:
            break

    # Extract Motto / Tagline
    motto = "TIDAK_TERCANTUM"
    motto_patterns = [
        r"(?:motto|semboyan|tagline|slogan)\s*[:\-–]\s*[\"'\u201c]?([^\n\"'\u201d]{5,140})",
        r"[\"'\u201c]([A-Z][^\"'\n\u201d]{6,100})[\"'\u201d]\s*(?:\-\s*(?:motto|tagline|semboyan))",
    ]
    for pat in motto_patterns:
        m = re.search(pat, combined, flags=re.IGNORECASE)
        if m:
            motto = m.group(1).strip(" .\"'\u201c\u201d")
            break

    # Extract Values
    low_all = combined.lower()
    detected_values: List[str] = []
    for val_label, kws in VALUE_KEYWORDS.items():
        if any(kw in low_all for kw in kws):
            detected_values.append(val_label)

    # Description: top meaningful paragraphs
    desc_candidates = [ln for ln in lines if len(ln) >= 60 and not ln.lower().startswith(("cookie", "menu", "copyright", "home", "skip to"))]
    deskripsi = " ".join(desc_candidates[:4])[:900] if desc_candidates else "TIDAK_TERCANTUM"
    tujuan_visi_misi = " | ".join(visi_misi_lines)[:1200] if visi_misi_lines else "TIDAK_TERCANTUM"
    nilai_utama = ", ".join(detected_values) if detected_values else "TIDAK_TERCANTUM"

    return {
        "deskripsi_organisasi": deskripsi,
        "tujuan_visi_misi": tujuan_visi_misi,
        "motto": motto,
        "nilai_utama": nilai_utama,
        "raw_evidence_excerpt": combined[:2500],
    }


def profile_single_partner(client: httpx.Client, partner: Dict[str, Any]) -> Dict[str, Any]:
    name = partner["nama_mitra_kanonik"]
    print(f"  [Profiling] {name}...")
    found = find_official_site_and_profiles(name, partner)
    cand_urls = found["candidate_urls"]
    official_base = partner.get("website_resmi")
    if not official_base or official_base == "TIDAK_TERCANTUM":
        official_base = pick_official_website(name, cand_urls) or "TIDAK_TERCANTUM"

    urls_to_crawl: List[str] = []
    if official_base != "TIDAK_TERCANTUM":
        for suffix in ABOUT_PATHS:
            urls_to_crawl.append(official_base.rstrip("/") + suffix)
    for u in cand_urls[:6]:
        if u not in urls_to_crawl and not any(s in u.lower() for s in ("instagram.com", "facebook.com")):
            urls_to_crawl.append(u)

    crawled_pages: List[Dict[str, str]] = []
    source_urls: List[str] = []
    social_urls: Set[str] = set(partner.get("akun_sosmed_list", []))

    for u in cand_urls:
        if any(s in u.lower() for s in ("instagram.com/", "facebook.com/", "linkedin.com/", "youtube.com/")):
            social_urls.add(u)

    for u in urls_to_crawl[:12]:
        res = fetch_page_text(client, u)
        if res["text"] and len(res["text"]) >= 120:
            crawled_pages.append(res)
            if res["url"] not in source_urls:
                source_urls.append(res["url"])
            # Scan html for social links
            for m in re.finditer(r"https?://(?:www\.)?(?:instagram\.com|facebook\.com|linkedin\.com|youtube\.com)/[A-Za-z0-9_.\-/]+", res.get("html", "")):
                su = m.group(0).split('"')[0].rstrip("/")
                if "/sharer" not in su and "/intent" not in su:
                    social_urls.add(su)
        if len(crawled_pages) >= 5:
            break

    # Add search snippet URLs if crawled_pages thin
    if not source_urls:
        for sn in found["search_snippets"][:3]:
            if sn["url"] not in source_urls:
                source_urls.append(sn["url"])

    extracted = extract_sections_from_texts(crawled_pages, found["search_snippets"])
    return {
        "nama_mitra_kanonik": name,
        "alias_ditemukan": partner.get("alias_ditemukan", []),
        "kategori": partner.get("kategori", "TIDAK_TERCANTUM"),
        "website_resmi": official_base,
        "akun_sosmed": sorted(social_urls),
        "deskripsi_organisasi": extracted["deskripsi_organisasi"],
        "tujuan_visi_misi": extracted["tujuan_visi_misi"],
        "motto": extracted["motto"],
        "nilai_utama": extracted["nilai_utama"],
        "url_sumber_profil": source_urls,
        "raw_evidence_excerpt": extracted["raw_evidence_excerpt"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recheck", action="store_true", help="Only recheck partners with missing fields")
    parser.add_argument("--targets", nargs="*", default=[], help="Optional specific partner names to recheck")
    parser.add_argument("--input-file", type=str, default="", help="Optional custom partner candidates JSON path")
    parser.add_argument("--output-file", type=str, default="", help="Optional custom output JSON path")
    args = parser.parse_args()

    input_path = Path(args.input_file) if args.input_file else CANDIDATES_FILE
    if not input_path.is_absolute():
        input_path = ROOT / input_path
    if not input_path.exists():
        print(f"ERROR: {input_path} not found. Generate curated partner candidates before running Stage 4.")
        sys.exit(1)

    custom_mode = bool(args.input_file or args.output_file)
    if not args.recheck and not custom_mode:
        update_stage("stage_4", "IN_PROGRESS", notes="Running Stage 4 Deep Partner Profiler.")
    candidates_data = json.loads(input_path.read_text(encoding="utf-8"))
    candidates = candidates_data.get("partners", [])

    profiles_by_name: Dict[str, Dict[str, Any]] = {}
    if CHECKPOINT_FILE.exists() and not args.recheck and not custom_mode:
        cp = json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8"))
        for p in cp.get("profiles", []):
            profiles_by_name[p["nama_mitra_kanonik"]] = p

    with httpx.Client(headers={"User-Agent": USER_AGENT}, verify=True) as client:
        for idx, partner in enumerate(candidates, start=1):
            name = partner["nama_mitra_kanonik"]
            if args.targets and name not in args.targets:
                continue
            if not args.recheck and name in profiles_by_name:
                continue
            prof = profile_single_partner(client, partner)
            profiles_by_name[name] = prof
            if idx % 5 == 0 and not custom_mode:
                CHECKPOINT_FILE.write_text(
                    json.dumps({"profiles": list(profiles_by_name.values())}, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )

    results_list = list(profiles_by_name.values())
    if not custom_mode:
        CHECKPOINT_FILE.write_text(json.dumps({"profiles": results_list}, indent=2, ensure_ascii=False), encoding="utf-8")

    date_prefix = datetime.now().strftime("%Y-%m-%d")
    suffix = "_partner_profiles_recheck.json" if args.recheck else "_partner_profiles.json"
    out_file = Path(args.output_file) if args.output_file else (WEB_SCRAPE_DIR / f"{date_prefix}{suffix}")
    if not out_file.is_absolute():
        out_file = ROOT / out_file
    out_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "ycist_profile": candidates_data.get("ycist_profile", {}),
        "total_profiles": len(results_list),
        "profiles": results_list,
    }
    out_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    rel_out = str(out_file.relative_to(ROOT)).replace("\\", "/")
    if not args.recheck and not custom_mode:
        update_stage(
            "stage_4",
            "COMPLETED",
            outputs=[rel_out],
            metrics={"partner_profiles_crawled": len(results_list)},
            notes=f"Stage 4 completed: {len(results_list)} partner profiles gathered.",
        )
    print(f"PARTNER_PROFILER_DONE: {out_file} ({len(results_list)} profiles)")


if __name__ == "__main__":
    main()
