"""Phase 1: Local Asset & Evidence Miner for YCIST Partner Collaborations (CLB-001..CLB-082)."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, urlparse, unquote

ROOT = Path(__file__).resolve().parents[2]
ANTIG = ROOT / "Informasi" / "antigravity"
MASTER_JSON = ROOT / "Informasi" / "master_data" / "master_ycist.json"
OUT_JSON = ANTIG / "web_scrape" / "2026-12-09_local_evidence_map.json"

BANNED_SUBSTRINGS = (
    "drive.google.com",
    "mail.google.com",
    "khidmat-kesra.online",
    "daffa_umayans",
    "daffa umayans",
    "martinus lase",
    "goms_7barani89",
    "ca1e34kb2kg",
    "1svzufz",
    "1kwzm3q",
    "1g_yxoh",
    "1yffhfm",
    "1qpukvp",
    "1xzklrc",
    "1s3khas",
    "unikasantothomas",
    "unika santo thomas",
    "universitas quality",
    "bisa fest",
)

# Verified non-banner web images from assets_poster/2026-12-07_poster_extracted.json
APPROVED_WEB_POSTER_IMAGES = {
    "web_nodate_analisadaily_com_8bfc6dfb.jpg",
    "web_nodate_lensamedan_co_id_04f2f4f9.jpg",
    "web_nodate_lensamedan_co_id_2b0d69d6.jpg",
    "web_nodate_lensamedan_co_id_3db55267.jpg",
    "web_nodate_lensamedan_co_id_3e22af67.jpg",
    "web_nodate_lensamedan_co_id_5448f54e.jpg",
    "web_nodate_lensamedan_co_id_616e565d.jpg",
    "web_nodate_lensamedan_co_id_881f75fe.jpg",
    "web_nodate_luarkampus_id_0e80fa7d.jpg",
}

EXCLUDED_IG_AUTHORS = {
    "yoshikokajitani", "thedemichang", "fede_caria", "catorce__14th",
    "armin_weisheit", "melissafumero", "flaviabruni", "giuliasonnino",
    "sidssanttos", "brunacarvalhoa", "asociatia.inspiraction",
    "harmony.org.syria", "chai.inspiraction", "daffa_umayans",
    "unikasantothomas", "decathlon.group", "amagiadosruivos",
}

TRUSTED_INSTITUTIONAL_AUTHORS = {
    "cahaya.inspirasi.sofyantan", "indikafoundation", "stbhinneka_uni",
    "sll.stbhinneka", "rise.stbhinneka", "stbhinneka.healingspace",
    "lppm_stbhinneka", "cims.stbhinneka", "informatika.stbhinneka",
    "ppkpt.stbhinneka", "perguruansultaniskandarmuda",
    "anakasuhsultaniskandarmuda", "smasultaniskandarmuda",
    "smpsultaniskandarmuda", "sdsultaniskandarmuda", "osismasim",
    "drsofyantan", "pamasdr.sofyantan", "mimpimovement",
    "aequum_health_ltd", "inki.association", "nusantaraif",
    "kclseasoc", "beneran.indonesia", "campaign.id",
    "hariananalisa", "inewsdotid", "sumutcyber",
    # Verified genuine participant/facilitator doc posts for specific YCIST events
    "c7gkv0nsh1j", "tesalonikarmp", "azura_fardhina04", "shaadhillaa_",
    "antoniomanroe", "roslindamarbun", "samz_gintz", "niladwicas",
    "tiominaambarita", "naylazhafira787", "sofyantan1959",
}

NOISE_WEB_DOMAINS = {
    "api.whatsapp.com", "whatsapp.com", "t.me", "telegram.me",
    "pinterest.com", "id.pinterest.com", "twitter.com", "x.com",
    "wa.me", "orion.mncportal.id",
}

PDF_SPECS: Dict[str, List[Dict[str, Any]]] = {
    "CLB-018": [
        {"pdf_file": "backend_indikafoundation_org_Annual_Report_IF_2022.pdf", "page": 1, "caption": "Sampul Laporan Tahunan Indika Foundation 2022", "source_url": "https://backend.indikafoundation.org/uploads/MASTER_FILE_Annual_Report_IF_2022_Single_Pages_1_5355a03d0a.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Annual_Report_IF_2022.pdf", "page": 10, "caption": "Laporan Tahunan IF 2022 hal. 7 (PDF p. 10): Implementasi Program Chatbot Bineka", "source_url": "https://backend.indikafoundation.org/uploads/MASTER_FILE_Annual_Report_IF_2022_Single_Pages_1_5355a03d0a.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Annual_Report_IF_2022.pdf", "page": 26, "caption": "Laporan Tahunan IF 2022 hal. 23 (PDF p. 26): Daftar Grantee Chatbot Bineka 2.0 menyebut YPSIM", "source_url": "https://backend.indikafoundation.org/uploads/MASTER_FILE_Annual_Report_IF_2022_Single_Pages_1_5355a03d0a.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Annual_Report_IF_2022.pdf", "page": 31, "caption": "Laporan Tahunan IF 2022 hal. 28 (PDF p. 31): Daftar Mitra Kami 2022 mencatat YPSIM", "source_url": "https://backend.indikafoundation.org/uploads/MASTER_FILE_Annual_Report_IF_2022_Single_Pages_1_5355a03d0a.pdf"},
    ],
    "CLB-031": [
        {"pdf_file": "backend_indikafoundation_org_Laporan_Tahunan_Indika_Foundation_2024_a59c2986b6.pdf", "page": 1, "caption": "Sampul Laporan Tahunan Indika Foundation 2024", "source_url": "https://backend.indikafoundation.org/uploads/Laporan_Tahunan_Indika_Foundation_2024_a59c2986b6.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Laporan_Tahunan_Indika_Foundation_2024_a59c2986b6.pdf", "page": 23, "caption": "Laporan Tahunan IF 2024 hal. cetak 36 (PDF p. 23): No. 57 Yayasan Cahaya Inspirasi Sofyan Tan (YCIST)", "source_url": "https://backend.indikafoundation.org/uploads/Laporan_Tahunan_Indika_Foundation_2024_a59c2986b6.pdf"},
    ],
    "CLB-049": [
        {"pdf_file": "backend_indikafoundation_org_Laporan_Tahunan_Indika_Foundation_2024_a59c2986b6.pdf", "page": 23, "caption": "Laporan Tahunan IF 2024 hal. cetak 36 (PDF p. 23): Daftar Mitra Kolaborasi mencatat YCIST (#57)", "source_url": "https://backend.indikafoundation.org/uploads/Laporan_Tahunan_Indika_Foundation_2024_a59c2986b6.pdf"},
    ],
    "CLB-053": [
        {"pdf_file": "backend_indikafoundation_org_Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21_ab47c5f5.pdf", "page": 1, "caption": "Sampul Laporan Tahunan Indika Foundation 2025", "source_url": "https://backend.indikafoundation.org/uploads/Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21_ab47c5f5.pdf", "page": 12, "caption": "Laporan Tahunan IF 2025 hal. 19–20 (PDF p. 12): Ringkasan Dampak Impact Collaboration 2025", "source_url": "https://backend.indikafoundation.org/uploads/Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21_ab47c5f5.pdf", "page": 21, "caption": "Laporan Tahunan IF 2025 hal. cetak 37–38 (PDF p. 21): Mitra Kolaborasi #13 YCIST", "source_url": "https://backend.indikafoundation.org/uploads/Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b_a5b5a73d.pdf", "page": 1, "caption": "Sampul Buku Kumpulan Cerita Perubahan Impact Collaboration 2025", "source_url": "https://backend.indikafoundation.org/uploads/Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b925e2a0.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b_a5b5a73d.pdf", "page": 2, "caption": "Daftar Isi Buku Impact Collaboration 2025 (PDF p. 2): Cerita YCIST 'Pintu Itu Tak Pernah Terkunci' hal. 18", "source_url": "https://backend.indikafoundation.org/uploads/Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b925e2a0.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b_a5b5a73d.pdf", "page": 11, "caption": "Buku Impact Collaboration 2025 hal. 18–19 (PDF p. 11): Kisah Dampak YCIST Sumatra Utara & UMI", "source_url": "https://backend.indikafoundation.org/uploads/Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b925e2a0.pdf"},
    ],
    "CLB-055": [
        {"pdf_file": "backend_indikafoundation_org_Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b_a5b5a73d.pdf", "page": 2, "caption": "Daftar Isi Buku Impact Collaboration 2025 (PDF p. 2): Indeks Kisah YCIST hal. 18", "source_url": "https://backend.indikafoundation.org/uploads/Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b925e2a0.pdf"},
        {"pdf_file": "backend_indikafoundation_org_Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b_a5b5a73d.pdf", "page": 11, "caption": "Buku Impact Collaboration 2025 hal. 18–19 (PDF p. 11): Narasi peserta mahasiswa Universitas Methodist Indonesia", "source_url": "https://backend.indikafoundation.org/uploads/Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b925e2a0.pdf"},
    ],
    "CLB-057": [
        {"pdf_file": "backend_indikafoundation_org_Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21_ab47c5f5.pdf", "page": 21, "caption": "Laporan Tahunan IF 2025 hal. cetak 38 (PDF p. 21): Pengakuan Kolaborator #13 YCIST", "source_url": "https://backend.indikafoundation.org/uploads/Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21.pdf"},
    ],
}


def has_banned(text: str) -> bool:
    low = (text or "").lower()
    return any(b in low for b in BANNED_SUBSTRINGS)


def normalize_url(url: str) -> str:
    u = (url or "").strip()
    if not u:
        return ""
    if "orion.mncportal.id" in u and "lastpage=" in u:
        qs = parse_qs(urlparse(u).query)
        lp = qs.get("lastpage", [""])[0]
        if lp.startswith("http"):
            u = unquote(lp)
    u = re.sub(r"#.*$", "", u)
    # Canonicalize instagram /p/ and /reel/
    m = re.match(r"^https?://(?:www\.)?instagram\.com/(p|reel)/([A-Za-z0-9_-]+)", u)
    if m:
        return f"https://www.instagram.com/{m.group(1)}/{m.group(2)}/"
    if u.endswith("/") and len(urlparse(u).path) > 1 and "instagram.com" not in u:
        u = u.rstrip("/")
    return u


def is_valid_public_url(url: str) -> bool:
    if not url or not url.startswith("http"):
        return False
    if has_banned(url):
        return False
    p = urlparse(url)
    host = p.netloc.lower().replace("www.", "")
    if host in NOISE_WEB_DOMAINS:
        return False
    if host == "instagram.com" and p.path.strip("/") in ("p", "reel", "tv", ""):
        return False
    return True


def detect_platform(url: str) -> str:
    low = url.lower()
    if low.endswith(".pdf") or ".pdf?" in low:
        return "Dokumen PDF"
    if "youtube.com" in low or "youtu.be" in low:
        return "YouTube"
    if "instagram.com" in low:
        return "Instagram"
    if "facebook.com" in low or "fb.com" in low or "fb.watch" in low:
        return "Facebook"
    if "linkedin.com" in low:
        return "LinkedIn"
    if "kompasiana.com" in low or "campaign.com" in low or "scribd.com" in low or "luarkampus.id" in low:
        return "Blog/Komunitas"
    if any(k in low for k in (".ac.id", ".go.id", ".sch.id", "ypsim.com", "indikafoundation.org", "mimpimovement.com", "aequumhealth.co", "nusantaraif.com", "beneranindonesia.id", "peacegeneration.org", "tanotofoundation.org", "kompasgramedia.com", "buku.kompas.id", "lionsclubs.org", "campaign.com")):
        return "Website Resmi"
    return "Portal Berita"


def infer_domain_label(url: str, extra: Optional[Dict[str, Any]] = None) -> str:
    if extra and extra.get("domain_label"):
        return extra["domain_label"]
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host == "instagram.com":
        author = (extra or {}).get("primary_author") or ""
        return f"Instagram @{author}" if author else "Instagram"
    if host in ("youtube.com", "youtu.be"):
        ch = (extra or {}).get("channel") or ""
        return f"YouTube ({ch})" if ch else "YouTube"
    return host or "Web"


def extract_sc_from_url(url: str) -> Optional[str]:
    m = re.search(r"instagram\.com/(?:p|reel)/([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else None


def extract_sc_from_filename(fname: str) -> Optional[str]:
    m = re.match(r"ig_(?:\d{8}|nodate)_([A-Za-z0-9_-]+?)(?:_s\d+)?\.jpg$", Path(fname).name)
    return m.group(1) if m else None


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    h.update(path.read_bytes())
    return h.hexdigest()


def build_image_index() -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, Path]]:
    """Index all 249 assets_poster/*.jpg and 488 instagram/media_archive/*.jpg by shortcode and filename."""
    sc_index: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_name: Dict[str, Path] = {}
    seen_md5_per_sc: Dict[str, Set[str]] = defaultdict(set)

    # Prefer assets_poster first (generally sharper / primary poster cover), then media_archive
    for source_dir, source_tag in [
        (ANTIG / "assets_poster", "assets_poster"),
        (ANTIG / "instagram" / "media_archive", "media_archive"),
    ]:
        for f in sorted(source_dir.glob("*.jpg")):
            if has_banned(f.name) or f.stat().st_size == 0:
                continue
            by_name[f.name] = f
            sc = extract_sc_from_filename(f.name)
            if sc:
                digest = md5_file(f)
                if digest in seen_md5_per_sc[sc]:
                    continue
                seen_md5_per_sc[sc].add(digest)
                sc_index[sc].append({"path": f, "source_tag": source_tag, "filename": f.name, "md5": digest})
    return sc_index, by_name


def load_ig_posts() -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
    ig_full = json.loads((ANTIG / "instagram" / "2026-12-07_instagram_full.json").read_text(encoding="utf-8"))
    ig_cp = json.loads((ANTIG / "instagram" / "ig_checkpoint.json").read_text(encoding="utf-8"))

    posts_by_sc: Dict[str, Dict[str, Any]] = {}
    for sc, p in ig_cp.get("posts_by_shortcode", {}).items():
        if sc and not has_banned(str(p.get("primary_author", ""))) and not has_banned(str(p.get("caption", ""))):
            posts_by_sc[sc] = p
    for p in ig_full.get("posts", []):
        sc = p.get("shortcode")
        if sc and not has_banned(str(p.get("primary_author", ""))) and not has_banned(str(p.get("caption", ""))):
            if sc in posts_by_sc:
                merged = dict(posts_by_sc[sc])
                for k, v in p.items():
                    if v and not merged.get(k):
                        merged[k] = v
                # Preserve downloaded_images union
                imgs = list(dict.fromkeys((p.get("downloaded_images") or []) + (merged.get("downloaded_images") or [])))
                merged["downloaded_images"] = imgs
                posts_by_sc[sc] = merged
            else:
                posts_by_sc[sc] = p

    return posts_by_sc, ig_full.get("posts", [])


def build_event_ig_matches(
    collabs_meta: Dict[str, Dict[str, Any]],
    posts_by_sc: Dict[str, Dict[str, Any]],
    sc_index: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Set[str]]:
    """Map relevant IG shortcodes from the 30 profiles & 548 YCIST posts accurately to specific collab_ids."""
    cid_to_scs: Dict[str, Set[str]] = defaultdict(set)

    # First pass: direct shortcodes already present in url_sumber and bukti_dokumen_atau_poster
    for cid, meta in collabs_meta.items():
        if meta.get("is_internal_sanitized"):
            continue
        for u in meta["initial_urls"]:
            sc = extract_sc_from_url(u)
            if sc and not has_banned(sc):
                cid_to_scs[cid].add(sc)
        for b in meta["initial_bukti"]:
            sc = extract_sc_from_filename(b)
            if sc and not has_banned(sc):
                cid_to_scs[cid].add(sc)

    # Second pass: rule-based event matching over YCIST & verified partner IG posts (strict precision)
    GREETING_NOISE = (
        "isra mikraj", "deepavali", "idul fitri", "tahun baru", "hari ayah",
        "hari ibu", "selamat ulang tahun", "imlek", "waisak", "idul adha",
        "maulid nabi", "hari pahlawan", "natal", "nyepi", "paskah",
        "hari kemerdekaan", "dirgahayu", "sumpah pemuda, 28 oktober",
        "hari anak sedunia", "selamat hari guru nasional", "teruntuk guru-guru indonesia yang inspiratif",
    )

    for sc, p in posts_by_sc.items():
        if not sc or has_banned(sc):
            continue
        auth = (p.get("primary_author") or "").lower()
        if auth in EXCLUDED_IG_AUTHORS:
            continue
        cap = (p.get("caption") or "").lower()
        mentions = " ".join(p.get("mentions") or []).lower()
        hashtags = " ".join(p.get("hashtags") or []).lower()
        authors = " ".join(p.get("author_and_collab_handles") or []).lower()
        blob = f"{cap} {mentions} {hashtags} {authors}"
        if has_banned(blob):
            continue
        if "#agentofimpactfulyouth" in blob or "agentofimpactfulyouth" in blob:
            continue
        if any(g in cap for g in GREETING_NOISE) and "webinar" not in cap and "seminar" not in cap:
            continue

        dt = str(p.get("date") or "")
        yr = dt[:4] if re.match(r"^20\d{2}", dt) else ""
        mentions_ycist = (
            auth == "cahaya.inspirasi.sofyantan"
            or "cahaya.inspirasi.sofyantan" in blob
            or "cahaya inspirasi sofyan tan" in blob
            or "ycist" in blob
        )

        is_verified_2022_t4a = (
            ("j-hope" in blob and "sultaniskandarmuda" in blob)
            or ("tanoto" in blob and "sultaniskandarmuda" in blob and yr in ("2022", ""))
            or ("601/e/o/2022" in blob or "peletakan batu pertama" in blob)
            or ("lions club" in blob and ("kacamata" in blob or "444" in blob))
        )
        is_early_partner_coevent = (
            ("aequum" in blob and ("guru" in blob or "cahaya" in blob))
            or ("sea of change" in blob and ("education inequality" in blob or "kcl" in blob))
            or ("speed networking" in blob and "inki" in blob)
            or ("navigating the infrastructure" in blob)
            or ("membangun negeri" in blob and "mimpi" in blob)
        )
        is_indika_gda_overview = (sc in ("DOYMmgBEkf6", "DaXSP4gk7GB"))

        if not (mentions_ycist or is_verified_2022_t4a or is_early_partner_coevent or is_indika_gda_overview):
            continue

        # 2020-10 Bersama Membangun Negeri
        if "membangun negeri" in blob and ("mimpi" in blob or "cahaya.inspirasi" in blob):
            cid_to_scs["CLB-001"].add(sc)
        # 2020-11 Hari Guru Nasional ke-75
        if ("aequum" in blob or ("hari guru" in blob and "menginspirasi meski" in blob)) and yr in ("2020", ""):
            cid_to_scs["CLB-002"].add(sc)
            if "sofyan tan" in blob or "dpr" in blob:
                cid_to_scs["CLB-003"].add(sc)
            if "ypsim" in blob or "sultan iskandar" in blob:
                cid_to_scs["CLB-004"].add(sc)
        # 2021-01 Sea of Change Ep 6
        if "sea of change" in blob or ("education inequality" in blob and ("kcl" in blob or "nusantaraif" in blob)):
            for t in ("CLB-005", "CLB-006", "CLB-007"):
                cid_to_scs[t].add(sc)
        # 2021-04 Speed Networking Outreach
        if "speed networking" in blob:
            cid_to_scs["CLB-008"].add(sc)
            cid_to_scs["CLB-009"].add(sc)
        # 2021-10 Navigating the Infrastructure Sector
        if "navigating the infrastructure" in blob:
            cid_to_scs["CLB-010"].add(sc)
            cid_to_scs["CLB-011"].add(sc)
        # 2022 Tier 4A
        if "j-hope" in blob and "sultaniskandarmuda" in blob:
            cid_to_scs["CLB-013"].add(sc)
        if "tanoto" in blob and "sultaniskandarmuda" in blob and yr in ("2022", ""):
            cid_to_scs["CLB-014"].add(sc)
        if "peletakan batu pertama" in blob or "601/e/o/2022" in blob:
            cid_to_scs["CLB-015"].add(sc)
        if "lions club" in blob and ("kacamata" in blob or "444" in blob):
            cid_to_scs["CLB-017"].add(sc)
        # 2023-08 #ImpactfulYouth
        if ("impactfulyouth" in blob or "impactful youth" in blob) and ("2.0" not in blob) and yr == "2023":
            cid_to_scs["CLB-019"].add(sc)
            cid_to_scs["CLB-020"].add(sc)
        # 2023-09 Public Speaking
        if "public speaking" in blob and ("kemenpora" in blob or "26 september 2023" in blob or "( 26/09/2023 )" in blob):
            cid_to_scs["CLB-024"].add(sc)
            cid_to_scs["CLB-025"].add(sc)
            cid_to_scs["CLB-026"].add(sc)
        # 2023-10 Impactful Youth 2.0
        if ("impactful youth 2.0" in blob or "impactfulyouth 2.0" in blob) and yr in ("2023", ""):
            cid_to_scs["CLB-025"].add(sc)
            cid_to_scs["CLB-027"].add(sc)
        # 2023-12 Empat Pilar MPR RI
        if "empat pilar" in blob and yr == "2023":
            cid_to_scs["CLB-028"].add(sc)
            cid_to_scs["CLB-025"].add(sc)
        # 2024 YPSIM & Scholarship
        if yr == "2024" and ("pentas prestasi" in blob or "anak asuh" in blob or "paabs" in blob) and ("sultaniskandarmuda" in blob or "ypsim" in blob or "sultan iskandar" in blob):
            cid_to_scs["CLB-030"].add(sc)
        if ("sofyan tan scholarship" in blob or "beasiswa sofyan tan" in blob) and ("stbhinneka" in blob or "satya terra" in blob) and yr in ("2024", "2025", "2026"):
            cid_to_scs["CLB-032"].add(sc)
        # 2024 Harmony Talk / Harmony Cards / Indika / Pusdatin
        if ("harmony talk" in blob or "harmony talks" in blob or "harmony card" in blob or "testing group" in blob or "training of trainer harmony" in blob) and mentions_ycist and yr in ("2024", ""):
            cid_to_scs["CLB-031"].add(sc)
            if "harmony talk" in blob or "harmony talks" in blob or "fgd" in blob or "launch" in blob:
                cid_to_scs["CLB-033"].add(sc)
            if "satya terra" in blob or "stbhinneka" in blob:
                cid_to_scs["CLB-034"].add(sc)
            if "pusdatin" in blob or "launch event harmony cards" in blob or "merawat keberagaman" in blob:
                cid_to_scs["CLB-043"].add(sc)
        # 2024 PeaceBuilderHeroes / Peacebuilding Workshop
        if any(k in blob for k in ("peacebuilderheroes", "friendship4peace", "forabetterworld", "peacebuilding workshop", "building bridges, not walls")):
            if "campaign" in blob or "peacebuilderheroes" in blob or "friendship4peace" in blob:
                cid_to_scs["CLB-039"].add(sc)
            cid_to_scs["CLB-040"].add(sc)
            cid_to_scs["CLB-041"].add(sc)
            if "peacebuilding workshop" in blob or "building bridges" in blob or "duta muda" in blob or "dutamuda" in blob:
                cid_to_scs["CLB-042"].add(sc)
        # 2024-11 / 2025-03 PTP Connect / Sharing Best Practice
        if "ptp connect" in blob or ("sharing best practice" in blob and "indika" in blob):
            cid_to_scs["CLB-049"].add(sc)
            if "ptp connect" in blob:
                cid_to_scs["CLB-050"].add(sc)
                cid_to_scs["CLB-034"].add(sc)
        # 2025 YPSIM & USTB
        if yr == "2025" and ("pentas prestasi" in blob or "workshop smk" in blob or "anak asuh" in blob) and ("sultan iskandar" in blob or "ypsim" in blob or "sultaniskandarmuda" in blob):
            cid_to_scs["CLB-051"].add(sc)
        if yr == "2025" and (("harmony cards" in blob and ("dosen" in blob or "stbhinneka" in blob)) or ("next gen talent" in blob and "stbhinneka" in blob)):
            cid_to_scs["CLB-052"].add(sc)
        # 2025 Gerak Dampak Academy / Impact Collaboration (strict YCIST or explicit overview!)
        if is_indika_gda_overview or (("gerak dampak" in blob or "gerakdampak" in blob or "impact collaboration" in blob) and mentions_ycist and yr in ("2025", "2026", "")):
            cid_to_scs["CLB-053"].add(sc)
            if "mini bootcamp" in blob:
                cid_to_scs["CLB-054"].add(sc)
            if "khairul imam" in blob:
                cid_to_scs["CLB-081"].add(sc)
            if "muhammadiyah" in blob:
                cid_to_scs["CLB-082"].add(sc)
        # 2026-02 Impact Appreciation Indika
        if yr == "2026" and "impact appreciation" in blob:
            cid_to_scs["CLB-057"].add(sc)
        # 2026 YPSIM events (precise to actual YPSIM/PAABS/Pentas Prestasi 2026, NEVER CLB-056 private!)
        if yr == "2026" and ("pentas prestasi" in blob or "paabs" in blob or "layanan psikologi ypsim" in blob or ("program anak asuh" in blob and "cahaya" in blob)) and ("sultan iskandar" in blob or "ypsim" in blob or "sultaniskandarmuda" in blob):
            cid_to_scs["CLB-058"].add(sc)
        # 2026 InspirAction / RISE / SLL
        if "inspiraction" in blob or ("climate literacy" in blob and "stbhinneka" in blob):
            cid_to_scs["CLB-059"].add(sc)
            cid_to_scs["CLB-060"].add(sc)
            cid_to_scs["CLB-061"].add(sc)
        if ("hari bumi" in blob or "bibit pohon" in blob or "karhutla" in blob or "tempat ngobrol" in blob or "pelestarian alam" in blob) and yr == "2026":
            cid_to_scs["CLB-062"].add(sc)
            cid_to_scs["CLB-059"].add(sc)
        # 2026 Seminar Keluarga
        if "seminar keluarga" in blob or "anak ingin didengar" in blob:
            cid_to_scs["CLB-059"].add(sc)
            cid_to_scs["CLB-063"].add(sc)
            cid_to_scs["CLB-064"].add(sc)
            cid_to_scs["CLB-065"].add(sc)
        # 2026 Beneran Race Medan
        if "beneran race" in blob or ("beneran" in blob and "museum" in blob):
            cid_to_scs["CLB-066"].add(sc)
            cid_to_scs["CLB-067"].add(sc)
            cid_to_scs["CLB-068"].add(sc)
        # 2026 GEMAR / Basketball 3x3
        if ("3x3" in blob or "gemar" in blob or "basketball" in blob) and yr in ("2026", "") and ("stbhinneka" in blob or "kemenpora" in blob or "beasiswa" in blob or sc == "Ddirt4NzOO7"):
            cid_to_scs["CLB-059"].add(sc)
            cid_to_scs["CLB-069"].add(sc)
            cid_to_scs["CLB-070"].add(sc)
            cid_to_scs["CLB-071"].add(sc)
            if "sman 8" in blob or "sma negeri 8" in blob or "smandel" in blob or sc == "Ddirt4NzOO7":
                cid_to_scs["CLB-079"].add(sc)
        # 2026 World Mental Health Day / Healing Space
        if ("mental health" in blob or "ruang aman" in blob) and ("healingspace" in blob or "healing space" in blob) and yr == "2026":
            cid_to_scs["CLB-080"].add(sc)

    return cid_to_scs


def build_web_url_matches(
    collabs_meta: Dict[str, Dict[str, Any]],
) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, Dict[str, Any]]]:
    """Index all local web, YPSIM, YouTube, LinkedIn, Audit 2022, and PDF records and cross-match to collabs."""
    url_meta: Dict[str, Dict[str, Any]] = {}
    cid_urls: Dict[str, List[str]] = defaultdict(list)

    def register_url(raw_u: str, info: Dict[str, Any]) -> str:
        nu = normalize_url(raw_u)
        if not is_valid_public_url(nu):
            return ""
        cur = url_meta.get(nu, {})
        for k, v in info.items():
            if v and not cur.get(k):
                cur[k] = v
        cur.setdefault("platform", detect_platform(nu))
        cur.setdefault("domain", infer_domain_label(nu, cur))
        url_meta[nu] = cur
        return nu

    # 1. Seed initial URLs from current 82 logs
    for cid, meta in collabs_meta.items():
        if meta.get("is_internal_sanitized"):
            continue
        for u in meta["initial_urls"]:
            nu = register_url(u, {})
            if nu and nu not in cid_urls[cid]:
                cid_urls[cid].append(nu)

    # 2. Load 2026-12-07_web_discovery.json (320 records)
    wd = json.loads((ANTIG / "web_scrape" / "2026-12-07_web_discovery.json").read_text(encoding="utf-8"))
    rel_records: List[Tuple[str, Dict[str, Any]]] = []
    for r in wd.get("records", []):
        nu = normalize_url(r.get("canonical_url") or r.get("url") or "")
        if not is_valid_public_url(nu):
            continue
        title = (r.get("title") or "").strip()
        ft = (r.get("full_text") or "").strip()
        if r.get("fetch_status") != "SUCCESS" and not title:
            continue
        if has_banned(nu) or has_banned(title):
            continue
        info = {
            "title": title,
            "published_date": r.get("publish_date") or "",
            "domain_label": r.get("sitename") or r.get("domain") or "",
            "snippet": ft[:240],
        }
        reg = register_url(nu, info)
        if reg:
            rel_records.append((reg, r))

    # 3. Load ypsim_official_crawl.json (35 pages)
    yc = json.loads((ANTIG / "web_scrape" / "ypsim_official_crawl.json").read_text(encoding="utf-8"))
    for pg in yc.get("pages", []):
        nu = normalize_url(pg.get("url") or "")
        if not is_valid_public_url(nu) or "?s=" in nu or "?page=" in nu:
            continue
        title = (pg.get("title") or "").strip()
        txt = (pg.get("text") or "").strip()
        reg = register_url(nu, {"title": title, "domain_label": "ypsim.com", "snippet": txt[:240]})
        if reg:
            tlow = (title + " " + txt).lower()
            if "sofyan tan" in tlow and "beasiswa" in tlow:
                for tc in ("CLB-030", "CLB-032", "CLB-051", "CLB-058"):
                    if tc in collabs_meta and reg not in cid_urls[tc]:
                        cid_urls[tc].append(reg)
            if "pentas prestasi" in tlow and "2026" in tlow:
                if reg not in cid_urls["CLB-058"]:
                    cid_urls["CLB-058"].append(reg)
            if "abdul mu" in tlow or "39 tahun" in tlow:
                if reg not in cid_urls["CLB-058"]:
                    cid_urls["CLB-058"].append(reg)

    # 4. Load 2026-12-07_youtube_linkedin.json
    yt = json.loads((ANTIG / "web_scrape" / "2026-12-07_youtube_linkedin.json").read_text(encoding="utf-8"))
    for v in yt.get("youtube_videos", []):
        nu = normalize_url(v.get("url") or "")
        vtitle = (v.get("title") or "").strip()
        if not nu or "pdi perjuangan" in vtitle.lower():
            continue
        dt_raw = str(v.get("upload_date") or "")
        if len(dt_raw) == 8 and dt_raw.isdigit():
            dt_fmt = f"{dt_raw[:4]}-{dt_raw[4:6]}-{dt_raw[6:8]}"
        else:
            dt_fmt = dt_raw
        reg = register_url(nu, {
            "platform": "YouTube",
            "title": vtitle,
            "published_date": dt_fmt,
            "channel": v.get("channel") or "",
            "evidence_note": f"Video YouTube pada kanal {v.get('channel') or 'resmi'} terkait kegiatan.",
        })
        if reg:
            low = vtitle.lower()
            if "hari guru" in low or "menginspirasi meski" in low:
                for c_id in ("CLB-002", "CLB-003", "CLB-004"):
                    if reg not in cid_urls[c_id]:
                        cid_urls[c_id].append(reg)
            if "public speaking" in low:
                for c_id in ("CLB-024", "CLB-025", "CLB-026"):
                    if reg not in cid_urls[c_id]:
                        cid_urls[c_id].append(reg)
            if "irvan richardo" in low or "beasiswa sofyan tan" in low:
                for c_id in ("CLB-029", "CLB-030", "CLB-032"):
                    if reg not in cid_urls[c_id]:
                        cid_urls[c_id].append(reg)

    # 5. Cross-link relevant web_discovery articles to specific collaborations (strict confirmation checks)
    for nu, r in rel_records:
        low_url = nu.lower()
        low_txt = ((r.get("title") or "") + " " + (r.get("full_text") or "")).lower()
        # Skip generic tag pages if not needed or skip unrelated pages
        if "/tag/" in low_url and "kitakininews" not in low_url:
            continue
        if "kampanyekan 'gemar'" in low_txt or "basketball 3x3" in low_txt or "3x3 basketball" in low_txt or "masyarakat bugar di medan" in low_txt:
            if "2026" in low_url or "2026" in low_txt or "st bhinneka" in low_txt or "st-bhinneka" in low_url:
                if "gemar" in low_txt or "kemenpora" in low_txt:
                    for c_id, pat_req in [
                        ("CLB-059", r"bhinneka"),
                        ("CLB-069", r"\bdpr\b|komisi x"),
                        ("CLB-070", r"kemenpora"),
                        ("CLB-071", r"perbasi"),
                        ("CLB-075", r"kingston"),
                        ("CLB-076", r"prime\s*one"),
                        ("CLB-077", r"\b(?:sman|sma negeri)\s*1\b"),
                        ("CLB-078", r"\b(?:sman|sma negeri)\s*13\b"),
                        ("CLB-079", r"\b(?:sman|sma negeri)\s*8\b"),
                    ]:
                        if re.search(pat_req, low_txt) and nu not in cid_urls[c_id]:
                            cid_urls[c_id].append(nu)
                    if "analisadaily.com" in low_url and nu not in cid_urls["CLB-072"]:
                        cid_urls["CLB-072"].append(nu)
                    if "lensamedan.co.id" in low_url and nu not in cid_urls["CLB-073"]:
                        cid_urls["CLB-073"].append(nu)
                    if "kitakininews.co.id" in low_url and nu not in cid_urls["CLB-074"]:
                        cid_urls["CLB-074"].append(nu)
        if "harmony cards" in low_txt and ("ycist" in low_txt or "cahaya inspirasi" in low_txt):
            for c_id in ("CLB-031", "CLB-033", "CLB-034", "CLB-043"):
                if nu not in cid_urls[c_id]:
                    cid_urls[c_id].append(nu)
            if "pusdatin" in low_txt and nu not in cid_urls["CLB-043"]:
                cid_urls["CLB-043"].append(nu)
            if "analisadaily.com" in low_url and nu not in cid_urls["CLB-044"]:
                cid_urls["CLB-044"].append(nu)
            if "rmolsumut.id" in low_url and nu not in cid_urls["CLB-045"]:
                cid_urls["CLB-045"].append(nu)
            if "inews.id" in low_url and nu not in cid_urls["CLB-046"]:
                cid_urls["CLB-046"].append(nu)
            if "lensamedan.co.id" in low_url and nu not in cid_urls["CLB-047"]:
                cid_urls["CLB-047"].append(nu)
            if "kitakininews.co.id" in low_url and nu not in cid_urls["CLB-048"]:
                cid_urls["CLB-048"].append(nu)
        if ("fgd" in low_txt or "harmony talk" in low_txt or "kerukunan dan kesetaraan" in low_txt) and ("ycist" in low_txt or "cahaya inspirasi" in low_txt):
            for c_id in ("CLB-031", "CLB-033", "CLB-034"):
                if nu not in cid_urls[c_id]:
                    cid_urls[c_id].append(nu)
            if ("unimed" in low_txt or "negeri medan" in low_txt or "dedi andriansyah" in low_txt) and nu not in cid_urls["CLB-035"]:
                cid_urls["CLB-035"].append(nu)
            if "rmolsumut.id" in low_url and nu not in cid_urls["CLB-036"]:
                cid_urls["CLB-036"].append(nu)
            if "inews.id" in low_url and nu not in cid_urls["CLB-037"]:
                cid_urls["CLB-037"].append(nu)
            if "lensamedan.co.id" in low_url and nu not in cid_urls["CLB-038"]:
                cid_urls["CLB-038"].append(nu)
        if ("pkkmb" in low_txt or "lulusan universitas satya terra" in low_txt or "sekjen kemenristek" in low_txt) and "satya terra bhinneka" in low_txt:
            if nu not in cid_urls["CLB-021"]:
                cid_urls["CLB-021"].append(nu)
            if "analisadaily.com" in low_url and nu not in cid_urls["CLB-022"]:
                cid_urls["CLB-022"].append(nu)
            if "rmolsumut.id" in low_url and nu not in cid_urls["CLB-023"]:
                cid_urls["CLB-023"].append(nu)
        if "ptp connect 2024" in low_txt and "jabfungptp" in low_url:
            for c_id in ("CLB-034", "CLB-049", "CLB-050"):
                if nu not in cid_urls[c_id]:
                    cid_urls[c_id].append(nu)
        if "inspiraction" in low_txt and "satyaterrabhinneka" in low_url:
            for c_id in ("CLB-059", "CLB-060", "CLB-061"):
                if nu not in cid_urls[c_id]:
                    cid_urls[c_id].append(nu)
        if "aksi-nyata-gerakdampak-academy" in low_url:
            for c_id in ("CLB-053", "CLB-081", "CLB-082"):
                if nu not in cid_urls[c_id]:
                    cid_urls[c_id].append(nu)
        if ("sofyan tan scholarship" in low_txt or "beasiswa sofyan tan" in low_txt) and ("greenberita.com" in low_url or "luarkampus.id" in low_url):
            if "usu" in low_txt or "sumatera utara" in low_txt:
                if nu not in cid_urls["CLB-029"]:
                    cid_urls["CLB-029"].append(nu)
            if "bhinneka" in low_txt or "sultan iskandar" in low_txt or "greenberita" in low_url:
                for c_id in ("CLB-030", "CLB-032"):
                    if nu not in cid_urls[c_id]:
                        cid_urls[c_id].append(nu)
        if "buku_kumpulan_cerita_perubahan" in low_url or "compressed_laporan_tahunan_indika_foundation_2025" in low_url:
            for c_id in ("CLB-053", "CLB-057"):
                if nu not in cid_urls[c_id]:
                    cid_urls[c_id].append(nu)
            if "buku_kumpulan_cerita_perubahan" in low_url and nu not in cid_urls["CLB-055"]:
                cid_urls["CLB-055"].append(nu)
        if "laporan_tahunan_indika_foundation_2024" in low_url:
            for c_id in ("CLB-031", "CLB-049"):
                if nu not in cid_urls[c_id]:
                    cid_urls[c_id].append(nu)

    # Known verified Indika PDFs from local pdf_documents manifest
    for pdf_url, info, cids in [
        (
            "https://backend.indikafoundation.org/uploads/Laporan_Tahunan_Indika_Foundation_2024_a59c2986b6.pdf",
            {"platform": "Dokumen PDF", "title": "Laporan Tahunan Indika Foundation 2024 (PDF hal. 23 / cetak hal. 36: #57 YCIST)", "published_date": "2025", "domain_label": "backend.indikafoundation.org"},
            ("CLB-031", "CLB-049"),
        ),
        (
            "https://backend.indikafoundation.org/uploads/Compressed_Laporan_Tahunan_Indika_Foundation_2025_a623485a21.pdf",
            {"platform": "Dokumen PDF", "title": "Laporan Tahunan Indika Foundation 2025 (PDF hal. 21 / cetak hal. 38: #13 YCIST)", "published_date": "2026", "domain_label": "backend.indikafoundation.org"},
            ("CLB-053", "CLB-057"),
        ),
        (
            "https://backend.indikafoundation.org/uploads/Buku_Kumpulan_Cerita_Perubahan_Impact_Collaboration_2025_32b925e2a0.pdf",
            {"platform": "Dokumen PDF", "title": "Buku Kumpulan Cerita Perubahan Impact Collaboration 2025 (hal. 18–19: YCIST & UMI)", "published_date": "2026", "domain_label": "backend.indikafoundation.org"},
            ("CLB-053", "CLB-055"),
        ),
    ]:
        reg = register_url(pdf_url, info)
        if reg:
            for c_id in cids:
                if reg not in cid_urls[c_id]:
                    cid_urls[c_id].append(reg)

    return cid_urls, url_meta


def main() -> None:
    master = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    poster_ext = json.loads((ANTIG / "assets_poster" / "2026-12-07_poster_extracted.json").read_text(encoding="utf-8"))
    poster_meta_by_name = {p["nama_file_poster"]: p for p in poster_ext.get("posters", [])}

    collabs_meta: Dict[str, Dict[str, Any]] = {}
    for p in master["partners"]:
        for c in p["collaborations"]:
            urls = [u.strip() for u in (c.get("url_sumber") or "").split("|") if u.strip()]
            bukti = [b.strip() for b in (c.get("bukti_dokumen_atau_poster") or "").split("|") if b.strip() and b.strip() != "TIDAK_TERCANTUM"]
            collabs_meta[c["collab_id"]] = {
                "collab_id": c["collab_id"],
                "partner_id": p["partner_id"],
                "nama_mitra": p["nama_mitra"],
                "tier_relasi": p["tier_relasi"],
                "tingkat_bukti": p["tingkat_bukti"],
                "nama_program": c["nama_program"],
                "tanggal_pelaksanaan": c["tanggal_pelaksanaan"],
                "tahun": str(c["tahun"]),
                "is_internal_sanitized": any("ARSIP_INTERNAL_TERVERIFIKASI" in u for u in urls),
                "initial_urls": urls,
                "initial_bukti": bukti,
            }

    sc_index, by_name = build_image_index()
    posts_by_sc, _ = load_ig_posts()
    cid_to_scs = build_event_ig_matches(collabs_meta, posts_by_sc, sc_index)
    cid_urls, url_meta = build_web_url_matches(collabs_meta)

    poster_meta_by_sc: Dict[str, Dict[str, Any]] = {}
    for fn, pm in poster_meta_by_name.items():
        sc = extract_sc_from_filename(fn)
        if sc and sc not in poster_meta_by_sc:
            poster_meta_by_sc[sc] = pm

    # Also register newly matched IG permalinks into cid_urls + hydrate IG post titles from caption/poster
    for cid, scs in cid_to_scs.items():
        if collabs_meta[cid]["is_internal_sanitized"]:
            continue
        for sc in sorted(scs):
            p = posts_by_sc.get(sc, {})
            ptype = "reel" if (p.get("post_type") == "reel" or "/reel/" in (p.get("permalink") or "")) else "p"
            ig_url = f"https://www.instagram.com/{ptype}/{sc}/"
            if ig_url not in cid_urls[cid]:
                cid_urls[cid].append(ig_url)
            cap = (p.get("caption") or "").strip().replace("\n", " ")
            cap_short = (cap[:115] + "...") if len(cap) > 115 else cap
            author = p.get("primary_author") or ""
            pdate = str(p.get("date") or "")
            pmeta = poster_meta_by_sc.get(sc) or {}
            j_raw = (pmeta.get("judul_acara") or "").strip()
            title_txt = (
                j_raw
                if j_raw and j_raw != "TIDAK_TERCANTUM" and len(j_raw) >= 12
                else (cap_short or f"Dokumentasi IG ({sc}) — {collabs_meta[cid]['nama_program'][:65]}")
            )
            cur = url_meta.get(ig_url, {})
            cur.update({
                "platform": "Instagram",
                "title": cur.get("title") or title_txt,
                "domain": cur.get("domain") or (f"Instagram @{author}" if author else "Instagram"),
                "published_date": cur.get("published_date") or pdate or collabs_meta[cid]["tanggal_pelaksanaan"] or "Tidak tercantum",
                "evidence_note": cur.get("evidence_note") or f"Unggahan Instagram {'@' + author if author else ''} mendokumentasikan {collabs_meta[cid]['nama_program'][:75]}.",
                "primary_author": author or cur.get("primary_author") or "",
                "image_urls": [u for u in (p.get("image_urls") or []) if isinstance(u, str) and u.startswith("http")],
            })
            url_meta[ig_url] = cur

    # Build local_files list per collab_id (local IG assets + approved web images + PDF render specs)
    results: Dict[str, Any] = {}
    total_links = 0
    total_local_files = 0
    for cid in sorted(collabs_meta):
        meta = collabs_meta[cid]
        if meta["is_internal_sanitized"]:
            results[cid] = {
                **meta,
                "local_links": [],
                "local_image_candidates": [],
                "pdf_render_specs": [],
            }
            continue

        img_candidates: List[Dict[str, Any]] = []
        seen_hashes: Set[str] = set()

        def add_img(path: Path, ftype: str, caption: str, source_url: str) -> None:
            if not path.exists() or path.stat().st_size == 0 or has_banned(path.name):
                return
            dg = md5_file(path)
            if dg in seen_hashes:
                return
            seen_hashes.add(dg)
            img_candidates.append({
                "source_path": str(path),
                "filename": path.name,
                "file_type": ftype,
                "caption": caption,
                "source_url": source_url,
            })

        # 1) IG shortcodes matched to this collab
        for sc in sorted(cid_to_scs.get(cid, set())):
            p = posts_by_sc.get(sc, {})
            ptype = "reel" if (p.get("post_type") == "reel" or "/reel/" in (p.get("permalink") or "")) else "p"
            src_url = f"https://www.instagram.com/{ptype}/{sc}/"
            pdate = str(p.get("date") or "")
            items = list(sc_index.get(sc, []))
            # Also inspect downloaded_images in case file path wasn't picked by glob pattern
            for dpath_str in (p.get("downloaded_images") or []):
                dp = ROOT / dpath_str
                if dp.exists() and not any(it["path"] == dp for it in items):
                    items.append({"path": dp, "source_tag": "ig_checkpoint", "filename": dp.name, "md5": md5_file(dp)})
            for item in items:
                pmeta = poster_meta_by_name.get(item["filename"], {})
                j_vis = (pmeta.get("jenis_visual") or "").lower()
                ftype = "Poster/Flyer" if ("poster" in j_vis or "flyer" in j_vis or (item["source_tag"] == "assets_poster" and "_s" not in item["filename"])) else "Foto Dokumentasi"
                if "foto" in j_vis:
                    ftype = "Foto Dokumentasi"
                judul = pmeta.get("judul_acara") if pmeta.get("judul_acara") and pmeta.get("judul_acara") != "TIDAK_TERCANTUM" else meta["nama_program"][:90]
                cap = f"{judul} ({pdate or 'Instagram'} · @{p.get('primary_author') or 'ycist'})"
                add_img(item["path"], ftype, cap, src_url)

        # 2) Initial explicit approved web_*.jpg files in bukti
        for b in meta["initial_bukti"]:
            bclean = b.split()[0]
            if bclean in APPROVED_WEB_POSTER_IMAGES and bclean in by_name:
                pmeta = poster_meta_by_name.get(bclean, {})
                cap = pmeta.get("judul_acara") if pmeta.get("judul_acara") and pmeta.get("judul_acara") != "TIDAK_TERCANTUM" else meta["nama_program"]
                add_img(by_name[bclean], "Foto Dokumentasi", cap, pmeta.get("url_postingan_asal") or "")

        # 3) Approved web_nodate_luarkampus_id_0e80fa7d.jpg -> CLB-029/CLB-032
        if cid in ("CLB-029", "CLB-032") and "web_nodate_luarkampus_id_0e80fa7d.jpg" in by_name:
            add_img(
                by_name["web_nodate_luarkampus_id_0e80fa7d.jpg"],
                "Poster/Flyer",
                "Banner Panduan Pendaftaran Sofyan Tan Scholarship (Luarkampus.id)",
                "https://luarkampus.id/kelas/208",
            )

        links_out = []
        seen_u = set()
        for u in cid_urls.get(cid, []):
            nu = normalize_url(u)
            if not nu or nu in seen_u:
                continue
            seen_u.add(nu)
            um = dict(url_meta.get(nu, {}))
            um["url"] = nu
            um.setdefault("platform", detect_platform(nu))
            um.setdefault("domain", infer_domain_label(nu, um))
            if not um.get("title"):
                um["title"] = f"{um['platform']} ({um['domain']}): {meta['nama_program'][:70]}"
            if not um.get("published_date"):
                um["published_date"] = meta["tanggal_pelaksanaan"] or "Tidak tercantum"
            if not um.get("evidence_note"):
                um["evidence_note"] = f"Tautan bukti pada {um['domain']} yang mendokumentasikan {meta['nama_program'][:70]}."
            links_out.append(um)

        pdf_specs = PDF_SPECS.get(cid, [])
        total_links += len(links_out)
        total_local_files += len(img_candidates) + len(pdf_specs)
        results[cid] = {
            **meta,
            "local_links": links_out,
            "local_image_candidates": img_candidates,
            "pdf_render_specs": pdf_specs,
        }

    payload = {
        "total_collabs": len(results),
        "total_local_links": total_links,
        "total_local_visual_candidates": total_local_files,
        "collabs_with_local_images_or_pdf": sum(1 for r in results.values() if r["local_image_candidates"] or r["pdf_render_specs"]),
        "items": results,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"LOCAL_EVIDENCE_MINER_DONE: {OUT_JSON}")
    print(f"Total collabs: {payload['total_collabs']} | Total local links: {total_links} | Total local visual candidates (img+pdf): {total_local_files} | Collabs w/ local img/pdf: {payload['collabs_with_local_images_or_pdf']}/82")

    # Show any collabs still having 0 local images or <=1 URL so Phase 2 targets them directly!
    zero_vis = [cid for cid, r in sorted(results.items()) if not r["local_image_candidates"] and not r["pdf_render_specs"]]
    one_or_zero_url = [(cid, len(r["local_links"]), r["nama_mitra"][:24]) for cid, r in sorted(results.items()) if len(r["local_links"]) <= 1]
    print(f"Still 0 local visual candidates ({len(zero_vis)}): {zero_vis}")
    print(f"Still <=1 link ({len(one_or_zero_url)}): {one_or_zero_url}")


if __name__ == "__main__":
    main()
