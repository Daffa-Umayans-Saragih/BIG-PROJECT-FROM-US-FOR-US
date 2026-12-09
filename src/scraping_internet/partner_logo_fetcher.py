"""Fetch, rasterize, validate, and manifest official logos for all 46 YCIST ecosystem partners."""

from __future__ import annotations

import base64
import io
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from PIL import Image, ImageStat
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
MASTER_JSON = ROOT / "Informasi" / "master_data" / "master_ycist.json"
LOGO_DIR = ROOT / "Informasi" / "master_data" / "laporan_akhir" / "logo_mitra"
MANIFEST_JSON = LOGO_DIR / "logo_manifest.json"
CONTACT_SHEET = Path(
    r"C:\Users\ASUS\.gemini\antigravity\brain\e12fefe7-44d2-452b-9e78-37a807f7243d\scratch\logo_contact_sheet.png"
)
BROWSER_PROFILE = ROOT / ".browser_profile"

UA_BROWSER = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
UA_WIKIMEDIA = "YCIST-Research-LogoFetcher/1.0 (https://ypsim.com; contact@ypsim.com)"

# Explicit curated Wikimedia Commons search queries (only unambiguous official emblems/logos)
WIKIMEDIA_QUERIES: Dict[str, Tuple[str, List[str]]] = {
    "MTR-003": ("Dewan Perwakilan Rakyat logo", ["dpr", "dewan_perwakilan_rakyat"]),
    "MTR-010": ("Logo Kemenpora", ["kemenpora"]),
    "MTR-012": ("Lambang MPR RI", ["mpr", "majelis_permusyawaratan_rakyat"]),
    "MTR-017": ("Tut Wuri Handayani Kemendikbud logo", ["tut_wuri", "kemendikbud", "kemdikbud"]),
    "MTR-021": ("Tut Wuri Handayani Kemendikbud logo", ["tut_wuri", "kemendikbud", "kemdikbud"]),
    "MTR-024": ("Lambang Sumatera Utara", ["sumatera_utara", "north_sumatra"]),
    "MTR-025": ("Lambang Sumatera Utara", ["sumatera_utara", "north_sumatra"]),
    "MTR-026": ("PERBASI logo", ["perbasi"]),
    "MTR-029": ("Universitas Sumatera Utara logo", ["universitas_sumatera_utara", "usu"]),
    "MTR-030": ("Universitas Negeri Medan logo", ["universitas_negeri_medan", "unimed"]),
    "MTR-031": ("Universitas Methodist Indonesia logo", ["methodist"]),
    "MTR-034": ("iNews logo", ["inews"]),
    "MTR-039": ("SMA Negeri 1 Medan", ["sma_negeri_1_medan", "sman_1_medan"]),
    "MTR-042": ("Tut Wuri Handayani Kemendikbud logo", ["tut_wuri", "kemendikbud", "kemdikbud"]),
    "MTR-044": ("Tanoto Foundation logo", ["tanoto"]),
    "MTR-045": ("Kompas Gramedia OR Harian Kompas logo", ["kompas"]),
    "MTR-046": ("Lions Clubs International logo", ["lions_clubs", "lions_club"]),
}

# Verified official Instagram handles per partner (checked in Stage C when needed or distinct sub-unit logo exists)
OFFICIAL_IG_HANDLES: Dict[str, List[str]] = {
    "MTR-001": ["mimpimovement"],
    "MTR-002": ["aequum.health.ltd"],
    "MTR-004": ["perguruansultaniskandarmuda"],
    "MTR-005": ["kclaseansociety", "kclseasociety"],
    "MTR-006": ["nusantaraif"],
    "MTR-007": ["sabangmerauke"],
    "MTR-008": ["inki.association"],
    "MTR-009": ["stbhinneka_uni"],
    "MTR-010": ["kemenpora"],
    "MTR-011": ["dutamudaindonesia", "officialdutamudasumut"],
    "MTR-012": ["mprgoid"],
    "MTR-013": ["indikafoundation"],
    "MTR-014": ["campaign.id"],
    "MTR-015": ["peacegenid"],
    "MTR-016": ["yayasandunialebihbaik"],
    "MTR-017": ["pusdatin_kemendikdasmen"],
    "MTR-018": ["rise.stbhinneka"],
    "MTR-019": ["sll.stbhinneka"],
    "MTR-021": ["kemdiktisaintek.ri"],
    "MTR-022": ["stbhinneka.healingspace"],
    "MTR-023": ["beneran.indonesia"],
    "MTR-024": ["disbudparekrafsumut"],
    "MTR-025": ["museumsumut.official"],
    "MTR-026": ["perbasi.ina"],
    "MTR-032": ["hariananalisa"],
    "MTR-034": ["inewsdotid"],
    "MTR-042": ["kemdikbud.ri"],
    "MTR-044": ["tanotofoundation"],
    "MTR-045": ["penerbitbukukompas"],
    "MTR-046": ["lcmlestari"],
}

# Sub-units sharing parent website_resmi: prefer their own dedicated IG profile logo before inheriting parent logo
PREFER_IG_FOR_SUBUNIT = {"MTR-018", "MTR-019", "MTR-022", "MTR-024", "MTR-025", "MTR-046"}

BAD_IMG_TOKENS = (
    "facebook.com", "instagram.com", "twitter", "x.com", "youtube", "whatsapp", "tiktok",
    "linkedin", "play.google", "app-store", "qr", "barcode", "avatar-default", "gravatar",
    "placeholder", "1x1", "spacer", "pixel", "spinner", "loading", "banner", "slider",
    "hero-", "bg-", "background", "berita", "artikel", "news-", "thumb-post", "elementor-placeholder",
)


def is_valid_image_obj(img: Image.Image) -> Tuple[bool, str]:
    w, h = img.size
    if w < 36 or h < 36:
        return False, f"too_small:{w}x{h}"
    if min(w, h) < 40 and max(w, h) < 120:
        return False, f"tiny_square:{w}x{h}"
    ratio = w / max(1, h)
    if ratio < 0.22 or ratio > 5.0:
        return False, f"extreme_ratio:{ratio:.2f}"
    rgb = img.convert("RGB")
    st = ImageStat.Stat(rgb)
    if max(st.stddev) < 4.5:
        return False, "blank_or_solid_color"
    if img.mode in ("RGBA", "LA"):
        alpha = img.getchannel("A")
        if alpha.getbbox() is None:
            return False, "fully_transparent"
    return True, "ok"


def trim_transparent_padding(img: Image.Image) -> Image.Image:
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    bbox = img.getbbox()
    if bbox:
        cropped = img.crop(bbox)
        if cropped.size[0] >= 24 and cropped.size[1] >= 24:
            return cropped
    return img


def process_and_save_logo(raw_bytes: bytes, content_type: str, out_path: Path, browser_page=None, url_hint: str = "") -> Tuple[bool, int, int, str]:
    """Decode PNG/JPG/WebP/ICO/SVG bytes, validate resolution/content, fit within 256x256, and save PNG."""
    ct = (content_type or "").lower()
    is_svg = ("svg" in ct) or url_hint.lower().split("?")[0].endswith(".svg") or raw_bytes.lstrip()[:100].startswith((b"<svg", b"<?xml"))

    img: Optional[Image.Image] = None
    if is_svg:
        if browser_page is None:
            return False, 0, 0, "svg_requires_browser"
        try:
            svg_b64 = base64.b64encode(raw_bytes).decode("ascii")
            browser_page.set_viewport_size({"width": 400, "height": 400})
            browser_page.set_content(
                f'<html><body style="margin:0;padding:8px;background:transparent;display:inline-flex;align-items:center;justify-content:center;">'
                f'<img id="s" src="data:image/svg+xml;base64,{svg_b64}" style="max-width:256px;max-height:256px;min-width:128px;object-fit:contain;display:block;">'
                f'</body></html>',
                wait_until="load",
            )
            browser_page.wait_for_function("() => { const i = document.getElementById('s'); return i && i.complete && i.naturalWidth > 0; }", timeout=6000)
            png_bytes = browser_page.locator("#s").screenshot(omit_background=True)
            img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        except Exception as e:
            return False, 0, 0, f"svg_render_err:{e}"
    else:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as opened:
                # For ICO, pick highest-resolution frame if multiple sizes exist
                if (opened.format or "").upper() == "ICO" and hasattr(opened, "ico"):
                    sizes = sorted(opened.ico.sizes(), key=lambda s: s[0] * s[1], reverse=True)
                    if sizes:
                        opened.size  # ensure loaded
                        best_sz = sizes[0]
                        if best_sz[0] < 48 or best_sz[1] < 48:
                            return False, best_sz[0], best_sz[1], f"ico_too_small:{best_sz}"
                img = opened.convert("RGBA")
        except Exception as e:
            return False, 0, 0, f"decode_err:{e}"

    img = trim_transparent_padding(img)
    ok, reason = is_valid_image_obj(img)
    if not ok:
        return False, img.size[0], img.size[1], reason

    w, h = img.size
    if max(w, h) > 256:
        scale = 256.0 / max(w, h)
        nw = max(1, int(round(w * scale)))
        nh = max(1, int(round(h * scale)))
        img = img.resize((nw, nh), Image.Resampling.LANCZOS)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return True, img.size[0], img.size[1], "ok"


def fetch_url_bytes(client: httpx.Client, url: str) -> Tuple[Optional[bytes], str, str]:
    if url.startswith("data:image/"):
        m = re.match(r"^data:(image/[^;]+);base64,(.+)$", url, re.S)
        if m:
            try:
                return base64.b64decode(m.group(2)), m.group(1), url
            except Exception:
                return None, "", url
        return None, "", url
    try:
        resp = client.get(url, timeout=15.0)
        if resp.status_code == 200 and resp.content:
            ct = resp.headers.get("content-type", "")
            return resp.content, ct, str(resp.url)
    except Exception:
        pass
    return None, "", url


def extract_html_logo_candidates(html: str, base_url: str, partner_name: str) -> List[Tuple[int, str]]:
    """Score & rank logo candidates from official page HTML (higher score = more likely official logo)."""
    soup = BeautifulSoup(html, "html.parser")
    candidates: List[Tuple[int, str]] = []
    seen = set()

    name_tokens = [
        t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", partner_name)
        if t.lower() not in {"yayasan", "indonesia", "medan", "sumatera", "utara", "negeri", "universitas", "provinsi", "dinas"}
    ]

    def add_cand(score: int, raw_src: str) -> None:
        if not raw_src:
            return
        raw_src = raw_src.strip()
        if raw_src.startswith("javascript:") or raw_src.startswith("#"):
            return
        full = raw_src if raw_src.startswith("data:") else urljoin(base_url, raw_src)
        low = full.lower()
        if any(tok in low for tok in BAD_IMG_TOKENS):
            return
        if full not in seen:
            seen.add(full)
            candidates.append((score, full))

    # 1. <img> inside <header>, <nav>, or logo containers
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or ""
        if not src and img.get("srcset"):
            src = img.get("srcset").split(",")[0].strip().split(" ")[0]
        if not src:
            continue
        alt = (img.get("alt") or "").lower()
        cls = " ".join(img.get("class") or []).lower()
        iid = (img.get("id") or "").lower()
        in_header = img.find_parent(["header", "nav"]) is not None
        parent_cls = " ".join(
            c for p in img.parents if p and p.attrs for c in (p.get("class") or [])
        ).lower()
        in_footer = img.find_parent("footer") is not None
        if in_footer and "logo" not in cls and "logo" not in src.lower():
            continue

        score = 0
        if in_header:
            score += 45
        if any(w in (cls + " " + iid + " " + parent_cls) for w in ("custom-logo", "site-logo", "navbar-brand", "header-logo", "brand-logo")):
            score += 55
        elif "logo" in (cls + " " + iid + " " + alt + " " + src.lower()):
            score += 38
        if any(tok in (src.lower() + " " + alt) for tok in name_tokens):
            score += 20
        parent_a = img.find_parent("a")
        if parent_a:
            href = (parent_a.get("href") or "").strip()
            if href in ("/", "./", base_url, base_url.rstrip("/")):
                score += 20
        if "partner" in parent_cls or "client" in parent_cls or "sponsor" in parent_cls or "mitra" in parent_cls:
            score -= 80
        if score >= 35:
            add_cand(score, src)

    # 2. High-res <link> icons
    for lnk in soup.find_all("link"):
        rels = " ".join(lnk.get("rel") or []).lower()
        href = lnk.get("href") or ""
        sizes = (lnk.get("sizes") or "").lower()
        if not href:
            continue
        if "apple-touch-icon" in rels:
            add_cand(65, href)
        elif "icon" in rels:
            m_sz = re.search(r"(\d+)x(\d+)", sizes)
            if m_sz and int(m_sz.group(1)) >= 64:
                add_cand(55, href)
            elif ".png" in href.lower() or ".svg" in href.lower():
                add_cand(30, href)

    # 3. og:image ONLY when URL mentions logo/icon/brand/emblem
    og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "og:image"})
    if og and og.get("content"):
        og_u = og["content"].strip()
        if any(w in og_u.lower() for w in ("logo", "brand", "emblem", "seal", "lambang", "icon")):
            add_cand(40, og_u)

    # 4. /favicon.ico as last web fallback
    parsed = urlparse(base_url)
    if parsed.scheme and parsed.netloc:
        add_cand(10, f"{parsed.scheme}://{parsed.netloc}/favicon.ico")

    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[:8]


def fetch_wikimedia_logo(client: httpx.Client, pid: str) -> Optional[Tuple[str, bytes, str]]:
    if pid not in WIKIMEDIA_QUERIES:
        return None
    query, required_tokens = WIKIMEDIA_QUERIES[pid]
    api = "https://commons.wikimedia.org/w/api.php"
    try:
        r = client.get(
            api,
            params={
                "action": "query",
                "generator": "search",
                "gsrnamespace": "6",
                "gsrsearch": query,
                "gsrlimit": "6",
                "prop": "imageinfo",
                "iiprop": "url|mime|size",
                "iiurlwidth": "256",
                "format": "json",
            },
            headers={"User-Agent": UA_WIKIMEDIA},
            timeout=15.0,
        )
        if r.status_code != 200:
            return None
        pages = (r.json().get("query") or {}).get("pages") or {}
        scored: List[Tuple[int, str, str]] = []
        for pg in pages.values():
            title = (pg.get("title") or "").lower().replace(" ", "_")
            if any(bad in title for bad in ("map", "location", "building", "gedung", "flag", "bendera", "chart", "photo", "foto", "signature")):
                continue
            ii = (pg.get("imageinfo") or [{}])[0]
            thumb = ii.get("thumburl") or ii.get("url") or ""
            if not thumb:
                continue
            sc = 0
            if any(tok in title for tok in required_tokens):
                sc += 50
            if "logo" in title or "lambang" in title or "seal" in title or "emblem" in title or "coat_of_arms" in title:
                sc += 30
            if title.endswith(".svg") or title.endswith(".png"):
                sc += 15
            if sc >= 45:
                scored.append((sc, thumb, f"https://commons.wikimedia.org/wiki/{pg.get('title', '').replace(' ', '_')}"))
        scored.sort(key=lambda x: x[0], reverse=True)
        for _, dl_url, page_url in scored[:3]:
            raw, ct, _ = fetch_url_bytes(client, dl_url)
            if raw:
                return page_url, raw, ct
    except Exception:
        return None
    return None


def fetch_instagram_profile_pic(ig_page, handles: List[str], client: httpx.Client) -> Optional[Tuple[str, bytes, str]]:
    for handle in handles:
        url = f"https://www.instagram.com/{handle}/"
        try:
            ig_page.goto(url, wait_until="domcontentloaded", timeout=20000)
            ig_page.wait_for_timeout(int(random.uniform(2200, 3600)))
            body_txt = (ig_page.inner_text("body") or "")[:300].lower()
            if "sorry, this page isn't available" in body_txt or "page not found" in body_txt:
                continue
            img_src = ig_page.evaluate("""() => {
                const imgs = Array.from(document.querySelectorAll('header img'));
                for (const img of imgs) {
                    const alt = (img.getAttribute('alt') || '').toLowerCase();
                    if (alt.includes('profile') || alt.includes('profil') || imgs.length === 1) {
                        if (img.src && img.src.startsWith('http')) return img.src;
                    }
                }
                const og = document.querySelector('meta[property="og:image"]');
                return og ? og.getAttribute('content') : null;
            }""")
            if not img_src:
                continue
            raw, ct, _ = fetch_url_bytes(client, img_src)
            if raw:
                return url, raw, ct
        except Exception:
            continue
    return None


def build_contact_sheet(manifest: Dict[str, Any], partners: List[Dict[str, Any]]) -> None:
    cols = 6
    tile_w, tile_h = 220, 210
    rows = math.ceil(len(partners) / cols)
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (244, 247, 250))

    from PIL import ImageDraw
    draw = ImageDraw.Draw(sheet)

    for idx, p in enumerate(partners):
        pid = p["partner_id"]
        r = idx // cols
        c = idx % cols
        x0, y0 = c * tile_w, r * tile_h
        draw.rectangle([x0 + 6, y0 + 6, x0 + tile_w - 6, y0 + tile_h - 6], fill=(255, 255, 255), outline=(210, 220, 235), width=2)
        entry = manifest.get(pid, {})
        lp = entry.get("logo_path")
        if lp:
            fp = LOGO_DIR / Path(lp).name
            if fp.exists():
                try:
                    with Image.open(fp) as im:
                        im_rgba = im.convert("RGBA")
                        im_rgba.thumbnail((130, 120), Image.Resampling.LANCZOS)
                        bg = Image.new("RGBA", im_rgba.size, (255, 255, 255, 255))
                        bg.paste(im_rgba, (0, 0), im_rgba)
                        px = x0 + (tile_w - bg.size[0]) // 2
                        py = y0 + 18 + (120 - bg.size[1]) // 2
                        sheet.paste(bg.convert("RGB"), (px, py))
                except Exception:
                    draw.text((x0 + 60, y0 + 70), "ERR", fill=(200, 0, 0))
            else:
                draw.text((x0 + 50, y0 + 70), "MISSING", fill=(200, 0, 0))
        else:
            draw.rectangle([x0 + 75, y0 + 40, x0 + 145, y0 + 110], fill=(30, 86, 160))
            draw.text((x0 + 88, y0 + 68), "MONO", fill=(255, 255, 255))

        src_tag = entry.get("logo_source_type") or "monogram"
        short_name = p["nama_mitra"][:24]
        draw.text((x0 + 14, y0 + 152), f"{pid} [{src_tag[:12]}]", fill=(10, 36, 99))
        draw.text((x0 + 14, y0 + 170), short_name, fill=(51, 65, 85))

    CONTACT_SHEET.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(CONTACT_SHEET, format="PNG")
    print(f"CONTACT_SHEET_SAVED: {CONTACT_SHEET}")


def update_master_with_manifest(manifest: Dict[str, Any]) -> None:
    master = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    verified_cnt = 0
    monogram_ids = []
    for p in master["partners"]:
        pid = p["partner_id"]
        info = manifest.get(pid, {})
        lp = info.get("logo_path")
        if lp:
            fp = LOGO_DIR / Path(lp).name
            if fp.exists() and fp.stat().st_size > 0:
                p["logo_path"] = lp
                p["logo_source_url"] = info.get("logo_source_url")
                verified_cnt += 1
            else:
                p["logo_path"] = None
                p["logo_source_url"] = None
                monogram_ids.append(pid)
        else:
            p["logo_path"] = None
            p["logo_source_url"] = None
            monogram_ids.append(pid)

    master["logo_enrichment_summary"] = {
        "total_partners": len(master["partners"]),
        "verified_logos_count": verified_cnt,
        "monogram_fallback_count": len(monogram_ids),
        "monogram_fallback_ids": monogram_ids,
    }
    MASTER_JSON.write_text(json.dumps(master, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MASTER_UPDATED_LOGOS: verified={verified_cnt}, monogram={len(monogram_ids)}")


def main() -> None:
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    master = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    partners = master["partners"]

    manifest: Dict[str, Any] = {}
    if MANIFEST_JSON.exists():
        manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))

    # CLI mode: --apply-manifest reads edited logo_manifest.json and updates master_ycist.json + contact sheet
    if "--apply-manifest" in sys.argv:
        build_contact_sheet(manifest, partners)
        update_master_with_manifest(manifest)
        return

    client = httpx.Client(
        follow_redirects=True,
        timeout=15.0,
        headers={"User-Agent": UA_BROWSER, "Accept": "text/html,application/xhtml+xml,image/*,*/*;q=0.8"},
    )

    try:
        with sync_playwright() as pw:
            svg_browser = pw.chromium.launch(headless=True)
            svg_page = svg_browser.new_page()

            try:
                for p in partners:
                    pid = p["partner_id"]
                    name = p["nama_mitra"]
                    web = (p.get("website_resmi") or "").strip()
                    out_file = LOGO_DIR / f"{pid}.png"

                    # Reuse manual/curated overrides if already marked
                    if pid in manifest and manifest[pid].get("locked"):
                        continue

                    saved = False

                    # Stage A: Official Website (skip direct shared parent web for distinct sub-units first)
                    if web.startswith("http") and pid not in PREFER_IG_FOR_SUBUNIT:
                        html = ""
                        final_url = web
                        try:
                            resp = client.get(web, timeout=15.0)
                            if resp.status_code == 200 and len(resp.text) > 200:
                                html = resp.text
                                final_url = str(resp.url)
                        except Exception:
                            pass

                        # Playwright fallback for JS-rendered / protected websites
                        if not html:
                            try:
                                svg_page.goto(web, wait_until="domcontentloaded", timeout=18000)
                                svg_page.wait_for_timeout(1800)
                                html = svg_page.content()
                                final_url = svg_page.url
                            except Exception:
                                html = ""

                        if html:
                            cands = extract_html_logo_candidates(html, final_url, name)
                            for _, c_url in cands:
                                raw, ct, dl_u = fetch_url_bytes(client, c_url)
                                if not raw:
                                    continue
                                ok, w, h, reason = process_and_save_logo(raw, ct, out_file, browser_page=svg_page, url_hint=dl_u)
                                if ok:
                                    manifest[pid] = {
                                        "nama_mitra": name,
                                        "logo_path": f"./logo_mitra/{pid}.png",
                                        "logo_source_url": dl_u if dl_u.startswith("http") else final_url,
                                        "logo_source_type": "website",
                                        "width": w,
                                        "height": h,
                                    }
                                    saved = True
                                    print(f"[WEB] {pid} {name[:32]:32s} -> {w}x{h} ({dl_u[:60]})")
                                    break

                    # Stage B: Wikimedia Commons official seals/logos
                    if not saved and pid in WIKIMEDIA_QUERIES:
                        wm = fetch_wikimedia_logo(client, pid)
                        if wm:
                            page_u, raw, ct = wm
                            ok, w, h, reason = process_and_save_logo(raw, ct, out_file, browser_page=svg_page, url_hint=page_u)
                            if ok:
                                manifest[pid] = {
                                    "nama_mitra": name,
                                    "logo_path": f"./logo_mitra/{pid}.png",
                                    "logo_source_url": page_u,
                                    "logo_source_type": "wikimedia",
                                    "width": w,
                                    "height": h,
                                }
                                saved = True
                                print(f"[WM ] {pid} {name[:32]:32s} -> {w}x{h} ({page_u[:60]})")

                    if not saved:
                        manifest[pid] = {
                            "nama_mitra": name,
                            "logo_path": None,
                            "logo_source_url": None,
                            "logo_source_type": "pending_ig",
                            "width": 0,
                            "height": 0,
                        }

                # Stage C: Official Instagram profile pics for remaining/sub-unit partners
                need_ig = [
                    p for p in partners
                    if not manifest.get(p["partner_id"], {}).get("logo_path") and p["partner_id"] in OFFICIAL_IG_HANDLES
                ]
                if need_ig and BROWSER_PROFILE.exists():
                    ig_ctx = pw.chromium.launch_persistent_context(
                        user_data_dir=str(BROWSER_PROFILE),
                        channel="chrome",
                        headless=True,
                        args=["--disable-blink-features=AutomationControlled"],
                    )
                    try:
                        ig_page = ig_ctx.pages[0] if ig_ctx.pages else ig_ctx.new_page()
                        for p in need_ig:
                            pid = p["partner_id"]
                            name = p["nama_mitra"]
                            out_file = LOGO_DIR / f"{pid}.png"
                            res = fetch_instagram_profile_pic(ig_page, OFFICIAL_IG_HANDLES[pid], client)
                            if res:
                                ig_u, raw, ct = res
                                ok, w, h, reason = process_and_save_logo(raw, ct, out_file, browser_page=svg_page, url_hint=ig_u)
                                if ok:
                                    manifest[pid] = {
                                        "nama_mitra": name,
                                        "logo_path": f"./logo_mitra/{pid}.png",
                                        "logo_source_url": ig_u,
                                        "logo_source_type": "instagram",
                                        "width": w,
                                        "height": h,
                                    }
                                    print(f"[IG ] {pid} {name[:32]:32s} -> {w}x{h} ({ig_u})")
                                    continue
                            print(f"[-- ] {pid} {name[:32]:32s} -> no verified logo (monogram)")
                    finally:
                        ig_ctx.close()

                # Final Stage A fallback for sub-units ONLY if IG didn't return one (e.g. Disbudparekraf if website has distinct logo)
                for pid in ["MTR-024", "MTR-021", "MTR-018", "MTR-019", "MTR-022"]:
                    if not manifest.get(pid, {}).get("logo_path"):
                        p = next(x for x in partners if x["partner_id"] == pid)
                        web = (p.get("website_resmi") or "").strip()
                        out_file = LOGO_DIR / f"{pid}.png"
                        saved = False
                        if web.startswith("http"):
                            try:
                                resp = client.get(web, timeout=15.0)
                                if resp.status_code == 200:
                                    for _, c_url in extract_html_logo_candidates(resp.text, str(resp.url), p["nama_mitra"]):
                                        raw, ct, dl_u = fetch_url_bytes(client, c_url)
                                        if raw:
                                            ok, w, h, _ = process_and_save_logo(raw, ct, out_file, browser_page=svg_page, url_hint=dl_u)
                                            if ok:
                                                manifest[pid] = {
                                                    "nama_mitra": p["nama_mitra"],
                                                    "logo_path": f"./logo_mitra/{pid}.png",
                                                    "logo_source_url": dl_u if dl_u.startswith("http") else str(resp.url),
                                                    "logo_source_type": "website_fallback",
                                                    "width": w,
                                                    "height": h,
                                                }
                                                saved = True
                                                print(f"[WFB] {pid} {p['nama_mitra'][:32]:32s} -> {w}x{h}")
                                                break
                            except Exception:
                                pass
                        if not saved and pid in WIKIMEDIA_QUERIES:
                            wm = fetch_wikimedia_logo(client, pid)
                            if wm:
                                page_u, raw, ct = wm
                                ok, w, h, _ = process_and_save_logo(raw, ct, out_file, browser_page=svg_page, url_hint=page_u)
                                if ok:
                                    manifest[pid] = {
                                        "nama_mitra": p["nama_mitra"],
                                        "logo_path": f"./logo_mitra/{pid}.png",
                                        "logo_source_url": page_u,
                                        "logo_source_type": "wikimedia_fallback",
                                        "width": w,
                                        "height": h,
                                    }
                                    print(f"[WMF] {pid} {p['nama_mitra'][:32]:32s} -> {w}x{h}")

                # Mark any still missing as monogram fallback cleanly
                for p in partners:
                    pid = p["partner_id"]
                    if not manifest.get(pid, {}).get("logo_path"):
                        manifest[pid] = {
                            "nama_mitra": p["nama_mitra"],
                            "logo_path": None,
                            "logo_source_url": None,
                            "logo_source_type": "monogram_fallback",
                            "width": 0,
                            "height": 0,
                        }
            finally:
                svg_browser.close()
    finally:
        client.close()

    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    build_contact_sheet(manifest, partners)
    update_master_with_manifest(manifest)


if __name__ == "__main__":
    main()
