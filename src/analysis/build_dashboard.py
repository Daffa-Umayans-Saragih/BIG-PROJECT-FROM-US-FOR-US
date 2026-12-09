"""Dynamic Unified HTML Dashboard Builder for YCIST Partner Ecosystem (Tier 1–4A + 7 Single Media)."""

from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MASTER_JSON = ROOT / "Informasi" / "master_data" / "master_ycist.json"
STATS_JSON = ROOT / "Informasi" / "master_data" / "laporan_akhir" / "analisis_statistik_dan_nilai.json"
OUT_HTML = ROOT / "Informasi" / "master_data" / "laporan_akhir" / "dashboard_mitra_ycist_final.html"
ROOT_INDEX_HTML = ROOT / "index.html"
ROOT_BUKTI_PREFIX = "./Informasi/master_data/laporan_akhir/bukti_file/"
ROOT_LOGO_PREFIX = "./Informasi/master_data/laporan_akhir/logo_mitra/"

BANNED_HTML_TOKENS = [
    "drive.google.com",
    "mail.google.com",
    "khidmat-kesra.online",
    "Daffa Umayans",
    "Martinus Lase",
    "1SvZUFz",
    "1KwzM3q",
    "1g_YXOh",
    "1yFFhfm",
    "1qpUkVp",
    "1xZklRc",
    "1S3khAS",
    "goms_7barani89",
    "Ca1E34kB2KG",
    "Unika Santo Thomas",
    "Universitas Quality",
    "BISA Fest",
    "shadow-xs",
    "backdrop-blur-xs",
]


def extract_start_year_num(awal: str) -> int:
    m = re.search(r"(20\d{2}|19\d{2})", str(awal))
    return int(m.group(1)) if m else 2024


def to_std_date_key(d: str) -> str:
    m = re.match(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$", str(d or "").strip())
    if m:
        return f"{m.group(1)}-{m.group(2) or '00'}-{m.group(3) or '00'}"
    m_y = re.search(r"(20\d{2}|19\d{2})", str(d or ""))
    return f"{m_y.group(1)}-00-00" if m_y else "0000-00-00"


def is_education_entity(p: Dict[str, Any]) -> bool:
    kat = (p.get("kategori") or "").lower()
    name = (p.get("nama_mitra") or "").lower()
    if any(k in kat for k in ("universitas", "perguruan tinggi", "sekolah", "yayasan pendidikan", "pusat riset", "unit / lab", "unit layanan psikologi")):
        return True
    if any(k in name for k in ("universitas", "sma ", "smp ", "kingston school", "primeone school", "sultan iskandar muda")):
        return True
    return False


def is_state_sport_entity(p: Dict[str, Any]) -> bool:
    kat = (p.get("kategori") or "").lower()
    name = (p.get("nama_mitra") or "").lower()
    return p["tier_relasi"] == "Tier 1" and (
        any(k in kat for k in ("pemerintah", "legislatif", "olahraga", "lembaga budaya"))
        or "diktisaintek" in name
    )


def is_ngo_philanthropy_entity(p: Dict[str, Any]) -> bool:
    return p["tier_relasi"] == "Tier 1" and not is_education_entity(p) and not is_state_sport_entity(p)


def build_dashboard_payload() -> Dict[str, Any]:
    master = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    stats = json.loads(STATS_JSON.read_text(encoding="utf-8"))

    partners_raw = master.get("partners", [])
    single_media = master.get("single_coverage_media", [])
    yearly = stats.get("yearly_breakdown_by_tier", {})
    ts = master.get("tier_summary", {})

    partners_js: List[Dict[str, Any]] = []
    logs_js: List[Dict[str, Any]] = []

    for idx, p in enumerate(partners_raw, start=1):
        collabs = p.get("collaborations", [])
        programs = [c["nama_program"] for c in collabs]
        collab_cards: List[Dict[str, Any]] = []

        for c in collabs:
            raw_url = c.get("url_sumber", "TIDAK_TERCANTUM")
            first_public = ""
            is_internal_sanitized = (c["collab_id"] == "CLB-056")
            for part in [x.strip() for x in raw_url.split("|") if x.strip()]:
                if part.startswith("http") and not first_public:
                    first_public = part
                if "ARSIP_INTERNAL_TERVERIFIKASI" in part:
                    is_internal_sanitized = True

            ev_links = c.get("evidence_links", [])
            ev_files = c.get("evidence_files", [])
            if not first_public and ev_links:
                first_public = ev_links[0].get("url", "")
            is_internal_only = (c["collab_id"] == "CLB-056") or (not first_public and not ev_links and is_internal_sanitized)

            collab_cards.append({
                "collabId": c["collab_id"],
                "program": c["nama_program"],
                "date": c["tanggal_pelaksanaan"],
                "dateSortKey": to_std_date_key(c["tanggal_pelaksanaan"]),
                "year": str(c["tahun"]),
                "type": c["bentuk_kerja_sama"],
                "tier": c["tier_relasi"],
                "connector": c["entitas_penghubung"],
                "idType": c.get("jenis_identifikasi", "MEDIA_WEB_EKSPLISIT"),
                "idLabel": c.get("label_identifikasi", "Berita / Web Sebut YCIST"),
                "linkCount": len(ev_links),
                "fileCount": len(ev_files),
                "isInternalArchive": is_internal_only,
            })

            logs_js.append({
                "collabId": c["collab_id"],
                "partnerId": c["partner_id"],
                "partner": c["nama_mitra"],
                "tier": c["tier_relasi"],
                "connector": c["entitas_penghubung"],
                "idType": c.get("jenis_identifikasi", "MEDIA_WEB_EKSPLISIT"),
                "idLabel": c.get("label_identifikasi", "Berita / Web Sebut YCIST"),
                "program": c["nama_program"],
                "date": c["tanggal_pelaksanaan"],
                "dateSortKey": to_std_date_key(c["tanggal_pelaksanaan"]),
                "year": str(c["tahun"]),
                "media": c["media_publikasi"],
                "type": c["bentuk_kerja_sama"],
                "purpose": c["tujuan_kegiatan"],
                "url": first_public,
                "urlDisplay": first_public if first_public else (raw_url if is_internal_sanitized else c.get("bukti_dokumen_atau_poster", "TIDAK_TERCANTUM")),
                "isInternalArchive": is_internal_only,
                "evidenceProof": c.get("bukti_dokumen_atau_poster", "TIDAK_TERCANTUM"),
                "evidenceLinks": ev_links,
                "evidenceFiles": ev_files,
                "linkCount": len(ev_links),
                "fileCount": len(ev_files),
            })

        start_yr = int(p.get("tahun_awal") or extract_start_year_num(p["awal_kerja_sama"]))
        last_yr = int(p.get("tahun_terakhir") or start_yr)
        last_c = p.get("kolaborasi_terakhir") or p["awal_kerja_sama"]
        last_sk = p.get("kolaborasi_terakhir_sort_key") or to_std_date_key(last_c)
        partners_js.append({
            "idx": idx,
            "id": p["partner_id"],
            "name": p["nama_mitra"],
            "alias": p["alias"],
            "category": p["kategori"],
            "tier": p["tier_relasi"],
            "connector": p["entitas_penghubung"],
            "evidence": p["tingkat_bukti"],
            "parentEntity": p.get("parent_entity"),
            "isEducation": is_education_entity(p),
            "isStateSport": is_state_sport_entity(p),
            "isNgoYouth": is_ngo_philanthropy_entity(p),
            "start": p["awal_kerja_sama"],
            "startYear": start_yr,
            "startSortKey": to_std_date_key(p["awal_kerja_sama"]),
            "lastCollab": last_c,
            "lastYear": last_yr,
            "lastSortKey": last_sk,
            "collabRange": p.get("rentang_kolaborasi", str(last_yr)),
            "activityStatus": p.get("indikasi_aktivitas", "Aktif Terkini (2025–2026)"),
            "logs": len(collabs),
            "description": p["deskripsi_organisasi"],
            "visionMission": p["tujuan_visi_misi"],
            "motto": p["motto"],
            "values": p["nilai_utama"],
            "website": p["website_resmi"],
            "social": p["akun_sosmed"],
            "status": p["status_verifikasi"],
            "idType": p.get("jenis_identifikasi", "MEDIA_WEB_EKSPLISIT"),
            "idLabel": p.get("label_identifikasi", "Berita / Web Sebut YCIST"),
            "idTrail": p.get("daftar_jalur_identifikasi", []),
            "logoPath": p.get("logo_path") or None,
            "logoSourceUrl": p.get("logo_source_url") or None,
            "programs": programs,
            "collaborations": collab_cards,
        })

    return {
        "generatedAt": master.get("generated_at", ""),
        "ycistProfile": master.get("ycist_profile", {}),
        "tierSummary": ts,
        "privacyAudit": master.get("privacy_sanitization_audit", {}),
        "evidenceSummary": master.get("evidence_enrichment_summary", {}),
        "logoSummary": master.get("logo_enrichment_summary", {}),
        "identificationSummary": master.get("identification_summary", {}),
        "yearly": yearly,
        "partners": partners_js,
        "logs": logs_js,
        "singleMedia": single_media,
        "evidenceCounts": stats["tiered_scopes"]["scope_c_tier1_to_4a_full_ecosystem"]["partners_by_evidence_strength"],
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="id" class="scroll-smooth">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
    <title>Dashboard Terpadu Ekosistem Mitra & Kolaborasi YCIST (2020–2026)</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet">
    <style>
        html, body {
            overflow-x: clip;
        }
        body {
            font-family: 'Inter', sans-serif;
            background-color: #F4F7FA;
            color: #0F172A;
        }
        h1, h2, h3, h4, .font-display {
            font-family: 'Plus Jakarta Sans', sans-serif;
        }
        .no-scrollbar::-webkit-scrollbar {
            display: none;
        }
        .no-scrollbar {
            -ms-overflow-style: none;
            scrollbar-width: none;
        }
        .chart-container {
            position: relative;
            width: 100%;
            height: 290px;
        }
        .chart-container-tall {
            position: relative;
            width: 100%;
            height: 360px;
            transition: height 0.25s ease;
        }
        .plotly-container {
            position: relative;
            width: 100%;
            height: 390px;
        }
        @media (min-width: 768px) {
            .chart-container { height: 310px; }
            .chart-container-tall { height: 390px; }
            .plotly-container { height: 440px; }
        }
        .material-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 1rem;
            box-shadow: 0 4px 18px -2px rgba(10, 36, 99, 0.06), 0 2px 6px -1px rgba(10, 36, 99, 0.04);
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }
        .material-card:hover {
            box-shadow: 0 10px 26px -4px rgba(10, 36, 99, 0.10), 0 4px 10px -2px rgba(10, 36, 99, 0.05);
        }
        .eco-node {
            transition: all 0.2s ease;
            cursor: pointer;
        }
        .eco-node.active-node {
            border-color: #00B4D8 !important;
            background: linear-gradient(135deg, #F0F9FF 0%, #E0F2FE 100%);
            box-shadow: 0 0 0 3px rgba(0, 180, 216, 0.22);
        }
        .nav-pill.active {
            background-color: #1E56A0;
            color: #FFFFFF;
        }
        ::-webkit-scrollbar { width: 8px; height: 8px; }
        ::-webkit-scrollbar-track { background: #EBF2FA; }
        ::-webkit-scrollbar-thumb { background: #94A3B8; border-radius: 4px; }
        ::-webkit-scrollbar-thumb:hover { background: #64748B; }
    </style>
</head>
<body class="antialiased selection:bg-[#00B4D8]/20 selection:text-[#0A2463]">

    <nav class="sticky top-0 z-30 bg-white/95 backdrop-blur-sm border-b border-[#DCE6F2] shadow-sm">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div class="flex items-center justify-between min-h-[56px] md:h-16 py-2 md:py-0 gap-3">
                <div class="flex items-center gap-2.5 sm:gap-3 min-w-0">
                    <div class="w-9 h-9 rounded-lg bg-gradient-to-br from-[#0A2463] to-[#0096C7] flex items-center justify-center text-white font-extrabold text-sm shadow-sm shrink-0">
                        YC
                    </div>
                    <div class="min-w-0">
                        <span class="font-display font-extrabold text-[#0A2463] text-sm sm:text-base tracking-tight block leading-tight truncate">
                            Ekosistem Mitra &amp; Kolaborasi YCIST
                        </span>
                        <span class="text-[11px] sm:text-xs font-medium text-[#475569] block truncate">
                            Antigravity × Website Gemini × Audit 2022 • Tier 1–4A
                        </span>
                    </div>
                </div>
                <div class="hidden md:flex items-center gap-1.5 text-xs font-semibold shrink-0">
                    <a href="#ringkasan" class="nav-pill active px-3 py-1.5 rounded-lg text-[#334155] hover:bg-[#EBF2FA] transition">Ringkasan 3 Lapis</a>
                    <a href="#arsitektur" class="nav-pill px-3 py-1.5 rounded-lg text-[#334155] hover:bg-[#EBF2FA] transition">Arsitektur</a>
                    <a href="#kuantitatif" class="nav-pill px-3 py-1.5 rounded-lg text-[#334155] hover:bg-[#EBF2FA] transition">Kuantitatif</a>
                    <a href="#linimasa" class="nav-pill px-3 py-1.5 rounded-lg text-[#334155] hover:bg-[#EBF2FA] transition">Matriks WebGL</a>
                    <a href="#direktori" class="nav-pill px-3 py-1.5 rounded-lg bg-[#0096C7]/10 text-[#0A2463] hover:bg-[#0096C7]/20 transition">Direktori (46)</a>
                </div>
            </div>
            <div class="flex md:hidden items-center gap-1.5 overflow-x-auto no-scrollbar pb-2.5 text-xs font-semibold">
                <a href="#ringkasan" class="nav-pill active shrink-0 whitespace-nowrap min-h-[36px] inline-flex items-center px-3 py-1.5 rounded-lg text-[#334155] bg-[#F0F5FA] transition">Ringkasan</a>
                <a href="#arsitektur" class="nav-pill shrink-0 whitespace-nowrap min-h-[36px] inline-flex items-center px-3 py-1.5 rounded-lg text-[#334155] bg-[#F0F5FA] transition">Arsitektur</a>
                <a href="#kuantitatif" class="nav-pill shrink-0 whitespace-nowrap min-h-[36px] inline-flex items-center px-3 py-1.5 rounded-lg text-[#334155] bg-[#F0F5FA] transition">Kuantitatif</a>
                <a href="#linimasa" class="nav-pill shrink-0 whitespace-nowrap min-h-[36px] inline-flex items-center px-3 py-1.5 rounded-lg text-[#334155] bg-[#F0F5FA] transition">Matriks WebGL</a>
                <a href="#direktori" class="nav-pill shrink-0 whitespace-nowrap min-h-[36px] inline-flex items-center px-3 py-1.5 rounded-lg bg-[#0096C7]/15 text-[#0A2463] transition">Direktori (46)</a>
            </div>
        </div>
    </nav>

    <header class="relative overflow-hidden bg-gradient-to-br from-[#0A2463] via-[#123882] to-[#1E56A0] text-white">
        <div class="absolute inset-0 opacity-10 pointer-events-none" style="background-image: radial-gradient(#90E0EF 1.5px, transparent 1.5px); background-size: 28px 28px;"></div>
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-9 sm:py-14 lg:py-16 relative z-10">
            <div class="max-w-4xl">
                <div class="inline-flex flex-wrap items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-[#90E0EF] text-xs font-semibold mb-4 backdrop-blur-sm max-w-full">
                    <span class="w-2 h-2 rounded-full bg-[#FFB703] shrink-0"></span>
                    <span class="break-words">Dataset Terpadu Terverifikasi • <span id="heroTimeSpan">2020–2026</span> • 0 Tautan Pribadi (Sanitized)</span>
                </div>
                <h1 class="text-2xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight leading-tight">
                    Peta Terpadu Ekosistem Mitra &amp; Kolaborasi <span class="text-[#90E0EF]">YCIST</span>
                </h1>
                <p class="mt-3 sm:mt-4 text-sm sm:text-base lg:text-lg text-[#E2E8F0] leading-relaxed max-w-3xl">
                    Penggabungan tervalidasi dari penggalian primer Web/IG/FB/PDF/Poster (2020–2026), arsip riset historis, serta Audit Investigatif Tahun 2022 — memisahkan tegas <strong>Mitra Inti YCIST (Tier 1)</strong>, <strong>Jangkauan Kampus/Sekolah/Pers (Tier 2–3)</strong>, dan <strong>Ekosistem Saudara YPSIM/USTB (Tier 4A)</strong>.
                </p>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 sm:gap-4 mt-7 sm:mt-8">
                <div class="rounded-xl bg-white/10 border border-white/20 backdrop-blur-sm p-4">
                    <div class="text-xs font-bold uppercase tracking-wider text-[#90E0EF]">A. Inti Langsung YCIST (Tier 1)</div>
                    <div class="text-2xl sm:text-3xl lg:text-4xl font-extrabold mt-1 text-white"><span id="kpiT1Partners">28</span> <span class="text-sm sm:text-base font-semibold text-[#E2E8F0]">Mitra</span></div>
                    <div class="text-xs sm:text-[13px] text-[#CBD5E1] mt-1 leading-snug"><strong id="kpiT1Logs" class="text-white">54</strong> Log Kolaborasi • <span id="kpiT1Grouped">25</span> kelompok induk USTB</div>
                </div>
                <div class="rounded-xl bg-white/10 border border-white/20 backdrop-blur-sm p-4">
                    <div class="text-xs font-bold uppercase tracking-wider text-[#90E0EF]">B. Jangkauan YCIST (Tier 1–3)</div>
                    <div class="text-2xl sm:text-3xl lg:text-4xl font-extrabold mt-1 text-white"><span id="kpiT13Partners">41</span> <span class="text-sm sm:text-base font-semibold text-[#E2E8F0]">Entitas</span></div>
                    <div class="text-xs sm:text-[13px] text-[#CBD5E1] mt-1 leading-snug"><strong id="kpiT13Logs" class="text-white">75</strong> Log • +<span id="kpiSingleMedia">7</span> Media Tunggal Terpisah</div>
                </div>
                <div class="rounded-xl bg-white/15 border border-[#00B4D8]/50 backdrop-blur-sm p-4">
                    <div class="text-xs font-bold uppercase tracking-wider text-[#FFB703]">C. Total Ekosistem (Tier 1–4A)</div>
                    <div class="text-2xl sm:text-3xl lg:text-4xl font-extrabold mt-1 text-white"><span id="kpiTotalPartners">46</span> <span class="text-sm sm:text-base font-semibold text-[#E2E8F0]">Entitas</span></div>
                    <div class="text-xs sm:text-[13px] text-[#E0F2FE] mt-1 leading-snug"><strong id="kpiTotalLogs" class="text-white">82</strong> Log Penuh (Termasuk +5 Mitra / +7 Log 2022)</div>
                </div>
                <div class="rounded-xl bg-white/10 border border-white/20 backdrop-blur-sm p-4">
                    <div class="text-xs font-bold uppercase tracking-wider text-[#90E0EF]">Sanitasi &amp; Transparansi</div>
                    <div class="text-2xl sm:text-3xl lg:text-4xl font-extrabold mt-1 text-[#90E0EF]" id="kpiSanitized">10 URL</div>
                    <div class="text-xs sm:text-[13px] text-[#CBD5E1] mt-1 leading-snug">Drive/Gmail disanitasi (0 kebocoran) • <span id="kpiThinCount">7</span> Bukti Tipis</div>
                </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-3.5 sm:gap-4 mt-3.5 sm:mt-4">
                <div class="rounded-xl bg-white/15 border border-[#90E0EF]/40 backdrop-blur-sm p-4 flex items-center justify-between gap-3">
                    <div class="min-w-0">
                        <div class="text-xs font-bold uppercase tracking-wider text-[#90E0EF]">Total Tautan Bukti Terverifikasi</div>
                        <div class="text-2xl sm:text-3xl lg:text-4xl font-extrabold mt-1 text-white"><span id="kpiTotalEvidenceLinks">0</span> <span class="text-sm font-semibold text-[#E2E8F0]">Tautan Lintas Platform</span></div>
                        <div class="text-xs sm:text-[13px] text-[#E0F2FE] mt-1 leading-snug break-words"><strong id="kpiUniqueUrls" class="text-white">0</strong> URL unik terverifikasi (Instagram, Portal Berita, YouTube, Website Resmi, PDF)</div>
                    </div>
                    <div class="w-11 h-11 sm:w-12 sm:h-12 rounded-xl bg-white/10 border border-white/20 flex items-center justify-center text-xl sm:text-2xl shrink-0">🔗</div>
                </div>
                <div class="rounded-xl bg-white/15 border border-[#FFB703]/50 backdrop-blur-sm p-4 flex items-center justify-between gap-3">
                    <div class="min-w-0">
                        <div class="text-xs font-bold uppercase tracking-wider text-[#FFB703]">Total File Visual Bukti (<code class="lowercase bg-white/15 px-1.5 py-0.5 rounded">bukti_file/</code>)</div>
                        <div class="text-2xl sm:text-3xl lg:text-4xl font-extrabold mt-1 text-white"><span id="kpiTotalEvidenceFiles">0</span> <span class="text-sm font-semibold text-[#E2E8F0]">Berkas Visual</span></div>
                        <div class="text-xs sm:text-[13px] text-[#E0F2FE] mt-1 leading-snug break-words">Mencakup <strong id="kpiVisualCoverage" class="text-white">0/82</strong> log (poster, foto dokumentasi, halaman PDF &amp; screenshot)</div>
                    </div>
                    <div class="w-11 h-11 sm:w-12 sm:h-12 rounded-xl bg-white/10 border border-white/20 flex items-center justify-center text-xl sm:text-2xl shrink-0">🖼️</div>
                </div>
            </div>
        </div>
    </header>

    <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12 space-y-12 sm:space-y-16">

        <section id="ringkasan" class="scroll-mt-28 md:scroll-mt-20 space-y-6 sm:space-y-8">
            <div class="flex flex-col md:flex-row md:items-end justify-between gap-4">
                <div>
                    <span class="text-xs font-extrabold uppercase tracking-wider text-[#1E56A0]">Bagian 01 • Kalibrasi Metodologi &amp; Konteks Historis</span>
                    <h2 class="text-2xl sm:text-3xl font-extrabold text-[#0A2463] mt-1">Empat Pilar Penjelasan &amp; Transparansi Bukti</h2>
                    <p class="text-[13px] sm:text-base text-[#334155] mt-2 max-w-3xl leading-relaxed">
                        Menjelaskan independensi pendanaan, alasan faktual hiatus 2022, garis pemisah sejarah YPSIM vs YCIST, serta pelabelan terbuka bukti tipis.
                    </p>
                </div>
                <div class="inline-flex flex-wrap items-center gap-2 px-4 py-2 rounded-xl bg-white border border-[#DCE6F2] text-xs font-semibold text-[#0A2463] shadow-sm self-start">
                    <span>YCIST Berdiri:</span>
                    <span class="px-2 py-0.5 rounded bg-[#EBF2FA] font-bold">25 September 2019 • Medan</span>
                </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5" id="calibrationPillarGrid"></div>
        </section>

        <section id="arsitektur" class="scroll-mt-28 md:scroll-mt-20 space-y-6 sm:space-y-8">
            <div>
                <span class="text-xs font-extrabold uppercase tracking-wider text-[#1E56A0]">Bagian 02 • Peta Ekosistem Berjenjang (Tier 1–4A)</span>
                <h2 class="text-2xl sm:text-3xl font-extrabold text-[#0A2463] mt-1">Arsitektur Simpul Kolaborasi &amp; Komposisi Jejaring</h2>
                <p class="text-[13px] sm:text-base text-[#334155] mt-2 max-w-4xl leading-relaxed">
                    Klik setiap simpul untuk menelusuri peran, entitas penghubung, serta menyaring langsung direktori di Bagian 05 (termasuk filter terpadu <strong>Simpul Pendidikan</strong> bagi seluruh kampus dan sekolah).
                </p>
            </div>

            <div class="material-card p-4 sm:p-6 lg:p-8">
                <div class="flex flex-wrap items-center justify-between gap-2 mb-5 sm:mb-6">
                    <div class="min-w-0">
                        <h3 class="text-base sm:text-lg font-extrabold text-[#0A2463]">Diagram Interaktif 6 Simpul Ekosistem YCIST (2020–2026)</h3>
                        <p class="text-[13px] sm:text-sm text-[#475569] leading-relaxed">Menghubungkan Poros Inti Tier 1, Filantropi &amp; Negara, Simpul Pendidikan (Tier 1–3), Pers, hingga Ekosistem 2022 (Tier 4A).</p>
                    </div>
                    <span class="px-3 py-1.5 rounded-lg bg-[#0A2463] text-white text-xs font-bold shrink-0">46 Entitas Utama • 82 Log</span>
                </div>

                <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 sm:gap-6 items-stretch">
                    <div class="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-3" id="ecoNodesContainer">
                        <div data-node="core" class="eco-node active-node rounded-xl border-2 border-[#DCE6F2] bg-white p-4 sm:col-span-2">
                            <div class="flex flex-wrap items-center justify-between gap-1.5">
                                <span class="text-xs font-extrabold uppercase tracking-wider text-[#0A2463]">Poros Inti Triadik • Tier 1</span>
                                <span class="text-xs font-bold px-2.5 py-0.5 rounded-full bg-[#0A2463] text-white" id="nodeMetricCore">Tier 1 Inti</span>
                            </div>
                            <h4 class="text-sm sm:text-base font-extrabold text-[#0F172A] mt-1.5">🏛️ Mitra Inti YCIST + YPSIM + USTB (&amp; 3 Sub-Unit Otonom)</h4>
                            <p class="text-[13px] text-[#334155] mt-1 leading-relaxed break-words">Seluruh 28 mitra operasional &amp; strategis langsung atas nama YCIST, termasuk Centre for RISE, Sustainability Living Lab, dan Healing Space USTB.</p>
                        </div>

                        <div data-node="ngo_youth" class="eco-node rounded-xl border-2 border-[#DCE6F2] bg-white p-4">
                            <div class="flex flex-wrap items-center justify-between gap-1.5">
                                <span class="text-xs font-extrabold uppercase text-[#FF6B35]">Hibah, NGO &amp; Pemuda</span>
                                <span class="text-xs font-bold px-2 py-0.5 rounded bg-[#F0F5FA] text-[#0A2463]">Tier 1</span>
                            </div>
                            <h4 class="text-sm font-extrabold text-[#0F172A] mt-1.5">💛 Indika, MIMPI, INKI, PeaceGen, dll.</h4>
                            <p class="text-[13px] text-[#475569] mt-1 leading-relaxed break-words">Pionir 2020–2021 (Aequum, KCL ASEAN, NIF, SabangMerauke), hibah Indika, hingga Campaign &amp; Beneran Indonesia.</p>
                        </div>

                        <div data-node="state" class="eco-node rounded-xl border-2 border-[#DCE6F2] bg-white p-4">
                            <div class="flex flex-wrap items-center justify-between gap-1.5">
                                <span class="text-xs font-extrabold uppercase text-[#0077B6]">Negara, DPR &amp; Olahraga</span>
                                <span class="text-xs font-bold px-2 py-0.5 rounded bg-[#F0F5FA] text-[#0A2463]">Tier 1</span>
                            </div>
                            <h4 class="text-sm font-extrabold text-[#0F172A] mt-1.5">🇮🇩 Komisi X, MPR, Kemenpora, Pusdatin</h4>
                            <p class="text-[13px] text-[#475569] mt-1 leading-relaxed break-words">Kebijakan pendidikan, PTP Connect 2024, Diktisaintek, Disbudparekraf/Museum Sumut, dan GEMAR PERBASI.</p>
                        </div>

                        <div data-node="education" class="eco-node rounded-xl border-2 border-[#DCE6F2] bg-white p-4">
                            <div class="flex flex-wrap items-center justify-between gap-1.5">
                                <span class="text-xs font-extrabold uppercase text-[#1E56A0]">Simpul Pendidikan (Semua)</span>
                                <span class="text-xs font-bold px-2 py-0.5 rounded bg-[#F0F5FA] text-[#0A2463]" id="nodeMetricEdu">16 Kampus &amp; Sekolah</span>
                            </div>
                            <h4 class="text-sm font-extrabold text-[#0F172A] mt-1.5">🎓 Kampus &amp; Sekolah (Tier 1, 2 &amp; 3)</h4>
                            <p class="text-[13px] text-[#475569] mt-1 leading-relaxed break-words">USTB + 3 sub-unit, YPSIM, UNIMED, USU, UMI, SMP IT Khairul Imam, SMA Muhammadiyah 02, &amp; 5 SMA Basket 3x3.</p>
                        </div>

                        <div data-node="media" class="eco-node rounded-xl border-2 border-[#DCE6F2] bg-white p-4">
                            <div class="flex flex-wrap items-center justify-between gap-1.5">
                                <span class="text-xs font-extrabold uppercase text-[#0891B2]">Diseminasi Pers (Tier 3)</span>
                                <span class="text-xs font-bold px-2 py-0.5 rounded bg-[#F0F5FA] text-[#0A2463]">5 Pers + 7 Tunggal</span>
                            </div>
                            <h4 class="text-sm font-extrabold text-[#0F172A] mt-1.5">📰 5 Media Berulang + 7 Lampiran</h4>
                            <p class="text-[13px] text-[#475569] mt-1 leading-relaxed break-words">Analisadaily, RMOLSUMUT, iNewsMedan, LensaMedan, &amp; Kitakini News (plus tab lampiran 7 kanal tunggal).</p>
                        </div>

                        <div data-node="tier4a" class="eco-node rounded-xl border-2 border-[#DCE6F2] bg-white p-4 sm:col-span-2">
                            <div class="flex flex-wrap items-center justify-between gap-1.5">
                                <span class="text-xs font-extrabold uppercase text-[#7C3AED]">Ekosistem Pendidikan &amp; Sosial 2022 • Tier 4A</span>
                                <span class="text-xs font-bold px-2 py-0.5 rounded bg-[#F5F3FF] text-[#5B21B6]">5 Mitra Baru + Indika C-01 • 7 Log</span>
                            </div>
                            <h4 class="text-sm font-extrabold text-[#0F172A] mt-1.5 break-words">🔗 Penghubung YPSIM / USTB (Kemendikbudristek/BSKAP, Lions Club, ARMY Medan, Tanoto, Buku Kompas)</h4>
                            <p class="text-[13px] text-[#475569] mt-1 leading-relaxed break-words">Aktivitas ekosistem saudara selama hiatus YCIST 2022 (termasuk C-01 Chatbot Bineka 2.0 bersama Indika Foundation; jalur legislatif PAMAS &amp; C-07 dikecualikan).</p>
                        </div>
                    </div>

                    <div id="ecosystemDetailPanel" class="lg:col-span-5 rounded-2xl bg-gradient-to-br from-[#0A2463] to-[#1E56A0] text-white p-5 sm:p-6 flex flex-col justify-between shadow-md"></div>
                </div>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 sm:gap-8">
                <div class="material-card p-5 sm:p-6 flex flex-col justify-between">
                    <div>
                        <span class="text-xs font-extrabold uppercase tracking-wider text-[#1E56A0]">Distribusi Tier • N = 46</span>
                        <h3 class="text-lg font-extrabold text-[#0A2463] mt-1">Komposisi 46 Entitas Berdasarkan Tier Relasi</h3>
                        <p class="text-[13px] sm:text-sm text-[#475569] mt-1.5 mb-4 leading-relaxed">
                            Membedakan proporsi Mitra Inti YCIST (Tier 1) dengan jejaring kampus studi (Tier 2), sekolah/pers (Tier 3), dan ekosistem YPSIM/USTB 2022 (Tier 4A).
                        </p>
                    </div>
                    <div class="chart-container"><canvas id="clusterDonutChart"></canvas></div>
                </div>

                <div class="material-card p-5 sm:p-6 flex flex-col justify-between">
                    <div>
                        <span class="text-xs font-extrabold uppercase tracking-wider text-[#0077B6]">Kualitas Bukti • N = 46</span>
                        <h3 class="text-lg font-extrabold text-[#0A2463] mt-1">Sebaran Kekuatan Bukti Primer (<code class="text-sm font-bold text-[#1E56A0]">tingkat_bukti</code>)</h3>
                        <p class="text-[13px] sm:text-sm text-[#475569] mt-1.5 mb-4 leading-relaxed" id="chartThinDesc">
                            Menunjukkan mayoritas mitra terverifikasi multi-sumber sekaligus menandai transparan entitas berbukti tipis (THIN_SINGLE_SOURCE).
                        </p>
                    </div>
                    <div class="chart-container"><canvas id="formalityBarChart"></canvas></div>
                </div>
            </div>
        </section>

        <section id="kuantitatif" class="scroll-mt-28 md:scroll-mt-20 space-y-6 sm:space-y-8">
            <div>
                <span class="text-xs font-extrabold uppercase tracking-wider text-[#1E56A0]">Bagian 03 • Intensitas Program &amp; Trajektori Lintas Tahun</span>
                <h2 class="text-2xl sm:text-3xl font-extrabold text-[#0A2463] mt-1">Analisis Kuantitatif 82 Log Aktivitas (2020–2026)</h2>
                <p class="text-[13px] sm:text-base text-[#334155] mt-2 max-w-4xl leading-relaxed">
                    Bandingkan frekuensi kolaborasi tiap entitas dan evolusi kegiatan dari periode rintisan 2020–2021, hiatus publikasi YCIST pada 2022 (yang diisi aktivitas YPSIM Tier 4A), hingga lonjakan ekspansi 2023–2026.
                </p>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 sm:gap-8">
                <div class="material-card p-5 sm:p-6 lg:col-span-7 flex flex-col justify-between">
                    <div class="flex flex-wrap items-start justify-between gap-2 mb-4">
                        <div>
                            <span class="text-xs font-extrabold uppercase tracking-wider text-[#1E56A0]">Peringkat Keterlibatan</span>
                            <h3 class="text-lg font-extrabold text-[#0A2463]">Intensitas Log per Entitas</h3>
                        </div>
                        <div class="inline-flex flex-wrap rounded-lg border border-[#DCE6F2] p-0.5 bg-[#F4F7FA] text-xs font-semibold">
                            <button id="btnTop12" class="px-2.5 py-1.5 rounded-md bg-[#1E56A0] text-white transition">Top 12</button>
                            <button id="btnTier1Only" class="px-2.5 py-1.5 rounded-md text-[#475569] hover:text-[#0A2463] transition">Semua Tier 1 (28)</button>
                            <button id="btnAll46" class="px-2.5 py-1.5 rounded-md text-[#475569] hover:text-[#0A2463] transition">Semua (46)</button>
                        </div>
                    </div>
                    <div id="intensityContainer" class="chart-container-tall">
                        <canvas id="intensityBarChart"></canvas>
                    </div>
                </div>

                <div class="material-card p-5 sm:p-6 lg:col-span-5 flex flex-col justify-between">
                    <div>
                        <span class="text-xs font-extrabold uppercase tracking-wider text-[#0077B6]">Trajektori 2020–2026</span>
                        <h3 class="text-lg font-extrabold text-[#0A2463]">Dinamika Tahunan: YCIST (Tier 1–3) vs Ekosistem 2022 (Tier 4A)</h3>
                        <p class="text-[13px] text-[#475569] mt-1 mb-4 leading-relaxed">Terlihat jelas titik nol kegiatan langsung YCIST pada 2022 (hiatus 21 bln) berbanding 7 aktivitas YPSIM/USTB pada tahun yang sama.</p>
                    </div>
                    <div class="chart-container-tall">
                        <canvas id="trajectoryLineChart"></canvas>
                    </div>
                </div>
            </div>
        </section>

        <section id="linimasa" class="scroll-mt-28 md:scroll-mt-20 space-y-6 sm:space-y-8">
            <div class="material-card p-4 sm:p-6 lg:p-8">
                <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-5">
                    <div class="min-w-0">
                        <span class="text-xs font-extrabold uppercase tracking-wider text-[#1E56A0]">Bagian 04 • Pemetaan Multidimensi Interaktif (Plotly WebGL)</span>
                        <h3 id="plotlyMatrixTitle" class="text-lg sm:text-xl font-extrabold text-[#0A2463] mt-0.5 break-words">Matriks Strategis: Tahun Kolaborasi Terakhir (2020–2026) vs Frekuensi Log</h3>
                        <p class="text-[13px] sm:text-sm text-[#475569] mt-1 leading-relaxed">
                            Menggunakan penyebaran koordinat bebas-tumpuk deterministik untuk 46 entitas. Arahkan kursor/ketuk untuk detail rentang lengkap atau <strong>klik gelembung</strong> untuk membuka profil mitra.
                        </p>
                    </div>
                    <div class="flex flex-wrap gap-1 rounded-xl border border-[#DCE6F2] p-1 bg-[#F4F7FA] text-xs font-bold self-start w-full sm:w-auto shrink-0">
                        <button id="btnMatrixLastYear" type="button" class="flex-1 sm:flex-none min-h-[38px] px-3 py-1.5 rounded-lg bg-[#1E56A0] text-white transition shadow-sm">Posisi: Tahun Kolaborasi Terakhir</button>
                        <button id="btnMatrixStartYear" type="button" class="flex-1 sm:flex-none min-h-[38px] px-3 py-1.5 rounded-lg text-[#475569] hover:text-[#0A2463] transition">Posisi: Tahun Awal Relasi</button>
                    </div>
                </div>
                <div id="plotlyStrategicMatrix" class="plotly-container"></div>
                <p id="plotlyMatrixNote" class="text-[13px] text-[#475569] mt-3 pt-3 border-t border-[#E6EEF8] leading-relaxed break-words"></p>
            </div>
        </section>

        <section id="direktori" class="scroll-mt-28 md:scroll-mt-20 space-y-5 sm:space-y-6">
            <div class="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
                <div class="min-w-0">
                    <span class="text-xs font-extrabold uppercase tracking-wider text-[#1E56A0]">Bagian 05 • Basis Data Interaktif Lengkap</span>
                    <h2 class="text-2xl sm:text-3xl font-extrabold text-[#0A2463] mt-1">Direktori Profil (46), Log Kegiatan (82), &amp; Lampiran Media (7)</h2>
                    <p class="text-[13px] sm:text-sm text-[#334155] mt-1 max-w-3xl leading-relaxed">
                        Secara default menampilkan <strong>mitra &amp; kolaborasi terbaru terlebih dahulu</strong>. Saring berdasarkan Tier 1–4A, Tahun Kolaborasi Terakhir, Simpul Pendidikan, atau kata kunci secara langsung.
                    </p>
                </div>

                <div class="w-full sm:w-auto flex flex-wrap sm:inline-flex rounded-xl bg-white border border-[#DCE6F2] p-1 shadow-sm self-start gap-1">
                    <button id="btnViewProfiles" class="flex-1 sm:flex-none min-h-[40px] px-3 sm:px-4 py-2 rounded-lg text-xs font-bold bg-[#1E56A0] text-white transition">Profil Mitra (<span id="tabCountPartners">46</span>)</button>
                    <button id="btnViewLogs" class="flex-1 sm:flex-none min-h-[40px] px-3 sm:px-4 py-2 rounded-lg text-xs font-bold text-[#475569] hover:text-[#0A2463] transition">Log Kerja Sama (<span id="tabCountLogs">82</span>)</button>
                    <button id="btnViewSingleMedia" class="flex-1 sm:flex-none min-h-[40px] px-3 sm:px-4 py-2 rounded-lg text-xs font-bold text-[#475569] hover:text-[#0A2463] transition">7 Media Tunggal (<span id="tabCountSingle">7</span>)</button>
                </div>
            </div>

            <div class="material-card p-4 sm:p-5 space-y-3.5">
                <div class="flex flex-col md:flex-row gap-3 justify-between items-stretch md:items-center">
                    <div class="relative flex-1 md:max-w-md">
                        <span class="absolute inset-y-0 left-3 flex items-center text-[#64748B] text-base">🔍</span>
                        <input id="directorySearchInput" type="text" placeholder="Cari mitra, sub-unit USTB, program, nilai, atau sumber..." class="w-full min-h-[44px] pl-10 pr-4 py-2.5 text-base md:text-sm rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0096C7] transition">
                    </div>

                    <div id="profileSortWrap" class="w-full md:w-auto flex flex-col sm:flex-row sm:items-center gap-1.5 sm:gap-2">
                        <label for="profileSortSelect" class="text-xs font-extrabold text-[#0A2463] shrink-0">Urutkan:</label>
                        <select id="profileSortSelect" class="w-full md:w-auto min-h-[44px] px-3 py-2 rounded-xl text-base md:text-xs font-bold bg-[#F0F5FA] text-[#0A2463] border border-[#CBD5E1] focus:outline-none focus:ring-2 focus:ring-[#0096C7]">
                            <option value="last_desc" selected>Kolaborasi Terakhir (Terbaru → Terlama)</option>
                            <option value="last_asc">Kolaborasi Terakhir (Terlama → Terbaru)</option>
                            <option value="start_desc">Awal Relasi (Terbaru → Terlama)</option>
                            <option value="start_asc">Awal Relasi (Terlama → Terbaru)</option>
                            <option value="logs_desc">Jumlah Log Terbanyak</option>
                            <option value="name_asc">Nama Mitra (A–Z)</option>
                        </select>
                    </div>
                </div>

                <div class="flex flex-nowrap overflow-x-auto no-scrollbar pb-1 md:flex-wrap md:overflow-visible md:pb-0 gap-2 items-center" id="profileFilterBar">
                    <button data-filter="ALL" class="tier-btn active shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold bg-[#1E56A0] text-white transition">Semua (<span class="cnt-all">46</span>)</button>
                    <button data-filter="Tier 1" class="tier-btn shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] hover:bg-[#E0ECF8] transition">Tier 1 (<span class="cnt-t1">28</span>)</button>
                    <button data-filter="Tier 2" class="tier-btn shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] hover:bg-[#E0ECF8] transition">Tier 2 (<span class="cnt-t2">3</span>)</button>
                    <button data-filter="Tier 3" class="tier-btn shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] hover:bg-[#E0ECF8] transition">Tier 3 (<span class="cnt-t3">10</span>)</button>
                    <button data-filter="Tier 4A" class="tier-btn shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] hover:bg-[#E0ECF8] transition">Tier 4A (<span class="cnt-t4a">5</span>)</button>
                    <button data-filter="EDUCATION_ALL" class="tier-btn shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] border border-[#BAE6FD] hover:bg-[#BAE6FD] transition">🎓 Simpul Pendidikan (<span class="cnt-edu">15</span>)</button>
                    <button data-filter="THIN_ONLY" class="tier-btn shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] border border-[#FDE68A] hover:bg-[#FDE68A] transition">⚠️ Bukti Tipis (<span class="cnt-thin">7</span>)</button>
                </div>

                <div class="flex flex-nowrap overflow-x-auto no-scrollbar pb-1 md:flex-wrap md:overflow-visible md:pb-0 gap-2 items-center pt-1" id="profileLastYearBar"></div>
                <div class="flex flex-nowrap overflow-x-auto no-scrollbar pb-1 md:flex-wrap md:overflow-visible md:pb-0 gap-2 items-center pt-1" id="profileIdTrailBar"></div>

                <div class="hidden flex-col md:flex-row md:flex-wrap gap-2.5 items-stretch md:items-center" id="logFilterBar">
                    <select id="logSortSelect" class="w-full md:w-auto min-h-[42px] px-3 py-2 rounded-lg text-base md:text-xs font-bold bg-[#EBF4FC] text-[#0A2463] border border-[#BFD9F2]">
                        <option value="desc" selected>Urutkan: Terbaru → Terlama</option>
                        <option value="asc">Urutkan: Terlama → Terbaru</option>
                    </select>
                    <select id="logTierSelect" class="w-full md:w-auto min-h-[42px] px-3 py-2 rounded-lg text-base md:text-xs font-bold bg-[#F0F5FA] text-[#0A2463] border border-[#CBD5E1]">
                        <option value="ALL">Semua Tier (82)</option>
                        <option value="Tier 1">Tier 1 Inti (54)</option>
                        <option value="Tier 2">Tier 2 Kampus (3)</option>
                        <option value="Tier 3">Tier 3 Sekolah/Media (18)</option>
                        <option value="Tier 4A">Tier 4A YPSIM 2022 (7)</option>
                    </select>
                    <select id="logIdTrailSelect" class="w-full md:w-auto min-h-[42px] px-3 py-2 rounded-lg text-base md:text-xs font-bold bg-[#F0F5FA] text-[#0A2463] border border-[#CBD5E1]"></select>
                    <div class="flex flex-nowrap overflow-x-auto no-scrollbar pb-1 md:flex-wrap md:overflow-visible md:pb-0 gap-1.5 items-center">
                        <button data-year="ALL" class="year-btn active shrink-0 whitespace-nowrap min-h-[38px] px-3 py-1.5 rounded-lg text-xs font-bold bg-[#1E56A0] text-white transition">Semua</button>
                        <button data-year="2026" class="year-btn shrink-0 whitespace-nowrap min-h-[38px] px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] transition">2026</button>
                        <button data-year="2025" class="year-btn shrink-0 whitespace-nowrap min-h-[38px] px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] transition">2025</button>
                        <button data-year="2024" class="year-btn shrink-0 whitespace-nowrap min-h-[38px] px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] transition">2024</button>
                        <button data-year="2023" class="year-btn shrink-0 whitespace-nowrap min-h-[38px] px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] transition">2023</button>
                        <button data-year="2022" class="year-btn shrink-0 whitespace-nowrap min-h-[38px] px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] border border-[#DDD6FE] transition">2022 (4A)</button>
                        <button data-year="2021" class="year-btn shrink-0 whitespace-nowrap min-h-[38px] px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] transition">2021</button>
                        <button data-year="2020" class="year-btn shrink-0 whitespace-nowrap min-h-[38px] px-3 py-1.5 rounded-lg text-xs font-bold bg-[#F0F5FA] text-[#334155] transition">2020</button>
                    </div>
                </div>
                <div class="text-xs text-[#475569] flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#E6EEF8]">
                    <span id="directoryResultLabel" class="font-semibold">Menampilkan 46 entitas</span>
                    <span class="text-[11px] text-[#64748B]">0 URL Drive/Gmail • Skema Tervalidasi</span>
                </div>
            </div>

            <div id="profilesViewSection">
                <div id="partnersGrid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-5"></div>
            </div>

            <div id="logsViewSection" class="hidden">
                <div id="logsMobileCards" class="block md:hidden space-y-3"></div>
                <div class="hidden md:block material-card overflow-hidden">
                    <div class="overflow-x-auto">
                        <table class="min-w-full divide-y divide-[#DCE6F2] text-left text-xs">
                            <thead class="bg-[#0A2463] text-white">
                                <tr>
                                    <th class="px-4 py-3.5 font-bold uppercase tracking-wider w-24">ID / Tgl</th>
                                    <th class="px-4 py-3.5 font-bold uppercase tracking-wider w-28">Tier / Hub</th>
                                    <th class="px-4 py-3.5 font-bold uppercase tracking-wider w-60">Mitra</th>
                                    <th class="px-4 py-3.5 font-bold uppercase tracking-wider">Program &amp; Bentuk Kerja Sama</th>
                                    <th class="px-4 py-3.5 font-bold uppercase tracking-wider w-64">Bukti Verifikasi</th>
                                </tr>
                            </thead>
                            <tbody id="logsTableBody" class="divide-y divide-[#E6EEF8] bg-white"></tbody>
                        </table>
                    </div>
                </div>
            </div>

            <div id="singleMediaViewSection" class="hidden space-y-4">
                <div class="p-4 rounded-xl bg-white border border-[#DCE6F2] text-[13px] sm:text-xs text-[#334155] leading-relaxed">
                    <strong>Lampiran Terpisah (7 Saluran Peliputan Tunggal):</strong> Sesuai keputusan metodologi, ketujuh kanal berita/agregator/blog warga berikut hanya menerbitkan satu liputan/profil terkait YCIST sehingga dicatat terpisah agar proporsi mitra utama (46) tidak bias.
                </div>
                <div id="singleMediaMobileCards" class="block md:hidden space-y-3"></div>
                <div class="hidden md:block material-card overflow-hidden">
                    <div class="overflow-x-auto">
                        <table class="min-w-full divide-y divide-[#DCE6F2] text-left text-xs">
                            <thead class="bg-[#0891B2] text-white">
                                <tr>
                                    <th class="px-4 py-3.5 font-bold uppercase w-20">ID</th>
                                    <th class="px-4 py-3.5 font-bold uppercase w-44">Saluran / Portal</th>
                                    <th class="px-4 py-3.5 font-bold uppercase w-48">Kategori</th>
                                    <th class="px-4 py-3.5 font-bold uppercase w-32">Tanggal</th>
                                    <th class="px-4 py-3.5 font-bold uppercase">Topik Terkait YCIST</th>
                                    <th class="px-4 py-3.5 font-bold uppercase w-28">Tautan</th>
                                </tr>
                            </thead>
                            <tbody id="singleMediaTableBody" class="divide-y divide-[#E6EEF8] bg-white"></tbody>
                        </table>
                    </div>
                </div>
            </div>

            <div id="emptySearchNotice" class="hidden material-card p-10 text-center">
                <div class="text-2xl mb-2">🔎</div>
                <div class="font-bold text-[#0A2463]">Tidak ada entri yang cocok dengan filter Anda</div>
                <p class="text-xs text-[#475569] mt-1">Ubah filter Tier, Tahun, atau kata kunci pencarian.</p>
            </div>
        </section>

    </main>

    <footer class="bg-[#0A2463] text-white border-t border-[#1E56A0] py-8 mt-12">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[#CBD5E1]">
            <div>
                <strong class="text-white">Dashboard Ekosistem Mitra YCIST Terpadu</strong> • Disusun dari Data Master Tervalidasi (Tier 1–4A)
            </div>
            <div>
                Dihasilkan oleh <code class="text-[#90E0EF]">build_dashboard.py</code> • <span id="footerTimestamp"></span>
            </div>
        </div>
    </footer>

    <div id="partnerModal" class="hidden fixed inset-0 z-40 bg-[#0A2463]/70 backdrop-blur-sm flex items-end sm:items-center justify-center p-0 sm:p-4">
        <div class="bg-white rounded-t-2xl sm:rounded-2xl max-w-3xl w-full max-h-[92dvh] sm:max-h-[90vh] flex flex-col shadow-2xl border border-[#DCE6F2] overflow-hidden">
            <div class="bg-gradient-to-r from-[#0A2463] to-[#1E56A0] text-white px-4 sm:px-6 py-3.5 sm:py-4 flex items-start justify-between gap-3 shrink-0">
                <div id="partnerModalHeader" class="min-w-0 flex-1 break-words"></div>
                <button id="closeModalBtn" type="button" aria-label="Tutup Modal Profil" class="w-11 h-11 min-w-[44px] min-h-[44px] rounded-full bg-white/15 hover:bg-white/25 text-white font-extrabold text-base flex items-center justify-center shrink-0 transition">✕</button>
            </div>
            <div id="partnerModalBody" class="p-4 sm:p-6 overflow-y-auto overscroll-contain flex-1 min-h-0 space-y-4 text-[13px] sm:text-sm text-[#1E293B] break-words"></div>
            <div id="partnerModalFooter" class="px-4 sm:px-6 py-3 border-t border-[#DCE6F2] bg-white shrink-0 pb-[max(0.75rem,env(safe-area-inset-bottom))] flex flex-wrap items-center justify-between gap-2"></div>
        </div>
    </div>

    <div id="evidenceLinksModal" class="hidden fixed inset-0 z-50 bg-[#0A2463]/70 backdrop-blur-sm flex items-end sm:items-center justify-center p-0 sm:p-4">
        <div class="bg-white rounded-t-2xl sm:rounded-2xl max-w-3xl w-full max-h-[92dvh] sm:max-h-[88vh] flex flex-col shadow-2xl border border-[#DCE6F2] overflow-hidden">
            <div class="bg-gradient-to-r from-[#0A2463] to-[#1E56A0] text-white px-4 sm:px-6 py-3.5 sm:py-4 flex items-start justify-between gap-3 shrink-0">
                <div id="evidenceLinksHeader" class="min-w-0 flex-1 break-words"></div>
                <button id="closeEvidenceLinksBtn" type="button" aria-label="Tutup Modal Tautan" class="w-11 h-11 min-w-[44px] min-h-[44px] rounded-full bg-white/15 hover:bg-white/25 text-white font-extrabold text-base flex items-center justify-center shrink-0 transition">✕</button>
            </div>
            <div id="evidenceLinksFilterBar" class="shrink-0 px-4 sm:px-6 py-2.5 bg-[#F8FAFC] border-b border-[#DCE6F2] flex flex-nowrap overflow-x-auto no-scrollbar sm:flex-wrap gap-1.5 items-center"></div>
            <div id="evidenceLinksBody" class="p-4 sm:p-6 overflow-y-auto overscroll-contain flex-1 min-h-0 space-y-3 bg-[#F4F7FA]"></div>
            <div class="px-4 sm:px-6 py-3 border-t border-[#DCE6F2] bg-white shrink-0 pb-[max(0.75rem,env(safe-area-inset-bottom))] flex items-center justify-between gap-2">
                <span id="evidenceLinksFooterNote" class="text-xs font-semibold text-[#475569] truncate">Klik tautan untuk membuka sumber asli di tab baru</span>
                <button type="button" onclick="closeEvidenceLinksModal()" class="min-h-[42px] px-4 py-2 rounded-xl bg-[#0A2463] hover:bg-[#1E56A0] text-white text-xs font-extrabold shrink-0 transition">Tutup</button>
            </div>
        </div>
    </div>

    <div id="evidenceFilesModal" class="hidden fixed inset-0 z-50 bg-[#0A2463]/70 backdrop-blur-sm flex items-end sm:items-center justify-center p-0 sm:p-4">
        <div class="bg-white rounded-t-2xl sm:rounded-2xl max-w-5xl w-full max-h-[92dvh] sm:max-h-[90vh] flex flex-col shadow-2xl border border-[#DCE6F2] overflow-hidden">
            <div class="bg-gradient-to-r from-[#0A2463] to-[#0077B6] text-white px-4 sm:px-6 py-3.5 sm:py-4 flex items-start justify-between gap-3 shrink-0">
                <div id="evidenceFilesHeader" class="min-w-0 flex-1 break-words"></div>
                <button id="closeEvidenceFilesBtn" type="button" aria-label="Tutup Galeri File" class="w-11 h-11 min-w-[44px] min-h-[44px] rounded-full bg-white/15 hover:bg-white/25 text-white font-extrabold text-base flex items-center justify-center shrink-0 transition">✕</button>
            </div>
            <div id="evidenceFilesFilterBar" class="shrink-0 px-4 sm:px-6 py-2.5 bg-[#F8FAFC] border-b border-[#DCE6F2] flex flex-nowrap overflow-x-auto no-scrollbar sm:flex-wrap gap-1.5 items-center"></div>
            <div id="evidenceFilesBody" class="p-3.5 sm:p-6 overflow-y-auto overscroll-contain flex-1 min-h-0 bg-[#F4F7FA]"></div>
            <div class="px-4 sm:px-6 py-3 border-t border-[#DCE6F2] bg-white shrink-0 pb-[max(0.75rem,env(safe-area-inset-bottom))] flex items-center justify-between gap-2">
                <span class="text-xs font-semibold text-[#475569] truncate">Ketuk gambar untuk memperbesar &amp; geser Lightbox</span>
                <button type="button" onclick="closeEvidenceFilesModal()" class="min-h-[42px] px-4 py-2 rounded-xl bg-[#0A2463] hover:bg-[#1E56A0] text-white text-xs font-extrabold shrink-0 transition">Tutup</button>
            </div>
        </div>
    </div>

    <div id="imageLightboxModal" class="hidden fixed inset-0 z-[60] bg-slate-950/95 flex flex-col justify-between p-3 sm:p-6">
        <div class="max-w-6xl w-full mx-auto flex items-center justify-between gap-3 text-white shrink-0">
            <div class="flex items-center gap-2 min-w-0">
                <span id="lightboxTypeBadge" class="px-2.5 py-1 rounded-md bg-[#0096C7]/30 border border-[#00B4D8]/50 text-[#90E0EF] text-xs font-bold truncate"></span>
                <span class="hidden sm:inline text-[11px] text-slate-300">• Geser / panah kiri-kanan untuk navigasi</span>
            </div>
            <button id="closeLightboxBtn" type="button" aria-label="Tutup Lightbox" class="w-11 h-11 min-w-[44px] min-h-[44px] rounded-full bg-white/15 hover:bg-rose-600 text-white font-extrabold text-base flex items-center justify-center shrink-0 transition">✕</button>
        </div>
        <div id="lightboxStage" class="flex-1 flex items-center justify-center my-2 min-h-0 touch-pan-y select-none">
            <img id="lightboxImg" src="" alt="Pratinjau Bukti" class="max-w-full max-h-[58dvh] sm:max-h-[70vh] object-contain rounded-lg shadow-2xl border border-white/10 bg-black/40 pointer-events-none">
        </div>
        <div class="max-w-4xl w-full mx-auto text-white space-y-2.5 shrink-0 pb-[max(0.5rem,env(safe-area-inset-bottom))]">
            <div class="text-center space-y-1 px-1">
                <div id="lightboxCaption" class="text-[13px] sm:text-sm font-semibold text-slate-100 leading-snug break-words"></div>
                <div id="lightboxSourceWrap" class="text-xs text-[#90E0EF] break-all"></div>
            </div>
            <div class="flex flex-wrap items-center justify-center sm:justify-between gap-2 pt-1">
                <div class="flex items-center gap-2 w-full sm:w-auto justify-between sm:justify-start">
                    <button id="lightboxPrevBtn" type="button" class="flex-1 sm:flex-none min-h-[44px] px-3.5 py-2 rounded-xl bg-white/15 hover:bg-white/25 text-white font-bold text-xs inline-flex items-center justify-center gap-1 transition" aria-label="Gambar Sebelumnya">← Sebelumnya</button>
                    <span id="lightboxCounter" class="px-3 py-2 rounded-xl bg-white/10 text-xs font-extrabold tracking-wide text-center min-w-[64px]">1 / 1</span>
                    <button id="lightboxNextBtn" type="button" class="flex-1 sm:flex-none min-h-[44px] px-3.5 py-2 rounded-xl bg-white/15 hover:bg-white/25 text-white font-bold text-xs inline-flex items-center justify-center gap-1 transition" aria-label="Gambar Berikutnya">Berikutnya →</button>
                </div>
                <a id="lightboxOpenOriginal" href="#" target="_blank" rel="noopener noreferrer" class="w-full sm:w-auto min-h-[44px] px-4 py-2 rounded-xl bg-[#0096C7] hover:bg-[#00B4D8] text-white text-xs font-extrabold inline-flex items-center justify-center transition">Buka File Asli ↗</a>
            </div>
        </div>
    </div>

    <script>
        const DASHBOARD_DATA = __DASHBOARD_PAYLOAD_JSON__;
        const partnersData = DASHBOARD_DATA.partners;
        const verifiedLogsData = DASHBOARD_DATA.logs;
        const singleMediaData = DASHBOARD_DATA.singleMedia;
        const evSummary = DASHBOARD_DATA.evidenceSummary || {};
        const logsById = Object.fromEntries(verifiedLogsData.map(l => [l.collabId, l]));
        const partnersById = Object.fromEntries(partnersData.map(p => [p.id, p]));

        document.getElementById('footerTimestamp').textContent = DASHBOARD_DATA.generatedAt;
        const eduTotal = partnersData.filter(p => p.isEducation).length;
        const thinTotal = partnersData.filter(p => p.evidence === 'THIN_SINGLE_SOURCE').length;
        const thinT1Total = partnersData.filter(p => p.evidence === 'THIN_SINGLE_SOURCE' && p.tier === 'Tier 1').length;
        const thinT4Total = partnersData.filter(p => p.evidence === 'THIN_SINGLE_SOURCE' && p.tier !== 'Tier 1').length;
        const totalLinksStat = evSummary.total_evidence_link_instances ?? verifiedLogsData.reduce((s, l) => s + (l.linkCount || 0), 0);
        const totalUniqueUrlsStat = evSummary.unique_evidence_urls ?? 0;
        const totalFilesStat = evSummary.total_evidence_files ?? verifiedLogsData.reduce((s, l) => s + (l.fileCount || 0), 0);
        const visualCovLogsStat = evSummary.collabs_with_visual_files ?? verifiedLogsData.filter(l => (l.fileCount || 0) > 0).length;
        const visualCovPctStat = evSummary.visual_coverage_pct ?? 0;

        document.getElementById('kpiThinCount').textContent = `${thinTotal} Entitas (${thinT1Total} Tier 1)`;
        document.getElementById('kpiTotalEvidenceLinks').textContent = totalLinksStat;
        document.getElementById('kpiUniqueUrls').textContent = totalUniqueUrlsStat;
        document.getElementById('kpiTotalEvidenceFiles').textContent = totalFilesStat;
        document.getElementById('kpiVisualCoverage').textContent = `${visualCovLogsStat}/${verifiedLogsData.length} (${visualCovPctStat}%)`;
        document.getElementById('chartThinDesc').textContent = `Menunjukkan mayoritas mitra terverifikasi multi-sumber sekaligus menandai transparan ${thinTotal} entitas berbukti tipis (THIN_SINGLE_SOURCE: ${thinT1Total} Tier 1 + ${thinT4Total} Tier 4A).`;

        document.getElementById('nodeMetricEdu').textContent = `${eduTotal} Kampus & Sekolah`;
        document.querySelectorAll('.cnt-all').forEach(el => el.textContent = partnersData.length);
        document.querySelectorAll('.cnt-t1').forEach(el => el.textContent = partnersData.filter(p => p.tier === 'Tier 1').length);
        document.querySelectorAll('.cnt-t2').forEach(el => el.textContent = partnersData.filter(p => p.tier === 'Tier 2').length);
        document.querySelectorAll('.cnt-t3').forEach(el => el.textContent = partnersData.filter(p => p.tier === 'Tier 3').length);
        document.querySelectorAll('.cnt-t4a').forEach(el => el.textContent = partnersData.filter(p => p.tier === 'Tier 4A').length);
        document.querySelectorAll('.cnt-edu').forEach(el => el.textContent = eduTotal);
        document.querySelectorAll('.cnt-thin').forEach(el => el.textContent = thinTotal);

        function escHtml(str) {
            return String(str ?? '')
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;');
        }

        const FILE_TYPE_PRIORITY = {
            'Foto Dokumentasi': 0,
            'Poster/Flyer': 1,
            'Halaman PDF': 2,
            'Screenshot Berita': 3,
            'Screenshot Sosmed': 4,
            'Screenshot Video/Web': 5
        };

        const tierMonogramGradient = {
            'Tier 1': 'from-[#0A2463] to-[#1E56A0]',
            'Tier 2': 'from-[#0369A1] to-[#0096C7]',
            'Tier 3': 'from-[#C2410C] to-[#EA580C]',
            'Tier 4A': 'from-[#5B21B6] to-[#7C3AED]'
        };

        function getPartnerInitials(name) {
            const cleaned = String(name || 'MT').replace(/[^A-Za-z0-9\s]/g, ' ').trim();
            const rawWords = cleaned.split(/\s+/).filter(Boolean);
            const stop = new Set(['yayasan', 'pengurus', 'provinsi', 'kementerian', 'pusat', 'dinas', 'uptd', 'komunitas', 'penerbit', 'majelis', 'dan', 'di']);
            const meaningful = rawWords.filter(w => !stop.has(w.toLowerCase()));
            const pool = meaningful.length >= 2 ? meaningful : rawWords;
            if (pool.length >= 2) {
                return (pool[0][0] + pool[1][0]).toUpperCase();
            }
            const single = pool[0] || 'MT';
            const caps = single.replace(/[^A-Z]/g, '');
            if (caps.length >= 2) return caps.slice(0, 2);
            return single.slice(0, 2).toUpperCase();
        }

        function renderPartnerLogo(partner, sizeMode = 'card') {
            const p = partner || { name: 'Mitra YCIST', tier: 'Tier 1', logoPath: null };
            const grad = tierMonogramGradient[p.tier] || tierMonogramGradient['Tier 1'];
            const initials = escHtml(getPartnerInitials(p.name));
            const sizeCls = sizeMode === 'modal'
                ? 'w-14 h-14 sm:w-16 sm:h-16 rounded-2xl'
                : (sizeMode === 'mini' ? 'w-8 h-8 rounded-lg' : 'w-12 h-12 rounded-xl');
            const padCls = sizeMode === 'modal' ? 'p-2 shadow-md ring-2 ring-white/25' : (sizeMode === 'mini' ? 'p-1 border border-slate-200' : 'p-1.5 border border-slate-200/80 shadow-sm');
            const monoText = sizeMode === 'modal' ? 'text-lg sm:text-xl ring-2 ring-white/30 shadow-md' : (sizeMode === 'mini' ? 'text-[10px]' : 'text-sm shadow-sm ring-1 ring-black/5');

            if (p.logoPath) {
                return `<div class="${sizeCls} bg-white ${padCls} flex items-center justify-center shrink-0 overflow-hidden"><img src="${escHtml(p.logoPath)}" alt="Logo ${escHtml(p.name)}" loading="lazy" decoding="async" class="w-full h-full object-contain"></div>`;
            }
            return `<div class="${sizeCls} bg-gradient-to-br ${grad} text-white font-extrabold tracking-wide ${monoText} flex items-center justify-center shrink-0" aria-label="Monogram ${escHtml(p.name)}">${initials}</div>`;
        }

        function getBestCollabThumbs(collabId, limit = 4) {
            const files = (logsById[collabId]?.evidenceFiles) || [];
            if (!files.length) return { thumbs: [], total: 0 };
            const ranked = files.map((file, origIdx) => ({
                file,
                origIdx,
                prio: FILE_TYPE_PRIORITY[file.file_type] ?? 9
            }));
            ranked.sort((a, b) => (a.prio - b.prio) || (a.origIdx - b.origIdx));
            return { thumbs: ranked.slice(0, limit), total: files.length };
        }

        function getPartnerPreviewStrip(partner, limit = 3) {
            const collabs = [...(partner.collaborations || [])].sort(
                (a, b) => (b.dateSortKey || '').localeCompare(a.dateSortKey || '') || b.collabId.localeCompare(a.collabId)
            );
            const seenPaths = new Set();
            const uniqueItems = [];
            let totalLinks = 0;

            collabs.forEach(c => {
                totalLinks += (c.linkCount || 0);
                const files = (logsById[c.collabId]?.evidenceFiles) || [];
                files.forEach((file, origIdx) => {
                    if (!file.relative_path || seenPaths.has(file.relative_path)) return;
                    seenPaths.add(file.relative_path);
                    uniqueItems.push({
                        file,
                        collabId: c.collabId,
                        origIdx,
                        dateSortKey: c.dateSortKey || '',
                        prio: FILE_TYPE_PRIORITY[file.file_type] ?? 9
                    });
                });
            });

            uniqueItems.sort((a, b) =>
                (a.prio - b.prio) || b.dateSortKey.localeCompare(a.dateSortKey) || (a.origIdx - b.origIdx)
            );
            return {
                thumbs: uniqueItems.slice(0, limit),
                totalFiles: uniqueItems.length,
                totalLinks,
                extraCount: Math.max(0, uniqueItems.length - limit)
            };
        }

        function openCollabLightboxAt(collabId, origIdx, evt) {
            if (evt) {
                evt.stopPropagation();
                evt.preventDefault();
            }
            const log = logsById[collabId];
            if (!log || !log.evidenceFiles || !log.evidenceFiles.length) return;
            activeEvidenceCollabId = collabId;
            activeFileTypeFilter = 'ALL';
            currentGalleryFiles = log.evidenceFiles;
            openLightbox(origIdx);
        }

        function wrapLabel(str, maxLen = 16) {
            if (!str || str.length <= maxLen) return str;
            const words = str.split(' ');
            const lines = [];
            let cur = '';
            words.forEach(w => {
                if ((cur + ' ' + w).trim().length <= maxLen) cur = (cur + ' ' + w).trim();
                else { if (cur) lines.push(cur); cur = w; }
            });
            if (cur) lines.push(cur);
            return lines;
        }

        const calibrationPillars = [
            { num: '01', title: 'Nihil Sponsor Komersial & CSR', tag: 'Independensi Dana', desc: 'Tidak ditemukan sponsor komersial atau CSR korporasi dalam kolaborasi YCIST; pendanaan bertumpu pada filantropi, hibah kompetitif, dan sinergi lembaga publik.' },
            { num: '02', title: 'Hiatus 21 Bulan (Nov 2021–Jul 2023)', tag: 'Akurasi Kronologi', desc: '0 aktivitas publik YCIST sepanjang 2022 bukan bug scraping (520/520 post IG terverifikasi). Program 2022 dijalankan melalui induk YPSIM & pendirian USTB (7 log Tier 4A).' },
            { num: '03', title: 'PAABS 1990 (YPSIM) vs YCIST 2019', tag: 'Pemisahan Entitas', desc: 'Capaian >6.299 anak asuh & >Rp27 miliar sejak 1990 merupakan sejarah ekosistem YPSIM, dipisahkan tegas dari kolaborasi langsung YCIST (berdiri 25 September 2019).' },
            { num: '04', title: `Transparansi ${thinTotal} Bukti Tipis + Sanitasi`, tag: 'Zero Fabrication', desc: `${thinT1Total} entitas Tier 1 (plus ${thinT4Total} Tier 4A) dilabeli terbuka sebagai THIN_SINGLE_SOURCE pasca-kalibrasi ${totalLinksStat} link & ${totalFilesStat} berkas visual. Seluruh tautan pribadi disanitasi (0 kebocoran).` }
        ];

        document.getElementById('calibrationPillarGrid').innerHTML = calibrationPillars.map(item => `
            <div class="rounded-xl bg-[#F0F5FA] border border-[#DCE6F2] p-5 flex flex-col justify-between">
                <div>
                    <div class="flex items-center justify-between mb-2.5">
                        <span class="text-xs font-extrabold px-2.5 py-0.5 rounded-md bg-[#0A2463] text-white">Pilar ${item.num}</span>
                        <span class="text-[11px] font-bold text-[#1E56A0]">${item.tag}</span>
                    </div>
                    <h4 class="font-extrabold text-[#0F172A] text-sm mb-1.5">${item.title}</h4>
                    <p class="text-xs text-[#334155] leading-relaxed">${item.desc}</p>
                </div>
            </div>
        `).join('');

        const ecosystemClusters = {
            core: {
                badge: 'Poros Inti • Tier 1 Langsung',
                title: 'Mitra Strategis Inti YCIST + YPSIM + USTB',
                metric: `${DASHBOARD_DATA.tierSummary.scope_a_tier1_ycist_core.partners} Mitra • ${DASHBOARD_DATA.tierSummary.scope_a_tier1_ycist_core.collaborations} Log`,
                summary: 'Mencakup seluruh 28 mitra operasional & strategis atas nama langsung YCIST (atau 25 kelompok bila Centre for RISE, Sustainability Living Lab, dan Healing Space diagregasikan di bawah parent_entity Universitas Satya Terra Bhinneka).',
                points: [
                    'Awal kerja sama tercatat sejak 2020-10-24 (MIMPI Movement) hingga 2026-10-03 (World Mental Health Day).',
                    'YPSIM memakai domain aktif terverifikasi https://ypsim.com dan mempertahankan GM-04 Kontribusi Awardee 2026 yang disanitasi.',
                    'USTB awal_kerja_sama dimajukan menjadi 2023-08-09 (#IMPACTFULYOUTH) + log PKKMB Sep 2023.'
                ],
                targetFilter: 'Tier 1'
            },
            ngo_youth: {
                badge: 'Filantropi, Hibah & Pemuda • Tier 1',
                title: 'Jaringan Filantropi Nasional & Komunitas Muda',
                metric: 'NGO, Diaspora & Pionir 2020–2021',
                summary: 'Meliputi pemberi hibah nasional Indika Foundation (IFIG 2024 & GDA 2025), pelopor 2020–2021 (Aequum Health, KCL ASEAN Society, NIF, SabangMerauke, INKI), hingga PeaceGen, Campaign.com, Beneran Indonesia, dan Climate-U.',
                points: [
                    'Indika Foundation memuat bukti lintas 2024–2026 atas nama YCIST (awal=2024-03), terpisah dari hibah YPSIM 2022 Chatbot Bineka 2.0 (Tier 4A).',
                    'KCL ASEAN Society naik menjadi MODERATE_DUAL_SOURCE setelah verifikasi pos langsung @kclseasoc (Sea of Change Episode 6).',
                    'Mencatat jujur status THIN_SINGLE_SOURCE bagi SabangMerauke dan Climate-U.'
                ],
                targetFilter: 'NGO_PHILANTHROPY'
            },
            state: {
                badge: 'Negara, Legislatif & Olahraga • Tier 1',
                title: 'Sinergi Kebijakan, Kementerian, & Keolahragaan',
                metric: 'DPR RI, MPR RI, Kementerian & PERBASI',
                summary: 'Melibatkan Komisi X DPR RI (2020–2026), MPR RI, Kemenpora RI (2023 & 2026), Pusdatin Kemendikdasmen (Harmony Cards & PTP Connect 2024), Diktisaintek Berdampak, Disbudparekraf & Museum Sumut, serta PERBASI Sumut.',
                points: [
                    'Pusdatin mengundang YCIST sebagai narasumber praktisi pada PTP Connect 2024 (18–20 Nov 2024).',
                    'Kemenpora RI bersama Komisi X DPR RI dan PERBASI Sumut berkolaborasi sejak Public Speaking 2023 hingga GEMAR Basket 3x3 2026.'
                ],
                targetFilter: 'STATE_SPORT'
            },
            education: {
                badge: 'Simpul Pendidikan Lintas Tier (1, 2 & 3)',
                title: 'Seluruh Kampus & Sekolah dalam Ekosistem YCIST',
                metric: `${partnersData.filter(p => p.isEducation).length} Institusi Pendidikan`,
                summary: 'Filter khusus Simpul Pendidikan yang menampilkan SELURUH perguruan tinggi dan sekolah mitra tanpa terpotong: USTB beserta 3 sub-unitnya, YPSIM, UNIMED, USU, UMI, SMP IT Khairul Imam, SMA Muhammadiyah 02, serta ke-5 SMA pemenang Basket 3x3.',
                points: [
                    'Tier 1: USTB, Centre for RISE USTB, SLL USTB, Healing Space USTB, YPSIM, SMP IT Khairul Imam, SMA Muhammadiyah 02.',
                    'Tier 2: UNIMED (Dedi Andriansyah SINTA 6997950), USU (kampus studi beasiswa), UMI (Buku Impact Collaboration 2025 PDF p. 11 / hal. 18–19).',
                    'Tier 3: SMA Negeri 8, SMA Negeri 13, SMA Negeri 1, Kingston School, dan PrimeOne School Medan.'
                ],
                targetFilter: 'EDUCATION_ALL'
            },
            media: {
                badge: 'Diseminasi Pers • Tier 3 + Lampiran',
                title: '5 Media Liputan Berulang & 7 Kanal Tunggal Terpisah',
                metric: '5 Portal Berulang (13 Liputan) + 7 Tunggal',
                summary: 'Analisadaily.com (3), RMOLSUMUT.ID (3), iNewsMedan.id (2), LensaMedan (3), dan Kitakini News (2) tercatat sebagai Tier 3. Tujuh kanal peliputan tunggal (Armadaberita, Gesuri, Waspada, Prosumut, Hetanews, Kuliahan, Kompasiana) ditempatkan pada tab lampiran khusus.',
                points: [
                    'Menjaga skor intensitas kemitraan utama tetap objektif dan mencegah duplikasi dengan artikel blog Kompasiana.',
                    'Kesalahan homonim Kutipan #73 (domain program eksternal non-YCIST) telah dibuang bersih.'
                ],
                targetFilter: 'Tier 3'
            },
            tier4a: {
                badge: 'Ekosistem Saudara 2022 • Tier 4A',
                title: 'Jejaring Pendidikan & Sosial YPSIM / USTB (2022)',
                metric: '5 Mitra Baru + 1 Log Indika • Total 7 Log 2022',
                summary: 'Menjawab periode hiatus YCIST 2022 dengan mendokumentasikan 7 inisiatif pendidikan dan kemanusiaan di bawah YPSIM & pendirian USTB, sementara jalur legislatif PAMAS DPR RI (C-03, C-08) hanya dicatat di AUDIT_LOG.md.',
                points: [
                    'Kemendikbudristek RI (gabungan BSKAP studi Profil Pelajar Pancasila Jan 2022 & SK Pendirian USTB No. 601/E/O/2022 Agu 2022).',
                    'Lions Club Medan Lestari (444 kacamata gratis), Komunitas ARMY Medan (santunan yatim), Tanoto Foundation (pelatihan guru/kepsek), dan Penerbit Buku Kompas.',
                    'C-01: Indika Foundation Chatbot Bineka 2.0 (2022) terhubung ke YPSIM tanpa menggeser awal kemitraan langsung Indika–YCIST (2024-03).'
                ],
                targetFilter: 'Tier 4A'
            }
        };

        function renderEcosystemPanel(key) {
            const data = ecosystemClusters[key];
            const panel = document.getElementById('ecosystemDetailPanel');
            panel.innerHTML = `
                <div>
                    <div class="flex items-center justify-between gap-2 mb-3">
                        <span class="text-xs font-extrabold uppercase tracking-wider text-[#90E0EF]">${escHtml(data.badge)}</span>
                        <span class="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-white/15 text-white">${escHtml(data.metric)}</span>
                    </div>
                    <h3 class="text-xl font-extrabold text-white leading-snug">${escHtml(data.title)}</h3>
                    <p class="text-xs sm:text-sm text-[#E0F2FE] mt-2.5 leading-relaxed">${escHtml(data.summary)}</p>
                    <div class="mt-4 pt-4 border-t border-white/15 space-y-2">
                        <div class="text-xs font-extrabold uppercase tracking-wider text-[#FFB703]">Fakta Terverifikasi:</div>
                        ${data.points.map(pt => `
                            <div class="flex items-start gap-2 text-xs text-[#F8FAFC] leading-relaxed">
                                <span class="text-[#90E0EF] font-bold mt-0.5">✓</span>
                                <span>${escHtml(pt)}</span>
                            </div>
                        `).join('')}
                    </div>
                </div>
                <div class="mt-6 pt-4 border-t border-white/15 flex items-center justify-between gap-2">
                    <span class="text-[11px] text-[#CAF0F8]">Saring langsung entitas simpul ini</span>
                    <button onclick="openDirectoryWithFilter('${data.targetFilter}')" class="px-3.5 py-2 rounded-lg bg-[#00B4D8] hover:bg-[#0096C7] text-[#0A2463] font-extrabold text-xs transition shadow-sm">
                        Buka di Direktori →
                    </button>
                </div>
            `;
        }

        document.querySelectorAll('.eco-node').forEach(node => {
            node.addEventListener('click', function() {
                document.querySelectorAll('.eco-node').forEach(n => n.classList.remove('active-node'));
                this.classList.add('active-node');
                renderEcosystemPanel(this.getAttribute('data-node'));
            });
        });
        renderEcosystemPanel('core');

        const isMobileViewport = () => window.innerWidth < 768;

        // Chart 1: Tier Donut
        const tierOrder = ['Tier 1', 'Tier 2', 'Tier 3', 'Tier 4A'];
        const tierCounts = tierOrder.map(t => partnersData.filter(p => p.tier === t).length);
        const clusterDonutChart = new Chart(document.getElementById('clusterDonutChart').getContext('2d'), {
            type: 'doughnut',
            data: {
                labels: [
                    'Tier 1: Mitra Inti YCIST',
                    'Tier 2: Kampus Studi & Pakar',
                    'Tier 3: Sekolah & Media Berulang',
                    'Tier 4A: Ekosistem YPSIM 2022'
                ].map(l => wrapLabel(l, 18)),
                datasets: [{
                    data: tierCounts,
                    backgroundColor: ['#0A2463', '#0096C7', '#FF6B35', '#7C3AED'],
                    borderColor: '#FFFFFF',
                    borderWidth: 3,
                    hoverOffset: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '56%',
                plugins: {
                    legend: {
                        position: isMobileViewport() ? 'bottom' : 'right',
                        labels: {
                            boxWidth: 12,
                            padding: isMobileViewport() ? 10 : 14,
                            font: { family: 'Inter', size: isMobileViewport() ? 10 : 11, weight: '600' },
                            color: '#1E293B'
                        }
                    }
                }
            }
        });

        // Chart 2: Evidence Strength Bar
        const evLabels = ['STRONG_MULTI_SOURCE', 'MODERATE_DUAL_SOURCE', 'THIN_SINGLE_SOURCE'];
        const evReadable = ['Bukti Kuat Multi-Kanal', 'Bukti Moderat (2 Kanal)', 'Bukti Tipis (Tunggal/Terbatas)'];
        const evValues = evLabels.map(k => DASHBOARD_DATA.evidenceCounts[k] || 0);
        const formalityBarChart = new Chart(document.getElementById('formalityBarChart').getContext('2d'), {
            type: 'bar',
            data: {
                labels: evReadable.map(l => wrapLabel(l, 16)),
                datasets: [{
                    label: 'Jumlah Entitas (N = 46)',
                    data: evValues,
                    backgroundColor: ['#0A2463', '#0096C7', '#F59E0B'],
                    borderRadius: 8,
                    barThickness: isMobileViewport() ? 32 : 44
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, grid: { color: '#E6EEF8' }, ticks: { font: { size: isMobileViewport() ? 10 : 11 } } },
                    x: { grid: { display: false }, ticks: { font: { size: isMobileViewport() ? 10 : 11, weight: '600' } } }
                },
                plugins: { legend: { display: false } }
            }
        });

        // Chart 3: Partner Intensity Horizontal Bar
        const sortedAll = [...partnersData].sort((a, b) => b.logs - a.logs || a.name.localeCompare(b.name));
        const tierBarColor = t => t === 'Tier 1' ? '#0A2463' : (t === 'Tier 2' ? '#0096C7' : (t === 'Tier 3' ? '#FF6B35' : '#7C3AED'));
        let currentIntensityMode = 'top12';
        const formatIntensityLabel = (name, mode) => {
            const mob = isMobileViewport();
            const maxLen = mob ? 19 : (mode === 'top12' ? 24 : 34);
            if (mode === 'top12') return wrapLabel(name.length > 30 && mob ? name.slice(0, 28) + '…' : name, maxLen);
            return name.length > maxLen ? name.slice(0, maxLen - 2) + '…' : name;
        };
        const top12 = sortedAll.slice(0, 12);
        const intensityChart = new Chart(document.getElementById('intensityBarChart').getContext('2d'), {
            type: 'bar',
            data: {
                labels: top12.map(p => formatIntensityLabel(p.name, 'top12')),
                datasets: [{
                    label: 'Jumlah Log Terverifikasi',
                    data: top12.map(p => p.logs),
                    backgroundColor: top12.map(p => tierBarColor(p.tier)),
                    borderRadius: 5,
                    barThickness: isMobileViewport() ? 14 : 18
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { beginAtZero: true, ticks: { stepSize: 1, font: { size: isMobileViewport() ? 10 : 11 } } },
                    y: { ticks: { font: { size: isMobileViewport() ? 10 : 11, weight: '600' }, color: '#0F172A', autoSkip: false } }
                },
                plugins: { legend: { display: false } }
            }
        });

        function updateIntensityMode(mode) {
            currentIntensityMode = mode;
            const mob = isMobileViewport();
            const container = document.getElementById('intensityContainer');
            const subset = mode === 'top12' ? sortedAll.slice(0, 12) : (mode === 'tier1' ? sortedAll.filter(p => p.tier === 'Tier 1') : sortedAll);
            container.style.height = mode === 'top12' ? (mob ? '360px' : '390px') : (mode === 'tier1' ? (mob ? '620px' : '680px') : (mob ? '980px' : '1060px'));
            intensityChart.data.labels = subset.map(p => formatIntensityLabel(p.name, mode));
            intensityChart.data.datasets[0].data = subset.map(p => p.logs);
            intensityChart.data.datasets[0].backgroundColor = subset.map(p => tierBarColor(p.tier));
            intensityChart.data.datasets[0].barThickness = mob ? (mode === 'top12' ? 14 : 11) : (mode === 'top12' ? 18 : 14);
            intensityChart.options.scales.x.ticks.font.size = mob ? 10 : 11;
            intensityChart.options.scales.y.ticks.font.size = mob ? 10 : 11;
            setTimeout(() => intensityChart.resize(), 30);
            intensityChart.update();

            ['btnTop12', 'btnTier1Only', 'btnAll46'].forEach(id => {
                const el = document.getElementById(id);
                const on = (id === 'btnTop12' && mode === 'top12') || (id === 'btnTier1Only' && mode === 'tier1') || (id === 'btnAll46' && mode === 'all');
                el.classList.toggle('bg-[#1E56A0]', on);
                el.classList.toggle('text-white', on);
                el.classList.toggle('text-[#475569]', !on);
            });
        }
        document.getElementById('btnTop12').addEventListener('click', () => updateIntensityMode('top12'));
        document.getElementById('btnTier1Only').addEventListener('click', () => updateIntensityMode('tier1'));
        document.getElementById('btnAll46').addEventListener('click', () => updateIntensityMode('all'));

        // Chart 4: Yearly Trajectory (2020-2026 Dual Series)
        const yrs = ['2020', '2021', '2022', '2023', '2024', '2025', '2026'];
        const trajectoryChart = new Chart(document.getElementById('trajectoryLineChart').getContext('2d'), {
            type: 'line',
            data: {
                labels: yrs,
                datasets: [
                    {
                        label: 'Log Langsung YCIST (Tier 1–3)',
                        data: yrs.map(y => (DASHBOARD_DATA.yearly[y] || {}).ycist_direct_total || 0),
                        borderColor: '#0A2463',
                        backgroundColor: 'rgba(0, 150, 199, 0.16)',
                        borderWidth: 3,
                        pointBackgroundColor: '#FF6B35',
                        pointRadius: isMobileViewport() ? 4 : 5,
                        fill: true,
                        tension: 0.3
                    },
                    {
                        label: 'Ekosistem YPSIM/USTB (Tier 4A)',
                        data: yrs.map(y => (DASHBOARD_DATA.yearly[y] || {})['Tier 4A'] || 0),
                        borderColor: '#7C3AED',
                        borderDash: [5, 4],
                        borderWidth: 2.5,
                        pointBackgroundColor: '#7C3AED',
                        pointRadius: isMobileViewport() ? 4 : 5,
                        fill: false,
                        tension: 0.2
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, grid: { color: '#E6EEF8' }, ticks: { font: { size: isMobileViewport() ? 10 : 11 } } },
                    x: { grid: { display: false }, ticks: { font: { size: isMobileViewport() ? 10 : 11 } } }
                },
                plugins: { legend: { position: 'bottom', labels: { boxWidth: 12, font: { size: isMobileViewport() ? 10 : 11, weight: '600' } } } }
            }
        });

        // Plotly WebGL Strategic Matrix (2020-2026 + Axis Mode Toggle + Collision-Free Deterministic Jitter + Mobile Scroll Safety)
        let matrixAxisMode = 'last';
        let plotlyClickBound = false;

        function renderPlotlyStrategicMatrix(mode = matrixAxisMode) {
            matrixAxisMode = mode;
            const mob = isMobileViewport();
            const tierMeta = {
                'Tier 1': { label: 'Tier 1: Mitra Inti YCIST', color: '#0A2463', yBias: 0.08 },
                'Tier 2': { label: 'Tier 2: Kampus Studi & Pakar', color: '#0096C7', yBias: -0.08 },
                'Tier 3': { label: 'Tier 3: Sekolah & Media Berulang', color: '#FF6B35', yBias: 0.14 },
                'Tier 4A': { label: 'Tier 4A: Ekosistem YPSIM 2022', color: '#7C3AED', yBias: -0.14 }
            };

            const xField = mode === 'last' ? 'lastYear' : 'startYear';
            const buckets = {};
            partnersData.forEach(p => {
                const key = `${p[xField]}_${p.logs}`;
                if (!buckets[key]) buckets[key] = [];
                buckets[key].push(p);
            });
            const coords = {};
            Object.values(buckets).forEach(list => {
                const n = list.length;
                const cols = Math.ceil(Math.sqrt(n));
                list.forEach((p, i) => {
                    const baseX = p[xField];
                    if (n === 1) {
                        coords[p.id] = { x: baseX, y: p.logs + (tierMeta[p.tier]?.yBias || 0) };
                    } else {
                        const row = Math.floor(i / cols);
                        const col = i % cols;
                        const rowsTot = Math.ceil(n / cols);
                        const dx = (col - (cols - 1) / 2) * 0.11;
                        const dy = (row - (rowsTot - 1) / 2) * 0.18 + (tierMeta[p.tier]?.yBias || 0) * 0.4;
                        coords[p.id] = { x: +(baseX + dx).toFixed(3), y: +(p.logs + dy).toFixed(3) };
                    }
                });
            });

            const traces = Object.keys(tierMeta).map(tKey => {
                const items = partnersData.filter(p => p.tier === tKey);
                return {
                    type: 'scattergl',
                    mode: 'markers',
                    name: tierMeta[tKey].label,
                    x: items.map(p => coords[p.id].x),
                    y: items.map(p => coords[p.id].y),
                    customdata: items.map(p => p.id),
                    text: items.map(p =>
                        `<b>${p.name}</b>` +
                        (p.parentEntity ? `<br><i>Sub-unit dari: ${p.parentEntity}</i>` : '') +
                        `<br>Tier: ${p.tier} (${p.connector})` +
                        `<br>Tahun Awal: ${p.start} • Kolaborasi Terakhir: ${p.lastCollab}` +
                        `<br>Rentang: ${p.collabRange} • Status: ${p.activityStatus}` +
                        `<br>Total Log: ${p.logs} • Bukti: ${p.evidence}`
                    ),
                    hoverinfo: 'text',
                    marker: {
                        size: items.map(p => (mob ? 10 + p.logs * 2.0 : 13 + p.logs * 2.8)),
                        color: tierMeta[tKey].color,
                        opacity: 0.88,
                        line: { color: '#FFFFFF', width: 1.5 }
                    }
                };
            });

            const layout = {
                autosize: true,
                dragmode: mob ? false : 'zoom',
                margin: mob ? { l: 42, r: 12, t: 16, b: 82 } : { l: 55, r: 20, t: 25, b: 65 },
                paper_bgcolor: '#FFFFFF',
                plot_bgcolor: '#F8FAFC',
                font: { family: 'Inter, sans-serif', color: '#1E293B', size: mob ? 10 : 12 },
                xaxis: {
                    title: {
                        text: mode === 'last'
                            ? 'Tahun Kolaborasi Terakhir Terverifikasi (2020–2026)'
                            : 'Tahun Awal Keterkaitan Terverifikasi (2020–2026)',
                        font: { size: mob ? 10 : 12 }
                    },
                    tickvals: [2020, 2021, 2022, 2023, 2024, 2025, 2026],
                    range: [2019.4, 2026.6],
                    gridcolor: '#E2E8F0',
                    zeroline: false
                },
                yaxis: {
                    title: { text: 'Jumlah Log Terverifikasi', font: { size: mob ? 10 : 12 } },
                    tickvals: [1, 2, 3, 4, 5, 6, 8, 9],
                    range: [0.2, 9.8],
                    gridcolor: '#E2E8F0',
                    zeroline: false
                },
                shapes: [{
                    type: 'rect', xref: 'x', yref: 'paper',
                    x0: 2021.75, x1: 2022.45, y0: 0, y1: 1,
                    fillcolor: 'rgba(124, 58, 237, 0.07)', line: { width: 0 }
                }],
                annotations: [{
                    x: 2022.1, y: 9.3, xref: 'x', yref: 'y',
                    text: 'Hiatus YCIST 2022<br>(Diisi Tier 4A YPSIM)',
                    showarrow: false, font: { size: mob ? 9 : 10, color: '#5B21B6' }
                }],
                legend: { orientation: 'h', y: mob ? -0.28 : -0.22, x: 0, font: { size: mob ? 9.5 : 11 } },
                hoverlabel: { bgcolor: '#0A2463', font: { color: '#FFFFFF', size: 12 } }
            };

            const gd = document.getElementById('plotlyStrategicMatrix');
            Plotly.react(gd, traces, layout, { responsive: true, displayModeBar: false, scrollZoom: false });
            if (!plotlyClickBound) {
                gd.on('plotly_click', function(data) {
                    const pt = data.points && data.points[0];
                    if (pt && pt.customdata) openPartnerModal(pt.customdata);
                });
                plotlyClickBound = true;
            }

            const titleEl = document.getElementById('plotlyMatrixTitle');
            const noteEl = document.getElementById('plotlyMatrixNote');
            const btnLast = document.getElementById('btnMatrixLastYear');
            const btnStart = document.getElementById('btnMatrixStartYear');
            if (mode === 'last') {
                titleEl.textContent = 'Matriks Strategis: Tahun Kolaborasi Terakhir (2020–2026) vs Frekuensi Log';
                noteEl.innerHTML = '<strong>Cara Membaca (Mode Tahun Kolaborasi Terakhir):</strong> Mitra di kolom <strong>2025–2026</strong> adalah yang paling aktif terkini bersama YCIST (24 mitra tercatat aktif hingga 2026), sedangkan titik di sisi kiri menandakan mitra historis atau periode awal.';
            } else {
                titleEl.textContent = 'Matriks Strategis: Tahun Awal Relasi (2020–2026) vs Frekuensi Log';
                noteEl.innerHTML = '<strong>Cara Membaca (Mode Tahun Awal Relasi):</strong> Menampilkan kapan kerja sama pertama kali terbentuk sejak 2020 hingga 2026 (mitra berlog banyak di kiri menandakan kelangsungan jangka panjang lintas tahun).';
            }
            [btnLast, btnStart].forEach(b => {
                const isActive = (b === btnLast && mode === 'last') || (b === btnStart && mode === 'start');
                b.classList.toggle('bg-[#1E56A0]', isActive);
                b.classList.toggle('text-white', isActive);
                b.classList.toggle('shadow-sm', isActive);
                b.classList.toggle('text-[#475569]', !isActive);
            });
        }
        renderPlotlyStrategicMatrix('last');
        document.getElementById('btnMatrixLastYear').addEventListener('click', () => renderPlotlyStrategicMatrix('last'));
        document.getElementById('btnMatrixStartYear').addEventListener('click', () => renderPlotlyStrategicMatrix('start'));

        let resizeDebounceTimer = null;
        window.addEventListener('resize', () => {
            clearTimeout(resizeDebounceTimer);
            resizeDebounceTimer = setTimeout(() => {
                const mob = isMobileViewport();
                clusterDonutChart.options.plugins.legend.position = mob ? 'bottom' : 'right';
                clusterDonutChart.options.plugins.legend.labels.font.size = mob ? 10 : 11;
                clusterDonutChart.options.plugins.legend.labels.padding = mob ? 10 : 14;
                clusterDonutChart.update();

                formalityBarChart.data.datasets[0].barThickness = mob ? 32 : 44;
                formalityBarChart.options.scales.x.ticks.font.size = mob ? 10 : 11;
                formalityBarChart.options.scales.y.ticks.font.size = mob ? 10 : 11;
                formalityBarChart.update();

                trajectoryChart.options.scales.x.ticks.font.size = mob ? 10 : 11;
                trajectoryChart.options.scales.y.ticks.font.size = mob ? 10 : 11;
                trajectoryChart.options.plugins.legend.labels.font.size = mob ? 10 : 11;
                trajectoryChart.update();

                updateIntensityMode(currentIntensityMode);
                renderPlotlyStrategicMatrix(matrixAxisMode);
                Plotly.Plots.resize(document.getElementById('plotlyStrategicMatrix'));
            }, 180);
        });

        // Interactive Directory State
        let activeView = 'profiles';
        let selectedProfileFilter = 'ALL';
        let selectedLastYear = 'ALL';
        let selectedIdTrail = 'ALL';
        let selectedProfileSort = 'last_desc';
        let selectedLogTier = 'ALL';
        let selectedLogIdTrail = 'ALL';
        let selectedYear = 'ALL';
        let selectedLogSort = 'desc';
        let searchKeyword = '';

        const ID_TYPE_ORDER = ['IG_RESMI_COLLAB', 'IG_TAGGED_MENTION', 'MEDIA_WEB_EKSPLISIT', 'JEJARING_EKOSISTEM'];
        const ID_TYPE_META = {
            'IG_RESMI_COLLAB': {
                icon: '📸',
                shortLabel: 'IG Resmi / Collab',
                fullLabel: 'IG Resmi / Collab YCIST',
                lightCls: 'bg-indigo-50 text-indigo-800 border-indigo-200',
                darkHeaderCls: 'bg-indigo-400/25 text-indigo-100 border-indigo-300/40'
            },
            'IG_TAGGED_MENTION': {
                icon: '🏷️',
                shortLabel: 'IG Tagged',
                fullLabel: 'IG Tagged / Mention YCIST',
                lightCls: 'bg-sky-50 text-sky-800 border-sky-200',
                darkHeaderCls: 'bg-sky-400/25 text-sky-100 border-sky-300/40'
            },
            'MEDIA_WEB_EKSPLISIT': {
                icon: '📰',
                shortLabel: 'Berita / Web',
                fullLabel: 'Berita / Web Sebut YCIST',
                lightCls: 'bg-teal-50 text-teal-800 border-teal-200',
                darkHeaderCls: 'bg-teal-400/25 text-teal-100 border-teal-300/40'
            },
            'JEJARING_EKOSISTEM': {
                icon: '🏛️',
                shortLabel: 'Jejaring Ekosistem',
                fullLabel: 'Jejaring Ekosistem / Arsip',
                lightCls: 'bg-amber-50 text-amber-800 border-amber-200',
                darkHeaderCls: 'bg-amber-400/25 text-amber-100 border-amber-300/40'
            }
        };
        const INTERACTION_TYPE_META = {
            'Pos Resmi / Collab IG YCIST': { icon: '📸', cls: 'bg-indigo-50 text-indigo-800 border-indigo-200' },
            'IG Tagged / Mention YCIST': { icon: '🏷️', cls: 'bg-sky-50 text-sky-800 border-sky-200' },
            'Pos Sosmed Mitra': { icon: '📱', cls: 'bg-fuchsia-50 text-fuchsia-800 border-fuchsia-200' },
            'Berita / Web Sebut YCIST': { icon: '📰', cls: 'bg-teal-50 text-teal-800 border-teal-200' },
            'Jejaring Ekosistem / Arsip': { icon: '🏛️', cls: 'bg-amber-50 text-amber-800 border-amber-200' }
        };

        function renderIdBadge(idType, darkMode = false, useFullLabel = false) {
            const meta = ID_TYPE_META[idType] || ID_TYPE_META['MEDIA_WEB_EKSPLISIT'];
            const cls = darkMode ? meta.darkHeaderCls : meta.lightCls;
            const txt = useFullLabel ? meta.fullLabel : meta.shortLabel;
            const sz = darkMode ? 'px-2.5 py-0.5 text-[11px]' : 'px-2 py-0.5 text-[10px]';
            return `<span class="inline-flex items-center gap-1 rounded-md font-bold border ${sz} ${cls}" title="${escHtml(meta.fullLabel)}">${meta.icon} ${escHtml(txt)}</span>`;
        }

        const tierRankMap = { 'Tier 1': 1, 'Tier 2': 2, 'Tier 3': 3, 'Tier 4A': 4 };
        const recencyBadgeClass = {
            'Aktif Terkini (2025–2026)': 'bg-emerald-50 text-emerald-800 border-emerald-200',
            'Periode Menengah (2023–2024)': 'bg-sky-50 text-sky-800 border-sky-200',
            'Historis / Awal (2020–2022)': 'bg-slate-100 text-slate-700 border-slate-200'
        };

        function buildLastYearChipBar() {
            const bar = document.getElementById('profileLastYearBar');
            const yearsOrder = ['ALL', 2026, 2025, 2024, 2023, 2022, 2021, 2020];
            const labelPrefix = `<span class="shrink-0 whitespace-nowrap text-[11px] font-extrabold text-[#0A2463] mr-0.5">Tahun Terakhir:</span>`;
            const chips = yearsOrder.map(y => {
                const cnt = y === 'ALL' ? partnersData.length : partnersData.filter(p => p.lastYear === y).length;
                const val = String(y);
                const isActive = val === selectedLastYear;
                return `<button type="button" data-last-year="${val}" class="last-year-btn shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                    isActive
                        ? 'active bg-[#0A2463] text-white shadow-sm'
                        : 'bg-[#F0F5FA] text-[#334155] border border-[#DCE6F2] hover:bg-[#E0ECF8]'
                }">${y === 'ALL' ? 'Semua' : y} (${cnt})</button>`;
            }).join('');
            bar.innerHTML = labelPrefix + chips;
            bar.querySelectorAll('.last-year-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    selectedLastYear = this.getAttribute('data-last-year');
                    syncLastYearChipStyles();
                    renderPartnersGrid();
                });
            });
        }

        function syncLastYearChipStyles() {
            document.querySelectorAll('.last-year-btn').forEach(btn => {
                const on = btn.getAttribute('data-last-year') === selectedLastYear;
                btn.classList.toggle('active', on);
                btn.classList.toggle('bg-[#0A2463]', on);
                btn.classList.toggle('text-white', on);
                btn.classList.toggle('shadow-sm', on);
                btn.classList.toggle('bg-[#F0F5FA]', !on);
                btn.classList.toggle('text-[#334155]', !on);
                btn.classList.toggle('border', !on);
                btn.classList.toggle('border-[#DCE6F2]', !on);
            });
        }
        buildLastYearChipBar();

        function buildIdTrailChipBar() {
            const bar = document.getElementById('profileIdTrailBar');
            const labelPrefix = `<span class="shrink-0 whitespace-nowrap text-[11px] font-extrabold text-[#0A2463] mr-0.5">Jejak Identifikasi:</span>`;
            const opts = ['ALL', ...ID_TYPE_ORDER];
            const chips = opts.map(code => {
                const cnt = code === 'ALL' ? partnersData.length : partnersData.filter(p => p.idType === code).length;
                const isActive = code === selectedIdTrail;
                const meta = ID_TYPE_META[code];
                const txt = code === 'ALL' ? `Semua (${cnt})` : `${meta.icon} ${meta.fullLabel} (${cnt})`;
                return `<button type="button" data-id-trail="${code}" class="id-trail-btn shrink-0 whitespace-nowrap min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                    isActive
                        ? 'active bg-[#0A2463] text-white shadow-sm'
                        : 'bg-[#F0F5FA] text-[#334155] border border-[#DCE6F2] hover:bg-[#E0ECF8]'
                }">${txt}</button>`;
            }).join('');
            bar.innerHTML = labelPrefix + chips;
            bar.querySelectorAll('.id-trail-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    selectedIdTrail = this.getAttribute('data-id-trail');
                    syncIdTrailChipStyles();
                    renderPartnersGrid();
                });
            });

            const logSel = document.getElementById('logIdTrailSelect');
            const logOpts = [`<option value="ALL">Semua Jejak Identifikasi (${verifiedLogsData.length})</option>`];
            ID_TYPE_ORDER.forEach(code => {
                const meta = ID_TYPE_META[code];
                const cnt = verifiedLogsData.filter(l => l.idType === code).length;
                logOpts.push(`<option value="${code}">${meta.icon} ${meta.fullLabel} (${cnt})</option>`);
            });
            logSel.innerHTML = logOpts.join('');
        }

        function syncIdTrailChipStyles() {
            document.querySelectorAll('.id-trail-btn').forEach(btn => {
                const on = btn.getAttribute('data-id-trail') === selectedIdTrail;
                btn.classList.toggle('active', on);
                btn.classList.toggle('bg-[#0A2463]', on);
                btn.classList.toggle('text-white', on);
                btn.classList.toggle('shadow-sm', on);
                btn.classList.toggle('bg-[#F0F5FA]', !on);
                btn.classList.toggle('text-[#334155]', !on);
                btn.classList.toggle('border', !on);
                btn.classList.toggle('border-[#DCE6F2]', !on);
            });
        }
        buildIdTrailChipBar();

        const tierBadgeClass = {
            'Tier 1': 'bg-[#EBF2FA] text-[#0A2463] border-[#BFD4EE]',
            'Tier 2': 'bg-[#E0F2FE] text-[#0369A1] border-[#BAE6FD]',
            'Tier 3': 'bg-[#FFF3ED] text-[#C2410C] border-[#FED7AA]',
            'Tier 4A': 'bg-[#F5F3FF] text-[#5B21B6] border-[#DDD6FE]'
        };
        const evBadgeClass = {
            'STRONG_MULTI_SOURCE': 'bg-emerald-50 text-emerald-800 border-emerald-200',
            'MODERATE_DUAL_SOURCE': 'bg-sky-50 text-sky-800 border-sky-200',
            'THIN_SINGLE_SOURCE': 'bg-amber-50 text-amber-800 border-amber-200'
        };

        function setDirectoryView(viewName) {
            activeView = viewName;
            const mapSec = { profiles: 'profilesViewSection', logs: 'logsViewSection', single: 'singleMediaViewSection' };
            const mapBtn = { profiles: 'btnViewProfiles', logs: 'btnViewLogs', single: 'btnViewSingleMedia' };
            Object.entries(mapSec).forEach(([k, id]) => document.getElementById(id).classList.toggle('hidden', k !== viewName));
            Object.entries(mapBtn).forEach(([k, id]) => {
                const el = document.getElementById(id);
                const on = k === viewName;
                el.classList.toggle('bg-[#1E56A0]', on);
                el.classList.toggle('text-white', on);
                el.classList.toggle('text-[#475569]', !on);
            });
            document.getElementById('profileFilterBar').classList.toggle('hidden', viewName !== 'profiles');
            document.getElementById('profileSortWrap').classList.toggle('hidden', viewName !== 'profiles');
            document.getElementById('profileLastYearBar').classList.toggle('hidden', viewName !== 'profiles');
            document.getElementById('profileIdTrailBar').classList.toggle('hidden', viewName !== 'profiles');
            document.getElementById('logFilterBar').classList.toggle('hidden', viewName !== 'logs');
            document.getElementById('logFilterBar').classList.toggle('flex', viewName === 'logs');

            if (viewName === 'profiles') renderPartnersGrid();
            else if (viewName === 'logs') renderLogsTable();
            else renderSingleMediaTable();
        }

        function openDirectoryWithFilter(filterVal, shouldScroll = true) {
            setDirectoryView('profiles');
            selectedProfileFilter = filterVal;
            if (shouldScroll) {
                selectedLastYear = 'ALL';
                selectedIdTrail = 'ALL';
                syncLastYearChipStyles();
                syncIdTrailChipStyles();
            }
            document.querySelectorAll('.tier-btn').forEach(btn => {
                const on = btn.getAttribute('data-filter') === filterVal;
                btn.classList.toggle('active', on);
                btn.classList.toggle('bg-[#1E56A0]', on);
                btn.classList.toggle('text-white', on);
                btn.classList.toggle('bg-[#F0F5FA]', !on);
                btn.classList.toggle('text-[#334155]', !on);
            });
            renderPartnersGrid();
            if (shouldScroll) {
                document.getElementById('direktori').scrollIntoView({ behavior: 'smooth' });
            }
        }

        function renderPartnersGrid() {
            const grid = document.getElementById('partnersGrid');
            const notice = document.getElementById('emptySearchNotice');
            const label = document.getElementById('directoryResultLabel');
            const q = searchKeyword.toLowerCase();

            const filtered = partnersData.filter(p => {
                let matchFilter = true;
                if (selectedProfileFilter === 'EDUCATION_ALL') matchFilter = p.isEducation;
                else if (selectedProfileFilter === 'NGO_PHILANTHROPY') matchFilter = p.isNgoYouth;
                else if (selectedProfileFilter === 'STATE_SPORT') matchFilter = p.isStateSport;
                else if (selectedProfileFilter === 'THIN_ONLY') matchFilter = p.evidence === 'THIN_SINGLE_SOURCE';
                else if (selectedProfileFilter !== 'ALL') matchFilter = p.tier === selectedProfileFilter;

                const matchLastYear = selectedLastYear === 'ALL' || String(p.lastYear) === selectedLastYear;
                const matchIdTrail = selectedIdTrail === 'ALL' || p.idType === selectedIdTrail;

                const matchSearch = !q ||
                    p.name.toLowerCase().includes(q) ||
                    p.alias.toLowerCase().includes(q) ||
                    p.category.toLowerCase().includes(q) ||
                    p.description.toLowerCase().includes(q) ||
                    p.values.toLowerCase().includes(q) ||
                    p.lastCollab.toLowerCase().includes(q) ||
                    p.collabRange.toLowerCase().includes(q) ||
                    p.activityStatus.toLowerCase().includes(q) ||
                    (p.idLabel && p.idLabel.toLowerCase().includes(q)) ||
                    (p.parentEntity && p.parentEntity.toLowerCase().includes(q)) ||
                    p.programs.some(prog => prog.toLowerCase().includes(q));
                return matchFilter && matchLastYear && matchIdTrail && matchSearch;
            });

            filtered.sort((a, b) => {
                const trDiff = (tierRankMap[a.tier] || 9) - (tierRankMap[b.tier] || 9);
                const nmDiff = a.name.localeCompare(b.name, 'id');
                if (selectedProfileSort === 'last_desc') {
                    return b.lastSortKey.localeCompare(a.lastSortKey) || (b.logs - a.logs) || trDiff || nmDiff;
                }
                if (selectedProfileSort === 'last_asc') {
                    return a.lastSortKey.localeCompare(b.lastSortKey) || (b.logs - a.logs) || trDiff || nmDiff;
                }
                if (selectedProfileSort === 'start_desc') {
                    return b.startSortKey.localeCompare(a.startSortKey) || (b.logs - a.logs) || trDiff || nmDiff;
                }
                if (selectedProfileSort === 'start_asc') {
                    return a.startSortKey.localeCompare(b.startSortKey) || (b.logs - a.logs) || trDiff || nmDiff;
                }
                if (selectedProfileSort === 'logs_desc') {
                    return (b.logs - a.logs) || b.lastSortKey.localeCompare(a.lastSortKey) || nmDiff;
                }
                return nmDiff;
            });

            const fText = selectedProfileFilter === 'EDUCATION_ALL' ? 'Simpul Pendidikan Tier 1–3' : selectedProfileFilter;
            const yText = selectedLastYear === 'ALL' ? '' : ` • Tahun Terakhir ${selectedLastYear}`;
            const idText = selectedIdTrail === 'ALL' ? '' : ` • ${(ID_TYPE_META[selectedIdTrail]?.shortLabel || selectedIdTrail)}`;
            label.textContent = `Menampilkan ${filtered.length} dari ${partnersData.length} entitas (${fText}${yText}${idText})`;

            if (!filtered.length) {
                grid.innerHTML = '';
                notice.classList.remove('hidden');
                return;
            }
            notice.classList.add('hidden');

            grid.innerHTML = filtered.map(p => {
                const prev = getPartnerPreviewStrip(p, 3);
                const gridCols = prev.thumbs.length === 1 ? 'grid-cols-1' : (prev.thumbs.length === 2 ? 'grid-cols-2' : 'grid-cols-3');
                const stripHtml = prev.thumbs.length > 0 ? `
                    <div class="mt-3 pt-2.5 border-t border-[#F0F5FA]">
                        <div class="flex items-center justify-between text-[11px] font-bold text-[#475569] mb-1.5">
                            <span>Bukti Kolaborasi (${prev.totalFiles} file • ${prev.totalLinks} tautan)</span>
                        </div>
                        <div class="grid ${gridCols} gap-1.5">
                            ${prev.thumbs.map((t, i) => `
                                <div class="h-16 sm:h-[72px] rounded-lg overflow-hidden bg-slate-100 border border-slate-200/80 relative group/thumb">
                                    <img src="${escHtml(t.file.relative_path)}" alt="${escHtml(t.file.caption)}" loading="lazy" decoding="async" class="w-full h-full object-cover group-hover/thumb:scale-105 transition duration-300">
                                    ${(i === 2 && prev.extraCount > 0) ? `<div class="absolute inset-0 bg-[#0A2463]/70 text-white text-[11px] font-extrabold flex items-center justify-center backdrop-blur-[1px]">+${prev.extraCount} bukti</div>` : ''}
                                </div>
                            `).join('')}
                        </div>
                    </div>
                ` : `
                    <div class="mt-3 pt-2.5 border-t border-[#F0F5FA]">
                        <div class="text-[11px] font-semibold text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">🔒 Arsip internal tersanitasi (${prev.totalLinks} tautan)</div>
                    </div>
                `;
                return `
                <div onclick="openPartnerModal('${p.id}')" class="material-card p-4 sm:p-5 flex flex-col justify-between cursor-pointer hover:border-[#0096C7] min-w-0">
                    <div class="min-w-0">
                        <div class="flex items-start gap-3 mb-2">
                            ${renderPartnerLogo(p, 'card')}
                            <div class="min-w-0 flex-1">
                                <div class="flex flex-wrap items-center gap-1 mb-1">
                                    <span class="px-2 py-0.5 rounded-md text-[10px] font-extrabold border ${tierBadgeClass[p.tier] || ''}">${escHtml(p.tier)} • ${escHtml(p.id)}</span>
                                    <span class="px-2 py-0.5 rounded-md text-[10px] font-bold border ${recencyBadgeClass[p.activityStatus] || 'bg-slate-100 text-slate-700 border-slate-200'}">${escHtml(p.activityStatus)}</span>
                                    <span class="px-2 py-0.5 rounded-md text-[10px] font-bold border ${evBadgeClass[p.evidence] || ''}">${p.evidence === 'THIN_SINGLE_SOURCE' ? '⚠️ BUKTI TIPIS' : (p.evidence === 'STRONG_MULTI_SOURCE' ? '✓ MULTI-SUMBER' : 'DUAL-SUMBER')}</span>
                                    ${renderIdBadge(p.idType, false, false)}
                                </div>
                                <h3 class="font-extrabold text-[#0A2463] text-[15px] sm:text-base leading-snug break-words">${escHtml(p.name)}</h3>
                            </div>
                        </div>
                        ${p.parentEntity ? `<div class="mb-1 inline-block px-2 py-0.5 rounded bg-indigo-50 text-indigo-800 text-[11px] font-bold break-words">↳ Sub-unit: ${escHtml(p.parentEntity)}</div>` : ''}
                        <div class="text-xs font-semibold text-[#64748B] mt-0.5 break-words">${escHtml(p.category)} • Penghubung: ${escHtml(p.connector)}</div>
                        <p class="text-[13px] text-[#334155] mt-2 line-clamp-2 leading-relaxed break-words">${escHtml(p.description)}</p>
                        ${stripHtml}
                    </div>
                    <div class="mt-3.5 pt-2.5 border-t border-[#E6EEF8] flex items-center justify-between gap-2 text-xs">
                        <div class="flex flex-col leading-tight min-w-0">
                            <span class="font-extrabold text-[#0A2463]">Terakhir: ${escHtml(p.lastCollab)}</span>
                            <span class="text-[#64748B] mt-0.5 text-[11px]">Awal: ${escHtml(p.start)}</span>
                        </div>
                        <span class="px-2.5 py-1 rounded-full bg-[#0A2463] text-white font-bold text-[11px] shrink-0">${p.logs} Log</span>
                    </div>
                </div>
            `;
            }).join('');
        }

        const platformBadgeMeta = {
            'YouTube': { icon: '▶️', cls: 'bg-red-50 text-red-700 border-red-200' },
            'Instagram': { icon: '📸', cls: 'bg-pink-50 text-pink-700 border-pink-200' },
            'Facebook': { icon: '📘', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
            'LinkedIn': { icon: '💼', cls: 'bg-sky-50 text-sky-800 border-sky-200' },
            'Portal Berita': { icon: '📰', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
            'Website Resmi': { icon: '🌐', cls: 'bg-indigo-50 text-indigo-800 border-indigo-200' },
            'Dokumen PDF': { icon: '📄', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
            'Blog/Komunitas': { icon: '✍️', cls: 'bg-teal-50 text-teal-800 border-teal-200' }
        };
        const fileTypeBadgeMeta = {
            'Poster/Flyer': 'bg-indigo-50 text-indigo-800 border-indigo-200',
            'Foto Dokumentasi': 'bg-emerald-50 text-emerald-800 border-emerald-200',
            'Halaman PDF': 'bg-amber-50 text-amber-800 border-amber-200',
            'Screenshot Berita': 'bg-cyan-50 text-cyan-800 border-cyan-200',
            'Screenshot Sosmed': 'bg-pink-50 text-pink-800 border-pink-200',
            'Screenshot Video/Web': 'bg-purple-50 text-purple-800 border-purple-200'
        };

        function syncBodyScrollLock() {
            const anyOpen = ['partnerModal', 'evidenceLinksModal', 'evidenceFilesModal', 'imageLightboxModal']
                .some(id => !document.getElementById(id).classList.contains('hidden'));
            document.body.style.overflow = anyOpen ? 'hidden' : '';
        }

        function renderEvidenceButtons(collabId, linkCount, fileCount, isInternalArchive, fullWidth = false) {
            const safeCid = escHtml(collabId);
            const sizeCls = fullWidth ? 'w-full min-h-[42px] justify-center px-3 py-2 text-xs' : 'min-h-[36px] px-2.5 py-1.5 text-[11px]';
            const wrapCls = fullWidth ? 'grid grid-cols-2 gap-2 w-full' : 'flex flex-wrap items-center gap-1.5';

            const linkBtn = `<button type="button" onclick="openEvidenceLinksModal('${safeCid}')" class="inline-flex items-center gap-1 rounded-lg font-bold transition shadow-sm ${sizeCls} ${
                isInternalArchive && linkCount === 0
                    ? 'bg-amber-50 text-amber-800 border border-amber-300 hover:bg-amber-100'
                    : 'bg-[#EBF4FC] text-[#1E56A0] border border-[#BFD9F2] hover:bg-[#1E56A0] hover:text-white'
            }">${isInternalArchive && linkCount === 0 ? '🔒' : '🔗'} See Link (${linkCount})</button>`;

            const fileBtn = fileCount > 0
                ? `<button type="button" onclick="openEvidenceFilesModal('${safeCid}')" class="inline-flex items-center gap-1 rounded-lg font-bold bg-emerald-50 text-emerald-800 border border-emerald-200 hover:bg-emerald-700 hover:text-white transition shadow-sm ${sizeCls}">🖼️ See File (${fileCount})</button>`
                : `<button type="button" disabled title="Arsip internal tersanitasi — tanpa berkas visual publik" class="inline-flex items-center gap-1 rounded-lg font-bold bg-slate-100 text-slate-400 border border-slate-200 opacity-60 cursor-not-allowed ${sizeCls}">🖼️ 0 File</button>`;

            return `<div class="${wrapCls}">${linkBtn}${fileBtn}</div>`;
        }

        function renderLogMiniThumbs(collabId, isInternalArchive) {
            const safeCid = escHtml(collabId);
            const { thumbs, total } = getBestCollabThumbs(collabId, 3);
            if (!total) {
                return `<div class="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-amber-50 border border-amber-200 text-amber-800 text-[10px] font-bold">${isInternalArchive ? '🔒 Arsip internal tersanitasi' : 'Tanpa berkas visual'}</div>`;
            }
            const extra = total - thumbs.length;
            return `
                <div class="flex items-center gap-1.5 flex-wrap">
                    ${thumbs.map(t => `
                        <button type="button" onclick="openCollabLightboxAt('${safeCid}', ${t.origIdx}, event)" class="w-11 h-11 rounded-md overflow-hidden border border-slate-200 shadow-sm bg-slate-100 hover:border-[#0096C7] transition shrink-0 group" title="Perbesar: ${escHtml(t.file.caption)}">
                            <img src="${escHtml(t.file.relative_path)}" alt="${escHtml(t.file.caption)}" loading="lazy" decoding="async" class="w-full h-full object-cover group-hover:scale-105 transition duration-200">
                        </button>
                    `).join('')}
                    ${extra > 0 ? `<button type="button" onclick="openEvidenceFilesModal('${safeCid}')" class="h-11 min-w-[36px] px-1.5 rounded-md bg-[#EBF4FC] hover:bg-[#1E56A0] text-[#0A2463] hover:text-white border border-[#BFD9F2] text-[11px] font-extrabold transition shrink-0" title="Lihat semua ${total} berkas bukti">+${extra}</button>` : ''}
                </div>
            `;
        }

        function renderLogsTable() {
            const tbody = document.getElementById('logsTableBody');
            const mobWrap = document.getElementById('logsMobileCards');
            const notice = document.getElementById('emptySearchNotice');
            const label = document.getElementById('directoryResultLabel');
            const q = searchKeyword.toLowerCase();

            const filtered = verifiedLogsData.filter(l => {
                const matchTier = selectedLogTier === 'ALL' || l.tier === selectedLogTier;
                const matchIdTrail = selectedLogIdTrail === 'ALL' || l.idType === selectedLogIdTrail;
                const matchYear = selectedYear === 'ALL' || l.year === selectedYear;
                const matchSearch = !q ||
                    l.partner.toLowerCase().includes(q) ||
                    l.program.toLowerCase().includes(q) ||
                    l.type.toLowerCase().includes(q) ||
                    l.date.toLowerCase().includes(q) ||
                    (l.idLabel && l.idLabel.toLowerCase().includes(q)) ||
                    l.connector.toLowerCase().includes(q);
                return matchTier && matchIdTrail && matchYear && matchSearch;
            });

            const sortSign = selectedLogSort === 'asc' ? 1 : -1;
            filtered.sort((a, b) => {
                const cmp = (a.dateSortKey || '').localeCompare(b.dateSortKey || '') || a.collabId.localeCompare(b.collabId);
                return cmp * sortSign;
            });

            label.textContent = `Menampilkan ${filtered.length} dari ${verifiedLogsData.length} catatan kegiatan`;
            if (!filtered.length) {
                tbody.innerHTML = '';
                mobWrap.innerHTML = '';
                notice.classList.remove('hidden');
                return;
            }
            notice.classList.add('hidden');

            tbody.innerHTML = filtered.map(l => {
                const partnerObj = partnersById[l.partnerId];
                return `
                <tr class="hover:bg-[#F8FAFC] transition">
                    <td class="px-4 py-3 align-top">
                        <span class="inline-block px-2 py-0.5 rounded bg-[#EBF2FA] text-[#0A2463] font-extrabold text-[11px]">${escHtml(l.collabId)}</span>
                        <div class="text-[11px] font-semibold text-[#334155] mt-1">${escHtml(l.date)}</div>
                    </td>
                    <td class="px-4 py-3 align-top space-y-1">
                        <span class="inline-block px-2 py-0.5 rounded border text-[10px] font-extrabold ${tierBadgeClass[l.tier] || ''}">${escHtml(l.tier)}</span>
                        <div class="text-[11px] text-[#475569]">${escHtml(l.connector)}</div>
                        <div>${renderIdBadge(l.idType, false, false)}</div>
                    </td>
                    <td class="px-4 py-3 align-top">
                        <button type="button" onclick="openPartnerModal('${escHtml(l.partnerId)}')" class="flex items-center gap-2.5 min-w-0 text-left group w-full">
                            ${renderPartnerLogo(partnerObj, 'mini')}
                            <span class="font-bold text-[#0F172A] group-hover:text-[#1E56A0] group-hover:underline break-words leading-snug">${escHtml(l.partner)}</span>
                        </button>
                    </td>
                    <td class="px-4 py-3 align-top">
                        <div class="font-bold text-[#0A2463] break-words">${escHtml(l.program)}</div>
                        <div class="text-[11px] text-[#475569] mt-0.5 break-words">${escHtml(l.type)}</div>
                    </td>
                    <td class="px-4 py-3 align-top space-y-2">
                        ${renderLogMiniThumbs(l.collabId, l.isInternalArchive)}
                        ${renderEvidenceButtons(l.collabId, l.linkCount || 0, l.fileCount || 0, l.isInternalArchive, false)}
                    </td>
                </tr>
            `;
            }).join('');

            mobWrap.innerHTML = filtered.map(l => {
                const partnerObj = partnersById[l.partnerId];
                return `
                <div class="material-card p-4 space-y-2.5 min-w-0">
                    <div class="flex flex-wrap items-center justify-between gap-1.5">
                        <div class="flex flex-wrap items-center gap-1.5">
                            <span class="px-2 py-0.5 rounded bg-[#0A2463] text-white font-extrabold text-[11px]">${escHtml(l.collabId)}</span>
                            <span class="px-2 py-0.5 rounded border text-[11px] font-extrabold ${tierBadgeClass[l.tier] || ''}">${escHtml(l.tier)}</span>
                            ${renderIdBadge(l.idType, false, false)}
                            <span class="text-[11px] font-semibold text-[#475569]">${escHtml(l.connector)}</span>
                        </div>
                        <span class="text-xs font-extrabold text-[#0A2463]">${escHtml(l.date)}</span>
                    </div>
                    <button type="button" onclick="openPartnerModal('${escHtml(l.partnerId)}')" class="flex items-center gap-2.5 min-w-0 text-left w-full">
                        ${renderPartnerLogo(partnerObj, 'mini')}
                        <span class="text-xs font-bold text-[#1E56A0] break-words leading-snug">${escHtml(l.partner)}</span>
                    </button>
                    <h4 class="text-sm font-extrabold text-[#0F172A] leading-snug break-words">${escHtml(l.program)}</h4>
                    <p class="text-[13px] text-[#475569] leading-relaxed break-words">${escHtml(l.type)}</p>
                    <div class="pt-0.5 overflow-x-auto no-scrollbar">
                        ${renderLogMiniThumbs(l.collabId, l.isInternalArchive)}
                    </div>
                    <div class="pt-0.5">
                        ${renderEvidenceButtons(l.collabId, l.linkCount || 0, l.fileCount || 0, l.isInternalArchive, true)}
                    </div>
                </div>
            `;
            }).join('');
        }

        function renderSingleMediaTable() {
            const tbody = document.getElementById('singleMediaTableBody');
            const mobWrap = document.getElementById('singleMediaMobileCards');
            const notice = document.getElementById('emptySearchNotice');
            const label = document.getElementById('directoryResultLabel');
            const q = searchKeyword.toLowerCase();

            const filtered = singleMediaData.filter(m =>
                !q ||
                m.nama_media.toLowerCase().includes(q) ||
                m.topik_terkait.toLowerCase().includes(q) ||
                m.kategori.toLowerCase().includes(q)
            );
            label.textContent = `Menampilkan ${filtered.length} dari ${singleMediaData.length} saluran media peliputan tunggal (terpisah)`;
            notice.classList.toggle('hidden', filtered.length > 0);
            tbody.innerHTML = filtered.map(m => `
                <tr class="hover:bg-[#F8FAFC] transition">
                    <td class="px-4 py-3 font-extrabold text-[#0891B2]">${escHtml(m.media_id)}</td>
                    <td class="px-4 py-3 font-bold text-[#0A2463] break-words">${escHtml(m.nama_media)}</td>
                    <td class="px-4 py-3 text-[#475569] break-words">${escHtml(m.kategori)}</td>
                    <td class="px-4 py-3 font-semibold">${escHtml(m.tanggal_publikasi)}</td>
                    <td class="px-4 py-3 text-[#334155] break-words">${escHtml(m.topik_terkait)}</td>
                    <td class="px-4 py-3">
                        <a href="${escHtml(m.url_sumber)}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md bg-cyan-50 text-cyan-800 font-bold hover:bg-cyan-700 hover:text-white transition">Buka ↗</a>
                    </td>
                </tr>
            `).join('');

            mobWrap.innerHTML = filtered.map(m => `
                <div class="material-card p-4 space-y-2.5 min-w-0">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <span class="px-2.5 py-0.5 rounded bg-cyan-50 border border-cyan-200 text-cyan-800 font-extrabold text-xs">${escHtml(m.media_id)}</span>
                        <span class="text-xs font-bold text-[#475569]">${escHtml(m.tanggal_publikasi)}</span>
                    </div>
                    <h4 class="text-sm font-extrabold text-[#0A2463] leading-snug break-words">${escHtml(m.nama_media)}</h4>
                    <div class="text-xs font-semibold text-[#64748B] break-words">${escHtml(m.kategori)}</div>
                    <p class="text-[13px] text-[#334155] leading-relaxed break-words">${escHtml(m.topik_terkait)}</p>
                    <a href="${escHtml(m.url_sumber)}" target="_blank" rel="noopener noreferrer" class="w-full min-h-[42px] px-3 py-2 rounded-xl bg-cyan-700 hover:bg-cyan-800 text-white text-xs font-extrabold inline-flex items-center justify-center transition">Buka Liputan ↗</a>
                </div>
            `).join('');
        }

        function openPartnerModal(partnerId) {
            const p = partnersData.find(item => item.id === partnerId);
            if (!p) return;
            const validWeb = p.website && p.website.startsWith('http');
            const cards = [...(p.collaborations || [])].sort(
                (a, b) => (b.dateSortKey || '').localeCompare(a.dateSortKey || '') || b.collabId.localeCompare(a.collabId)
            );
            document.getElementById('partnerModalHeader').innerHTML = `
                <div class="flex items-start gap-3.5 sm:gap-4 min-w-0">
                    ${renderPartnerLogo(p, 'modal')}
                    <div class="min-w-0 flex-1">
                        <div class="flex flex-wrap items-center gap-1.5 mb-1.5">
                            <span class="px-2.5 py-0.5 rounded-md text-[11px] font-extrabold bg-white/15 text-white border border-white/25">${escHtml(p.tier)} • ${escHtml(p.id)}</span>
                            <span class="px-2.5 py-0.5 rounded-md text-[11px] font-bold bg-[#00B4D8]/25 text-[#E0F2FE] border border-[#90E0EF]/40">${escHtml(p.evidence)}</span>
                            ${renderIdBadge(p.idType, true, true)}
                            ${p.parentEntity ? `<span class="px-2.5 py-0.5 rounded-md text-[11px] font-bold bg-indigo-500/30 text-indigo-100 border border-indigo-300/40">Induk: ${escHtml(p.parentEntity)}</span>` : ''}
                        </div>
                        <h3 class="text-base sm:text-xl font-extrabold text-white leading-snug break-words">${escHtml(p.name)}</h3>
                        <p class="text-xs text-[#CAF0F8] mt-1 break-words">Alias: ${escHtml(p.alias)} • Penghubung: ${escHtml(p.connector)}</p>
                    </div>
                </div>
            `;
            document.getElementById('partnerModalBody').innerHTML = `
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
                    <div class="bg-[#EBF4FC] border border-[#BFD9F2] p-3 rounded-xl">
                        <div class="text-[#1E56A0] font-extrabold uppercase">Kolaborasi Terakhir</div>
                        <div class="text-[#0A2463] font-extrabold text-sm mt-1">${escHtml(p.lastCollab)}</div>
                        <span class="mt-1.5 inline-block px-2 py-0.5 rounded border text-[11px] font-bold ${recencyBadgeClass[p.activityStatus] || 'bg-slate-100 text-slate-700 border-slate-200'}">${escHtml(p.activityStatus)}</span>
                    </div>
                    <div class="bg-[#F0F5FA] border border-[#DCE6F2] p-3 rounded-xl">
                        <div class="text-[#475569] font-extrabold uppercase">Awal Relasi</div>
                        <div class="text-[#0A2463] font-bold text-sm mt-1">${escHtml(p.start)}</div>
                    </div>
                    <div class="bg-[#F0F5FA] border border-[#DCE6F2] p-3 rounded-xl">
                        <div class="text-[#475569] font-extrabold uppercase">Rentang</div>
                        <div class="text-[#0F172A] font-bold text-sm mt-1">${escHtml(p.collabRange)} (${p.logs} Log)</div>
                    </div>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
                    <div class="bg-[#F0F5FA] border border-[#DCE6F2] p-3 rounded-xl">
                        <div class="text-[#475569] font-extrabold uppercase">Kategori</div>
                        <div class="text-[#1E56A0] font-bold mt-1 break-words">${escHtml(p.category)}</div>
                    </div>
                    <div class="bg-[#F0F5FA] border border-[#DCE6F2] p-3 rounded-xl">
                        <div class="text-[#475569] font-extrabold uppercase">Status Pilar 1–5</div>
                        <div class="text-[#0F172A] font-bold mt-1 break-words">${escHtml(p.status)}</div>
                    </div>
                </div>
                <div class="space-y-3.5 text-[13px] sm:text-sm text-[#1E293B]">
                    <div><h4 class="font-extrabold text-[#0A2463] text-xs uppercase mb-1">Deskripsi Organisasi</h4><p class="leading-relaxed break-words">${escHtml(p.description)}</p></div>
                    <div><h4 class="font-extrabold text-[#0A2463] text-xs uppercase mb-1">Tujuan, Visi &amp; Misi</h4><p class="leading-relaxed text-[#334155] break-words">${escHtml(p.visionMission)}</p></div>
                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div class="bg-[#F8FAFC] border border-[#DCE6F2] p-3 rounded-xl">
                            <div class="text-xs font-extrabold text-[#0A2463] uppercase">Motto Resmi</div>
                            <div class="text-[13px] text-[#334155] mt-1 font-semibold leading-relaxed break-words">${escHtml(p.motto)}</div>
                        </div>
                        <div class="bg-[#F8FAFC] border border-[#DCE6F2] p-3 rounded-xl">
                            <div class="text-xs font-extrabold text-[#0A2463] uppercase">Nilai-Nilai Utama</div>
                            <div class="text-[13px] text-[#334155] mt-1 leading-relaxed break-words">${escHtml(p.values)}</div>
                        </div>
                    </div>
                    <div>
                        <h4 class="font-extrabold text-[#0A2463] text-xs uppercase mb-2">PROGRAM / KETERKAITAN TERVERIFIKASI (${cards.length})</h4>
                        <div class="space-y-2.5">
                            ${cards.map(c => {
                                const { thumbs, total } = getBestCollabThumbs(c.collabId, 4);
                                const safeCid = escHtml(c.collabId);
                                const moreCnt = total - thumbs.length;
                                const colsCls = moreCnt > 0 ? 'grid-cols-3 sm:grid-cols-5' : 'grid-cols-2 sm:grid-cols-4';
                                const thumbsStrip = total > 0 ? `
                                    <div class="pt-1.5">
                                        <div class="grid ${colsCls} gap-2">
                                            ${thumbs.map(t => `
                                                <button type="button" onclick="openCollabLightboxAt('${safeCid}', ${t.origIdx}, event)" class="group relative h-16 sm:h-20 rounded-lg overflow-hidden border border-slate-200 bg-slate-100 hover:border-[#0096C7] transition focus:outline-none focus:ring-2 focus:ring-[#0096C7]" title="Perbesar: ${escHtml(t.file.caption)}">
                                                    <img src="${escHtml(t.file.relative_path)}" alt="${escHtml(t.file.caption)}" loading="lazy" decoding="async" class="w-full h-full object-cover group-hover:scale-105 transition duration-300">
                                                </button>
                                            `).join('')}
                                            ${moreCnt > 0 ? `
                                                <button type="button" onclick="openEvidenceFilesModal('${safeCid}')" class="h-16 sm:h-20 rounded-lg border border-[#BFD9F2] bg-[#EBF4FC] hover:bg-[#1E56A0] text-[#0A2463] hover:text-white font-extrabold text-xs flex flex-col items-center justify-center transition shadow-sm" title="Buka semua ${total} file bukti">
                                                    <span>+${moreCnt}</span>
                                                    <span class="text-[10px] font-bold opacity-90">lainnya</span>
                                                </button>
                                            ` : ''}
                                        </div>
                                    </div>
                                ` : `
                                    <div class="pt-1">
                                        <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-[11px] font-semibold">🔒 Arsip internal tersanitasi — tanpa berkas visual publik</span>
                                    </div>
                                `;
                                return `
                                <div class="bg-[#F8FBFF] border border-[#BFD9F2] p-3.5 rounded-xl space-y-2 min-w-0">
                                    <div class="flex flex-wrap items-center justify-between gap-2">
                                        <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
                                            <span class="px-2 py-0.5 rounded bg-[#0A2463] text-white font-extrabold">${safeCid}</span>
                                            <span class="px-2 py-0.5 rounded bg-white border border-[#DCE6F2] font-bold text-[#334155]">${escHtml(c.date)}</span>
                                            <span class="px-2 py-0.5 rounded border font-bold ${tierBadgeClass[c.tier] || ''}">${escHtml(c.tier)}</span>
                                            ${renderIdBadge(c.idType, false, true)}
                                        </div>
                                        ${renderEvidenceButtons(c.collabId, c.linkCount || 0, c.fileCount || 0, c.isInternalArchive, false)}
                                    </div>
                                    <div class="text-[13px] sm:text-xs font-extrabold text-[#0A2463] leading-snug break-words">${escHtml(c.program)}</div>
                                    <div class="text-xs text-[#475569] leading-relaxed break-words">${escHtml(c.type)}</div>
                                    ${thumbsStrip}
                                </div>
                            `;
                            }).join('')}
                        </div>
                    </div>
                </div>
            `;
            document.getElementById('partnerModalFooter').innerHTML = `
                ${validWeb ? `<a href="${escHtml(p.website)}" target="_blank" rel="noopener noreferrer" class="text-xs font-extrabold text-[#1E56A0] hover:underline break-all flex-1 min-w-0">🔗 Kunjungi Situs Resmi (${escHtml(p.website)}) ↗</a>` : `<span class="text-xs text-[#64748B] truncate">Website: ${escHtml(p.website)}</span>`}
                <button type="button" onclick="closePartnerModal()" class="min-h-[42px] px-4 py-2 rounded-xl bg-[#0A2463] text-white text-xs font-extrabold hover:bg-[#1E56A0] transition shrink-0">Tutup</button>
            `;
            document.getElementById('partnerModal').classList.remove('hidden');
            syncBodyScrollLock();
        }
        function closePartnerModal() {
            document.getElementById('partnerModal').classList.add('hidden');
            syncBodyScrollLock();
        }
        document.getElementById('closeModalBtn').addEventListener('click', closePartnerModal);
        document.getElementById('partnerModal').addEventListener('click', e => { if (e.target.id === 'partnerModal') closePartnerModal(); });

        // Stacked Evidence Links Modal
        let activeEvidenceCollabId = '';
        let activeLinkPlatformFilter = 'ALL';
        function openEvidenceLinksModal(collabId, platformFilter = 'ALL') {
            const log = logsById[collabId];
            if (!log) return;
            activeEvidenceCollabId = collabId;
            activeLinkPlatformFilter = platformFilter;

            const links = log.evidenceLinks || [];
            document.getElementById('evidenceLinksHeader').innerHTML = `
                <div class="flex flex-wrap items-center gap-2 text-xs font-bold text-[#90E0EF] mb-1">
                    <span class="px-2 py-0.5 rounded bg-white/15 text-white">${escHtml(log.collabId)}</span>
                    <span class="break-words">${escHtml(log.partner)}</span>
                    <span>• ${escHtml(log.date)}</span>
                </div>
                <h3 class="text-sm sm:text-lg font-extrabold text-white leading-snug break-words">${escHtml(log.program)}</h3>
            `;

            const platforms = ['ALL', ...Array.from(new Set(links.map(l => l.platform || 'Website Resmi')))];
            const filterBar = document.getElementById('evidenceLinksFilterBar');
            if (links.length > 0) {
                filterBar.classList.remove('hidden');
                filterBar.innerHTML = platforms.map(pl => {
                    const cnt = pl === 'ALL' ? links.length : links.filter(l => (l.platform || 'Website Resmi') === pl).length;
                    const active = pl === activeLinkPlatformFilter;
                    return `<button type="button" onclick="openEvidenceLinksModal('${escHtml(collabId)}', '${escHtml(pl)}')" class="shrink-0 whitespace-nowrap min-h-[36px] px-3 py-1 rounded-lg text-xs font-bold transition ${
                        active ? 'bg-[#0A2463] text-white' : 'bg-white text-[#334155] border border-[#DCE6F2] hover:bg-[#EBF2FA]'
                    }">${pl === 'ALL' ? 'Semua' : escHtml(pl)} (${cnt})</button>`;
                }).join('');
            } else {
                filterBar.classList.add('hidden');
                filterBar.innerHTML = '';
            }

            const shown = activeLinkPlatformFilter === 'ALL' ? links : links.filter(l => (l.platform || 'Website Resmi') === activeLinkPlatformFilter);
            document.getElementById('evidenceLinksFooterNote').textContent = shown.length
                ? `Menampilkan ${shown.length} dari ${links.length} tautan terverifikasi`
                : 'Arsip Internal Terverifikasi';
            const body = document.getElementById('evidenceLinksBody');
            if (!shown.length) {
                body.innerHTML = `
                    <div class="rounded-xl bg-amber-50 border border-amber-200 p-4 sm:p-5 text-amber-900 space-y-2">
                        <div class="text-sm font-extrabold">🔒 Arsip Internal Terverifikasi (Tautan Pribadi Disanitasi)</div>
                        <p class="text-[13px] sm:text-xs leading-relaxed break-words">Sumber asli kegiatan ini berasal dari arsip internal non-publik (<strong>${escHtml(log.urlDisplay)}</strong>). Sesuai protokol keamanan &amp; privasi proyek, tautan dokumen pribadi Google Drive/Gmail sengaja tidak dipublikasikan pada dashboard ini.</p>
                    </div>
                `;
            } else {
                body.innerHTML = shown.map(l => {
                    const pmeta = platformBadgeMeta[l.platform] || { icon: '🔗', cls: 'bg-slate-100 text-slate-800 border-slate-200' };
                    const itype = l.interaction_type || 'Berita / Web Sebut YCIST';
                    const imeta = INTERACTION_TYPE_META[itype] || INTERACTION_TYPE_META['Berita / Web Sebut YCIST'];
                    return `
                        <div class="bg-white rounded-xl border border-[#DCE6F2] p-4 shadow-sm hover:border-[#0096C7] transition space-y-2 min-w-0">
                            <div class="flex flex-wrap items-center justify-between gap-2">
                                <div class="flex flex-wrap items-center gap-1.5 min-w-0">
                                    <span class="px-2.5 py-0.5 rounded-md border text-[11px] font-extrabold ${pmeta.cls}">${pmeta.icon} ${escHtml(l.platform || 'Website Resmi')}</span>
                                    <span class="px-2 py-0.5 rounded-md border text-[11px] font-bold ${imeta.cls}">${imeta.icon} ${escHtml(itype)}</span>
                                    <span class="text-xs font-bold text-[#0A2463] break-all">${escHtml(l.domain || '')}</span>
                                    ${l.published_date ? `<span class="text-[11px] font-semibold text-[#64748B]">• ${escHtml(l.published_date)}</span>` : ''}
                                </div>
                                <a href="${escHtml(l.url)}" target="_blank" rel="noopener noreferrer" class="min-h-[38px] inline-flex items-center px-3 py-1.5 rounded-lg bg-[#1E56A0] hover:bg-[#0A2463] text-white text-xs font-extrabold transition shrink-0">Buka Tautan ↗</a>
                            </div>
                            <h4 class="text-sm font-extrabold text-[#0F172A] leading-snug break-words">${escHtml(l.title || l.url)}</h4>
                            ${l.evidence_note ? `<p class="text-[13px] text-[#475569] leading-relaxed break-words">${escHtml(l.evidence_note)}</p>` : ''}
                        </div>
                    `;
                }).join('');
            }
            document.getElementById('evidenceLinksModal').classList.remove('hidden');
            syncBodyScrollLock();
        }
        function closeEvidenceLinksModal() {
            document.getElementById('evidenceLinksModal').classList.add('hidden');
            syncBodyScrollLock();
        }
        document.getElementById('closeEvidenceLinksBtn').addEventListener('click', closeEvidenceLinksModal);
        document.getElementById('evidenceLinksModal').addEventListener('click', e => { if (e.target.id === 'evidenceLinksModal') closeEvidenceLinksModal(); });

        // Stacked Visual Evidence Gallery Modal + Full-Size Swipe Lightbox
        let activeFileTypeFilter = 'ALL';
        let currentGalleryFiles = [];
        let currentLightboxIdx = 0;

        function openEvidenceFilesModal(collabId, typeFilter = 'ALL') {
            const log = logsById[collabId];
            if (!log) return;
            activeEvidenceCollabId = collabId;
            activeFileTypeFilter = typeFilter;

            const files = log.evidenceFiles || [];
            document.getElementById('evidenceFilesHeader').innerHTML = `
                <div class="flex flex-wrap items-center gap-2 text-xs font-bold text-[#90E0EF] mb-1">
                    <span class="px-2 py-0.5 rounded bg-white/15 text-white">${escHtml(log.collabId)}</span>
                    <span class="break-words">${escHtml(log.partner)}</span>
                    <span>• ${files.length} Berkas Visual Teroptimasi</span>
                </div>
                <h3 class="text-sm sm:text-lg font-extrabold text-white leading-snug break-words">${escHtml(log.program)}</h3>
            `;

            const ftypes = ['ALL', ...Array.from(new Set(files.map(f => f.file_type || 'Foto Dokumentasi')))];
            const filterBar = document.getElementById('evidenceFilesFilterBar');
            filterBar.innerHTML = ftypes.map(ft => {
                const cnt = ft === 'ALL' ? files.length : files.filter(f => (f.file_type || 'Foto Dokumentasi') === ft).length;
                const active = ft === activeFileTypeFilter;
                return `<button type="button" onclick="openEvidenceFilesModal('${escHtml(collabId)}', '${escHtml(ft)}')" class="shrink-0 whitespace-nowrap min-h-[36px] px-3 py-1 rounded-lg text-xs font-bold transition ${
                    active ? 'bg-[#0077B6] text-white' : 'bg-white text-[#334155] border border-[#DCE6F2] hover:bg-[#EBF2FA]'
                }">${ft === 'ALL' ? 'Semua Berkas' : escHtml(ft)} (${cnt})</button>`;
            }).join('');

            currentGalleryFiles = activeFileTypeFilter === 'ALL' ? files : files.filter(f => (f.file_type || 'Foto Dokumentasi') === activeFileTypeFilter);
            const body = document.getElementById('evidenceFilesBody');
            if (!currentGalleryFiles.length) {
                body.innerHTML = `<div class="rounded-xl bg-white border border-[#DCE6F2] p-6 text-center text-xs text-[#475569]">Tidak ada berkas visual publik pada kategori ini.</div>`;
            } else {
                body.innerHTML = `
                    <div class="grid grid-cols-2 md:grid-cols-3 gap-2.5 sm:gap-4">
                        ${currentGalleryFiles.map((f, idx) => {
                            const bcls = fileTypeBadgeMeta[f.file_type] || 'bg-slate-100 text-slate-800 border-slate-200';
                            return `
                                <div onclick="openLightbox(${idx})" class="evidence-thumb-card group bg-white rounded-xl border border-[#DCE6F2] overflow-hidden shadow-sm hover:shadow-md hover:border-[#0096C7] cursor-pointer transition flex flex-col min-w-0">
                                    <div class="aspect-[4/3] bg-slate-100 overflow-hidden relative">
                                        <img src="${escHtml(f.relative_path)}" alt="${escHtml(f.caption)}" loading="lazy" class="w-full h-full object-cover group-hover:scale-105 transition duration-300">
                                        <span class="absolute top-1.5 left-1.5 sm:top-2 sm:left-2 px-1.5 sm:px-2 py-0.5 rounded-md border text-[10px] font-extrabold shadow-sm max-w-[90%] truncate ${bcls}">${escHtml(f.file_type)}</span>
                                    </div>
                                    <div class="p-2.5 sm:p-3 flex-1 flex flex-col justify-between min-w-0">
                                        <div class="text-xs font-semibold text-[#0F172A] line-clamp-2 leading-snug break-words">${escHtml(f.caption)}</div>
                                        <div class="text-[11px] font-bold text-[#0077B6] mt-1.5">Perbesar (${idx + 1}/${currentGalleryFiles.length}) ↗</div>
                                    </div>
                                </div>
                            `;
                        }).join('')}
                    </div>
                `;
            }
            document.getElementById('evidenceFilesModal').classList.remove('hidden');
            syncBodyScrollLock();
        }
        function closeEvidenceFilesModal() {
            document.getElementById('evidenceFilesModal').classList.add('hidden');
            syncBodyScrollLock();
        }
        document.getElementById('closeEvidenceFilesBtn').addEventListener('click', closeEvidenceFilesModal);
        document.getElementById('evidenceFilesModal').addEventListener('click', e => { if (e.target.id === 'evidenceFilesModal') closeEvidenceFilesModal(); });

        function renderLightboxSlide() {
            if (!currentGalleryFiles.length) return;
            const total = currentGalleryFiles.length;
            currentLightboxIdx = ((currentLightboxIdx % total) + total) % total;
            const item = currentGalleryFiles[currentLightboxIdx];
            document.getElementById('lightboxCounter').textContent = `${currentLightboxIdx + 1} / ${total}`;
            document.getElementById('lightboxTypeBadge').textContent = item.file_type || 'Bukti Visual';
            const imgEl = document.getElementById('lightboxImg');
            imgEl.src = item.relative_path;
            imgEl.alt = item.caption || 'Bukti Visual YCIST';
            document.getElementById('lightboxOpenOriginal').href = item.relative_path;
            document.getElementById('lightboxCaption').textContent = item.caption || item.file_name || '';
            const srcWrap = document.getElementById('lightboxSourceWrap');
            if (item.source_url && item.source_url.startsWith('http')) {
                srcWrap.innerHTML = `<a href="${escHtml(item.source_url)}" target="_blank" rel="noopener noreferrer" class="underline hover:text-white break-all">Sumber Asal: ${escHtml(item.source_url)} ↗</a>`;
            } else {
                srcWrap.textContent = item.file_name ? `Berkas Lokal Portabel: ${item.file_name}` : '';
            }
        }
        function openLightbox(idx) {
            if (!currentGalleryFiles.length) return;
            currentLightboxIdx = idx;
            renderLightboxSlide();
            document.getElementById('imageLightboxModal').classList.remove('hidden');
            syncBodyScrollLock();
        }
        function stepLightbox(delta) {
            if (document.getElementById('imageLightboxModal').classList.contains('hidden')) return;
            currentLightboxIdx += delta;
            renderLightboxSlide();
        }
        function closeLightbox() {
            document.getElementById('imageLightboxModal').classList.add('hidden');
            syncBodyScrollLock();
        }
        document.getElementById('lightboxPrevBtn').addEventListener('click', () => stepLightbox(-1));
        document.getElementById('lightboxNextBtn').addEventListener('click', () => stepLightbox(1));
        document.getElementById('closeLightboxBtn').addEventListener('click', closeLightbox);
        document.getElementById('imageLightboxModal').addEventListener('click', e => {
            if (e.target.id === 'imageLightboxModal' || e.target.id === 'lightboxStage') closeLightbox();
        });

        let touchStartX = null;
        let touchStartY = null;
        const lbStage = document.getElementById('lightboxStage');
        lbStage.addEventListener('touchstart', e => {
            if (e.changedTouches && e.changedTouches.length) {
                touchStartX = e.changedTouches[0].clientX;
                touchStartY = e.changedTouches[0].clientY;
            }
        }, { passive: true });
        lbStage.addEventListener('touchend', e => {
            if (touchStartX === null || !e.changedTouches || !e.changedTouches.length) return;
            const dx = e.changedTouches[0].clientX - touchStartX;
            const dy = e.changedTouches[0].clientY - touchStartY;
            touchStartX = null;
            touchStartY = null;
            if (Math.abs(dx) >= 40 && Math.abs(dx) > Math.abs(dy)) {
                stepLightbox(dx < 0 ? 1 : -1);
            }
        }, { passive: true });

        document.addEventListener('keydown', e => {
            if (e.key === 'Escape') {
                if (!document.getElementById('imageLightboxModal').classList.contains('hidden')) closeLightbox();
                else if (!document.getElementById('evidenceFilesModal').classList.contains('hidden')) closeEvidenceFilesModal();
                else if (!document.getElementById('evidenceLinksModal').classList.contains('hidden')) closeEvidenceLinksModal();
                else if (!document.getElementById('partnerModal').classList.contains('hidden')) closePartnerModal();
            } else if (!document.getElementById('imageLightboxModal').classList.contains('hidden')) {
                if (e.key === 'ArrowLeft') stepLightbox(-1);
                else if (e.key === 'ArrowRight') stepLightbox(1);
            }
        });

        document.getElementById('btnViewProfiles').addEventListener('click', () => setDirectoryView('profiles'));
        document.getElementById('btnViewLogs').addEventListener('click', () => setDirectoryView('logs'));
        document.getElementById('btnViewSingleMedia').addEventListener('click', () => setDirectoryView('single'));

        document.querySelectorAll('.tier-btn').forEach(btn => {
            btn.addEventListener('click', function() { openDirectoryWithFilter(this.getAttribute('data-filter'), false); });
        });
        document.getElementById('profileSortSelect').addEventListener('change', e => {
            selectedProfileSort = e.target.value;
            renderPartnersGrid();
        });
        document.getElementById('logSortSelect').addEventListener('change', e => {
            selectedLogSort = e.target.value;
            renderLogsTable();
        });
        document.getElementById('logTierSelect').addEventListener('change', e => {
            selectedLogTier = e.target.value;
            renderLogsTable();
        });
        document.getElementById('logIdTrailSelect').addEventListener('change', e => {
            selectedLogIdTrail = e.target.value;
            renderLogsTable();
        });
        document.querySelectorAll('.year-btn').forEach(btn => {
            btn.addEventListener('click', function() {
                document.querySelectorAll('.year-btn').forEach(b => {
                    b.classList.remove('active', 'bg-[#1E56A0]', 'text-white');
                    b.classList.add('bg-[#F0F5FA]', 'text-[#334155]');
                });
                this.classList.remove('bg-[#F0F5FA]', 'text-[#334155]');
                this.classList.add('active', 'bg-[#1E56A0]', 'text-white');
                selectedYear = this.getAttribute('data-year');
                renderLogsTable();
            });
        });
        document.getElementById('directorySearchInput').addEventListener('input', e => {
            searchKeyword = e.target.value;
            if (activeView === 'profiles') renderPartnersGrid();
            else if (activeView === 'logs') renderLogsTable();
            else renderSingleMediaTable();
        });

        setDirectoryView('profiles');
    </script>
</body>
</html>
"""


def rewrite_payload_for_root(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Deep-copy payload and rewrite ./bukti_file/ and ./logo_mitra/ paths for root ./index.html serving."""
    root_payload = copy.deepcopy(payload)
    for log in root_payload.get("logs", []):
        for f in log.get("evidenceFiles", []):
            rp = f.get("relative_path", "")
            assert rp.startswith("./bukti_file/"), f"Unexpected relative_path in {log.get('collabId')}: {rp}"
            f["relative_path"] = ROOT_BUKTI_PREFIX + rp[len("./bukti_file/"):]
    for p in root_payload.get("partners", []):
        lp = p.get("logoPath")
        if lp:
            assert lp.startswith("./logo_mitra/"), f"Unexpected logoPath in {p.get('id')}: {lp}"
            p["logoPath"] = ROOT_LOGO_PREFIX + lp[len("./logo_mitra/"):]
    return root_payload


def assert_case_sensitive_relpath(base_dir: Path, rel_path: str, label: str) -> None:
    """Walk every segment of rel_path under base_dir confirming exact case-sensitive match on disk."""
    rel_clean = rel_path[2:] if rel_path.startswith("./") else rel_path
    parts = [seg for seg in rel_clean.replace("\\", "/").split("/") if seg]
    cur = base_dir
    for part in parts:
        entries = os.listdir(cur)
        assert part in entries, f"Case/path mismatch for {label} segment '{part}' in '{cur}'"
        cur = cur / part
    assert cur.is_file() and cur.stat().st_size > 0, f"Invalid or empty asset file ({label}): {cur}"


def verify_case_sensitive_evidence_paths(payload: Dict[str, Any], base_dir: Path) -> tuple[int, int]:
    """Verify every evidence file and partner logo path exists on disk with exact case-sensitive matching."""
    verified_files = 0
    for log in payload.get("logs", []):
        for f in log.get("evidenceFiles", []):
            assert_case_sensitive_relpath(base_dir, f.get("relative_path", ""), str(log.get("collabId")))
            verified_files += 1
    verified_logos = 0
    for p in payload.get("partners", []):
        lp = p.get("logoPath")
        if lp:
            assert_case_sensitive_relpath(base_dir, lp, str(p.get("id")))
            verified_logos += 1
    return verified_files, verified_logos


def render_and_validate_html(payload: Dict[str, Any], out_path: Path, base_dir: Path) -> tuple[int, int]:
    """Verify asset paths, inject payload JSON, check privacy tokens, and write HTML output."""
    verified_files, verified_logos = verify_case_sensitive_evidence_paths(payload, base_dir)
    payload_json = json.dumps(payload, ensure_ascii=False)
    html_out = HTML_TEMPLATE.replace("__DASHBOARD_PAYLOAD_JSON__", payload_json)

    for tok in BANNED_HTML_TOKENS:
        assert tok.lower() not in html_out.lower(), f"BANNED TOKEN FOUND IN HTML: {tok}"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_out, encoding="utf-8")
    return verified_files, verified_logos


def main() -> None:
    payload = build_dashboard_payload()
    vf_sub, vl_sub = render_and_validate_html(payload, OUT_HTML, OUT_HTML.parent)
    print(f"DASHBOARD_BUILT: {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes, verified_files={vf_sub}, verified_logos={vl_sub})")

    root_payload = rewrite_payload_for_root(payload)
    for log in root_payload.get("logs", []):
        for f in log.get("evidenceFiles", []):
            assert not f.get("relative_path", "").startswith("./bukti_file/"), "Unrewritten relative_path remained"
    for p in root_payload.get("partners", []):
        lp = p.get("logoPath")
        if lp:
            assert not lp.startswith("./logo_mitra/"), "Unrewritten logoPath remained"
    vf_root, vl_root = render_and_validate_html(root_payload, ROOT_INDEX_HTML, ROOT)
    root_html = ROOT_INDEX_HTML.read_text(encoding="utf-8")
    assert "<base " not in root_html.lower(), "Unexpected <base> tag found in root index.html"
    print(f"ROOT_INDEX_BUILT: {ROOT_INDEX_HTML} ({ROOT_INDEX_HTML.stat().st_size:,} bytes, verified_files={vf_root}, verified_logos={vl_root})")


if __name__ == "__main__":
    main()
