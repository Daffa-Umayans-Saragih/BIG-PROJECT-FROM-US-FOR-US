"""Phase 2: Deep Web, YouTube, Social, PDF & Screenshot Evidence Hunter (YCIST Ecosystem)."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import random
import re
import ssl
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

import certifi
import httpx
import pymupdf
from bs4 import BeautifulSoup
from PIL import Image, ImageOps
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ANTIG = ROOT / "Informasi" / "antigravity"
WEB_SCRAPE_DIR = ANTIG / "web_scrape"
LOCAL_MAP_JSON = WEB_SCRAPE_DIR / "2026-12-09_local_evidence_map.json"
OUT_JSON = WEB_SCRAPE_DIR / "2026-12-09_deep_evidence_enriched.json"
BUKTI_DIR = ROOT / "Informasi" / "master_data" / "laporan_akhir" / "bukti_file"
PROFILE_DIR = ROOT / ".browser_profile"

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

# Verified Phase 2 web & YouTube evidence discovered & full-text verified against exact collaboration scope
VERIFIED_EXTRA_LINKS: Dict[str, List[Dict[str, Any]]] = {
    "CLB-005": [
        {
            "url": "https://www.instagram.com/p/CJdtSWPgZyS/",
            "platform": "Instagram",
            "title": "KCL ASEAN Society: 'Sea of Change Episode 6: A Conversation about Education Inequality is now up on Spotify and Anchor!'",
            "domain": "Instagram @kclseasoc",
            "published_date": "2020-12-31",
            "evidence_note": "Akun resmi King's College London ASEAN Society (@kclseasoc) mempublikasikan rilis podcast kolaboratif Episode 6 bersama YCIST, NIF, dan SabangMerauke.",
        },
        {
            "url": "https://www.nusantaraif.com/",
            "platform": "Website Resmi",
            "title": "Situs Resmi Nusantara Innovation Forum (Mitra Co-Host Sea of Change Episode 6)",
            "domain": "nusantaraif.com",
            "published_date": "2021-01-31",
            "evidence_note": "Profil resmi Nusantara Innovation Forum selaku kolaborator episode podcast Education Inequality bersama KCL ASEAN Society dan YCIST.",
        },
    ],
    "CLB-008": [
        {
            "url": "https://www.instagram.com/inki.association/",
            "platform": "Instagram",
            "title": "Akun Resmi INKI Association (@inki.association) — Mitra Speed Networking Outreach SMA YPSIM",
            "domain": "Instagram @inki.association",
            "published_date": "2021-04-10",
            "evidence_note": "Profil resmi INKI Association selaku penyelenggara kolaboratif Speed Networking Outreach bersama YCIST untuk siswa SMA YPSIM.",
        },
    ],
    "CLB-009": [
        {
            "url": "https://www.instagram.com/smasultaniskandarmuda/",
            "platform": "Instagram",
            "title": "Akun Resmi SMA Sultan Iskandar Muda Medan (@smasultaniskandarmuda) — Tuan Rumah Speed Networking Outreach",
            "domain": "Instagram @smasultaniskandarmuda",
            "published_date": "2021-04-10",
            "evidence_note": "Profil resmi SMA YPSIM sebagai sekolah penerima manfaat program Speed Networking Outreach bersama INKI Association.",
        },
    ],
    "CLB-012": [
        {
            "url": "https://bpmpntt.kemendikdasmen.go.id/berita/praktik-baik-penerapan-profil-pelajar-pancasila-di-ypsim-medan/",
            "platform": "Website Resmi",
            "title": "Praktik Baik Penerapan Profil Pelajar Pancasila di YPSIM Medan – BPMP Kemendikdasmen",
            "domain": "bpmpntt.kemendikdasmen.go.id",
            "published_date": "2022-01",
            "evidence_note": "Portal resmi Kemendikdasmen mendokumentasikan kunjungan Kepala BSKAP Anindito Aditomo ke YPSIM Medan terkait praktik baik Profil Pelajar Pancasila.",
        },
        {
            "url": "https://edukasi.kompas.com/read/2022/01/19/194706871/seperti-ini-praktik-baik-penerapan-profil-pelajar-pancasila-di-sekolah",
            "platform": "Portal Berita",
            "title": "Seperti Ini Praktik Baik Penerapan Profil Pelajar Pancasila di Sekolah (YPSIM Medan) – Kompas.com",
            "domain": "edukasi.kompas.com",
            "published_date": "2022-01-19",
            "evidence_note": "Liputan nasional Kompas Edukasi atas kunjungan Kepala BSKAP Kemendikbudristek ke Perguruan Sultan Iskandar Muda (YPSIM) pada Januari 2022.",
        },
    ],
    "CLB-014": [
        {
            "url": "https://rri.co.id/medan/regional/106800/mengubah-hidup-bersama-tanoto-foundation",
            "platform": "Portal Berita",
            "title": "Mengubah Hidup Bersama Tanoto Foundation (Rekam Kemitraan Pendidikan di YPSIM Medan) – RRI.co.id",
            "domain": "rri.co.id",
            "published_date": "2022",
            "evidence_note": "Liputan Radio Republik Indonesia (RRI Medan) mengenai dampak program Tanoto Foundation bersama sekolah mitra termasuk YPSIM Medan.",
        },
        {
            "url": "https://www.indonesiarichest.net/id/belajar-dari-sukanto-tanoto-membangun-kesuksesan/",
            "platform": "Portal Berita",
            "title": "Liputan Kolaborasi Beasiswa & Pengembangan Pendidikan Tanoto Foundation di YPSIM Medan",
            "domain": "indonesiarichest.net",
            "published_date": "2022",
            "evidence_note": "Artikel mencatat dukungan program beasiswa serta pelatihan guru Tanoto Foundation bagi Yayasan Perguruan Sultan Iskandar Muda.",
        },
    ],
    "CLB-015": [
        {
            "url": "https://www.youtube.com/watch?v=-PQowLEShS4",
            "platform": "YouTube",
            "title": "Nadiem Makarim Melakukan Peletakan Batu Pertama Pembangunan Universitas Satya Terra Bhinneka",
            "domain": "YouTube (Tribun MedanTV)",
            "published_date": "2022-08-26",
            "evidence_note": "Liputan video Tribun MedanTV mengenai peletakan batu pertama pembangunan USTB bersama Mendikbudristek Nadiem Makarim.",
        },
        {
            "url": "https://www.youtube.com/watch?v=YHIqMxmI7EA",
            "platform": "YouTube",
            "title": "Ulang Tahun YPSIM ke-35 dan Peletakan Batu Pertama Universitas Satya Terra Bhinneka",
            "domain": "YouTube (SMKS Sultan Iskandar Muda)",
            "published_date": "2022-08-30",
            "evidence_note": "Dokumentasi video resmi sekolah YPSIM atas perayaan HUT ke-35 dan seremoni pendirian USTB Agustus 2022.",
        },
        {
            "url": "https://www.youtube.com/watch?v=S5wbSFNrnjo",
            "platform": "YouTube",
            "title": "Peletakan Batu Pertama Universitas Satya Terra Bhinneka oleh Mendikbudristek Nadiem Anwar Makarim",
            "domain": "YouTube (TK Swasta Sultan Iskandar Muda)",
            "published_date": "2022-08-26",
            "evidence_note": "Rekaman acara peresmian izin pendirian SK No. 601/E/O/2022 dan peletakan batu pertama kampus USTB.",
        },
    ],
    "CLB-016": [
        {
            "url": "https://www.youtube.com/watch?v=cpEOmVis7JU",
            "platform": "YouTube",
            "title": "Peluncuran Buku Biografi Dokter Sofyan Tan 'Dokter Penakluk Badai' (Medan, 24 September 2022)",
            "domain": "YouTube (Matakail Communication)",
            "published_date": "2022-09-24",
            "evidence_note": "Rekaman lengkap acara peluncuran buku biografi dr. Sofyan Tan terbitan Penerbit Buku Kompas di Medan.",
        },
        {
            "url": "https://www.youtube.com/watch?v=KUzpNq9XOpI",
            "platform": "YouTube",
            "title": "Dokumentasi Peluncuran Buku Biografi Sofyan Tan Dokter Penakluk Badai",
            "domain": "YouTube (MOHAN ENTERTAINMENT)",
            "published_date": "2022-09-26",
            "evidence_note": "Cuplikan video publik peluncuran buku biografi 'Sofyan Tan: Dokter Penakluk Badai' pada September 2022.",
        },
        {
            "url": "https://perpustakaan.kemendagri.go.id/opac/index.php?p=show_detail&id=8316",
            "platform": "Website Resmi",
            "title": "Katalog Perpustakaan Kemendagri RI: Sofyan Tan — Dokter Penakluk Badai (Penerbit Buku Kompas, 2022)",
            "domain": "perpustakaan.kemendagri.go.id",
            "published_date": "2022",
            "evidence_note": "Entri katalog resmi Perpustakaan Kementerian Dalam Negeri RI yang mencatat data bibliografis Penerbit Buku Kompas 2022.",
        },
        {
            "url": "https://siquest.uajy.ac.id/Description/0000061477",
            "platform": "Website Resmi",
            "title": "Katalog Perpustakaan UAJY: Sofyan Tan Dokter Penakluk Badai / J. Anto (Kompas Media Nusantara, 2022)",
            "domain": "siquest.uajy.ac.id",
            "published_date": "2022",
            "evidence_note": "Rekam bibliografi resmi perpustakaan Universitas Atma Jaya Yogyakarta atas terbitan Penerbit Buku Kompas tahun 2022.",
        },
        {
            "url": "https://ebooks.gramedia.com/id/buku/sofyan-tan-dokter-penakluk-badai",
            "platform": "Website Resmi",
            "title": "Gramedia Digital: E-Book Sofyan Tan — Dokter Penakluk Badai (Penerbit Buku Kompas)",
            "domain": "ebooks.gramedia.com",
            "published_date": "2022",
            "evidence_note": "Halaman distribusi resmi edisi digital buku biografi dr. Sofyan Tan terbitan Penerbit Buku Kompas.",
        },
    ],
    "CLB-029": [
        {
            "url": "https://www.greenberita.com/2023/12/program-sofyan-tan-scholarship-ujudkan.html",
            "platform": "Portal Berita",
            "title": "Program Sofyan Tan Scholarship Wujudkan Impian Anak Kurang Mampu Menikmati Pendidikan Tinggi (Menyebut Mahasiswa USU)",
            "domain": "greenberita.com",
            "published_date": "2023-12",
            "evidence_note": "Berita media daring mengenai penyaluran Program Sofyan Tan Scholarship bagi mahasiswa berprestasi di perguruan tinggi termasuk USU.",
        },
        {
            "url": "https://ypsim.com/program-unggulan/beasiswa/sofyan-tan",
            "platform": "Website Resmi",
            "title": "Program Beasiswa Sofyan Tan Scholarship — Laman Resmi YPSIM",
            "domain": "ypsim.com",
            "published_date": "2023",
            "evidence_note": "Halaman resmi Yayasan Perguruan Sultan Iskandar Muda yang menjelaskan skema dan penerima Beasiswa Sofyan Tan Scholarship.",
        },
        {
            "url": "https://luarkampus.id/kelas/208",
            "platform": "Blog/Komunitas",
            "title": "Panduan Pendaftaran & Bimbingan Program Beasiswa Sofyan Tan (Luarkampus.id)",
            "domain": "luarkampus.id",
            "published_date": "2023",
            "evidence_note": "Laman informasi komunitas beasiswa yang mendokumentasikan panduan Program Beasiswa Sofyan Tan Scholarship.",
        },
        {
            "url": "https://www.youtube.com/watch?v=Hwk2Sjys9Zk",
            "platform": "YouTube",
            "title": "Irvan Richardo, Alumni SD-SMA YPSIM dan Penerima Beasiswa Sofyan Tan Scholarship",
            "domain": "YouTube (Yayasan Perguruan Sultan Iskandar Muda)",
            "published_date": "2023-04-11",
            "evidence_note": "Video profil resmi YPSIM menampilkan penerima manfaat Sofyan Tan Scholarship.",
        },
    ],
    "CLB-035": [
        {
            "url": "https://medan.inews.id/read/449940/diskusi-interaktif-ycist-menggali-makna-kerukunan-dan-kesetaraan",
            "platform": "Portal Berita",
            "title": "Diskusi Interaktif YCIST Menggali Makna Kerukunan dan Kesetaraan (FGD Harmony Talk)",
            "domain": "medan.inews.id",
            "published_date": "2024-05-30",
            "evidence_note": "Liputan iNewsMedan mengenai forum FGD Harmony Talk YCIST tempat akademisi UNIMED hadir sebagai narasumber pakar.",
        },
        {
            "url": "https://www.lensamedan.co.id/2024/05/agama-perkuat-kerukunan-untuk-wujudkan.html",
            "platform": "Portal Berita",
            "title": "Agama Perkuat Kerukunan untuk Wujudkan Perdamaian (FGD Harmony Talk YCIST) – Lensa Medan",
            "domain": "lensamedan.co.id",
            "published_date": "2024-05-30",
            "evidence_note": "Liputan LensaMedan atas rangkaian panel narasumber FGD Harmony Talk YCIST di YPSIM Medan.",
        },
    ],
    "CLB-059": [
        {
            "url": "https://satyaterrabhinneka.ac.id/partnership/climate-u/",
            "platform": "Website Resmi",
            "title": "ST Bhinneka & Climate-U Network | Universitas Satya Terra Bhinneka",
            "domain": "satyaterrabhinneka.ac.id",
            "published_date": "2026",
            "evidence_note": "Laman resmi Universitas Satya Terra Bhinneka yang mendokumentasikan jejaring keberlanjutan Climate-U dan kolaborasi pendidikan iklim.",
        },
        {
            "url": "https://rise.satyaterrabhinneka.ac.id/category/events/",
            "platform": "Website Resmi",
            "title": "Arsip Events Centre for RISE USTB — InspirAction bersama YCIST & SLL",
            "domain": "rise.satyaterrabhinneka.ac.id",
            "published_date": "2026-03-07",
            "evidence_note": "Portal resmi Centre for RISE Universitas Satya Terra Bhinneka mencatat program InspirAction bersama YCIST dan SLL.",
        },
    ],
    "CLB-060": [
        {
            "url": "https://rise.satyaterrabhinneka.ac.id/category/events/",
            "platform": "Website Resmi",
            "title": "Arsip Events Centre for RISE USTB — Dokumentasi InspirAction bersama YCIST",
            "domain": "rise.satyaterrabhinneka.ac.id",
            "published_date": "2026-03-07",
            "evidence_note": "Arsip agenda resmi Centre for RISE USTB atas pelaksanaan seri literasi iklim InspirAction bersama YCIST.",
        },
    ],
    "CLB-061": [
        {
            "url": "https://rise.satyaterrabhinneka.ac.id/category/events/",
            "platform": "Website Resmi",
            "title": "Arsip Events Centre for RISE USTB — Dokumentasi InspirAction (RISE x SLL x YCIST)",
            "domain": "rise.satyaterrabhinneka.ac.id",
            "published_date": "2026-03-07",
            "evidence_note": "Publikasi resmi kampus mencatat sinergi SLL USTB, Centre for RISE, dan YCIST pada proyek InspirAction.",
        },
    ],
    "CLB-063": [
        {
            "url": "https://satyaterrabhinneka.ac.id/partnership/climate-u/",
            "platform": "Website Resmi",
            "title": "ST Bhinneka & Climate-U Network — Laman Kemitraan Resmi USTB",
            "domain": "satyaterrabhinneka.ac.id",
            "published_date": "2026",
            "evidence_note": "Laman resmi kemitraan Climate-U pada situs Universitas Satya Terra Bhinneka sebagai konteks jejaring riset pendukung acara.",
        },
    ],
    "CLB-064": [
        {
            "url": "https://kemdiktisaintek.go.id/news/article/mendiktisaintek-dorong-penguatan-kampus-tingkatkan-kualitas-riset-sains-dan-teknologi",
            "platform": "Website Resmi",
            "title": "Mendiktisaintek Dorong Penguatan Kampus Universitas Satya Terra Bhinneka — Kemdiktisaintek RI",
            "domain": "kemdiktisaintek.go.id",
            "published_date": "2026-06-29",
            "evidence_note": "Publikasi resmi Kemdiktisaintek mengenai kunjungan Mendiktisaintek ke USTB dalam kerangka kampus Diktisaintek Berdampak.",
        },
    ],
    "CLB-066": [
        {
            "url": "https://www.indorelawan.org/activity/dTl4Bd43/beneran-race-malang",
            "platform": "Website Resmi",
            "title": "Indorelawan — Beneran Race Medan (Lokasi: Museum Negeri Sumatera Utara)",
            "domain": "indorelawan.org",
            "published_date": "2026-09",
            "evidence_note": "Halaman resmi aktivitas relawan Indorelawan untuk penyelenggaraan Beneran Race Medan oleh Beneran Indonesia di Museum Negeri Sumatera Utara.",
        },
        {
            "url": "https://www.youtube.com/watch?v=ta8VvgnWiII",
            "platform": "YouTube",
            "title": "Museum Jadi Arena Game! Beneran Race di Museum Sumatera Utara (Liputan DAAI Magazine)",
            "domain": "YouTube (DAAI Magazine)",
            "published_date": "2026-11-17",
            "evidence_note": "Video liputan DAAI Magazine mendokumentasikan langsung pelaksanaan Beneran Race oleh Beneran Indonesia di Museum Negeri Sumatera Utara.",
        },
    ],
    "CLB-068": [
        {
            "url": "https://www.indorelawan.org/activity/dTl4Bd43/beneran-race-malang",
            "platform": "Website Resmi",
            "title": "Indorelawan — Beneran Race Medan bertempat di Museum Negeri Sumatera Utara",
            "domain": "indorelawan.org",
            "published_date": "2026-09",
            "evidence_note": "Halaman kegiatan resmi mencatat Museum Negeri Sumatera Utara sebagai lokasi pelaksanaan Beneran Race Medan.",
        },
        {
            "url": "https://www.youtube.com/watch?v=ta8VvgnWiII",
            "platform": "YouTube",
            "title": "Museum Jadi Arena Game! Cara Unik Belajar Sejarah Sumatera Utara (Beneran Race — DAAI Magazine)",
            "domain": "YouTube (DAAI Magazine)",
            "published_date": "2026-11-17",
            "evidence_note": "Video DAAI TV menampilkan aktivitas permainan edukasi sejarah Beneran Race di dalam gedung Museum Negeri Sumatera Utara.",
        },
    ],
    "CLB-069": [
        {
            "url": "https://www.youtube.com/watch?v=kH3S3pacPXA",
            "platform": "YouTube",
            "title": "Siaran Langsung BASKETBALL 3X3 PIALA KEMENPORA (19 September 2026)",
            "domain": "YouTube (TV.ISOIKI)",
            "published_date": "2026-09-19",
            "evidence_note": "Rekaman siaran langsung pertandingan Basketball 3x3 Piala Kemenpora pada tanggal pelaksanaan acara (19 Sep 2026).",
        },
    ],
    "CLB-070": [
        {
            "url": "https://www.youtube.com/watch?v=kH3S3pacPXA",
            "platform": "YouTube",
            "title": "Siaran Langsung BASKETBALL 3X3 PIALA KEMENPORA (19 September 2026)",
            "domain": "YouTube (TV.ISOIKI)",
            "published_date": "2026-09-19",
            "evidence_note": "Rekaman streaming turnamen Basketball 3x3 Piala Kemenpora bersama Komisi X DPR RI dan YCIST.",
        },
    ],
    "CLB-071": [
        {
            "url": "https://sumut.antaranews.com/berita/329546/sofyan-tan-serahkan-bantuan-bola-basket-ke-perbasi-sumut",
            "platform": "Portal Berita",
            "title": "Sofyan Tan Serahkan Bantuan Peralatan Basket Kemenpora ke Perbasi Sumut — ANTARA News",
            "domain": "sumut.antaranews.com",
            "published_date": "2017",
            "evidence_note": "Arsip historis ANTARA News mengenai rekam sinergi pembinaan bola basket dr. Sofyan Tan bersama Kemenpora dan Perbasi Sumut.",
        },
        {
            "url": "https://www.gesuri.id/serba-serbi/gebrakan-sofyan-kemenpora-di-st-bhinneka-gelar-3x3-basketball-berhadiah-beasiswa-hingga-ungkap-rahasia-jantung-kedua-b2qbqZbieq",
            "platform": "Portal Berita",
            "title": "Gebrakan Sofyan & Kemenpora di ST Bhinneka: Gelar 3x3 Basketball Berhadiah Beasiswa (Menyebut Perbasi Sumut)",
            "domain": "gesuri.id",
            "published_date": "2026-09-22",
            "evidence_note": "Liputan Gesuri.id menyebut partisipasi Ketua Perbasi Sumut Iwan Hartono Alam bersama Kemenpora, dr. Sofyan Tan, dan YCIST.",
        },
    ],
    "CLB-079": [
        {
            "url": "https://www.gesuri.id/serba-serbi/gebrakan-sofyan-kemenpora-di-st-bhinneka-gelar-3x3-basketball-berhadiah-beasiswa-hingga-ungkap-rahasia-jantung-kedua-b2qbqZbieq",
            "platform": "Portal Berita",
            "title": "Liputan Turnamen 3x3 Basketball ST Bhinneka — Gesuri.id",
            "domain": "gesuri.id",
            "published_date": "2026-09-22",
            "evidence_note": "Artikel lengkap rangkaian Turnamen Basket 3x3 Piala Kemenpora & YCIST di ST Bhinneka.",
        },
    ],
    "CLB-081": [
        {
            "url": "https://www.sit-khairulimam.sch.id/",
            "platform": "Website Resmi",
            "title": "Situs Resmi Sekolah Islam Terpadu (SMP IT) Khairul Imam Medan",
            "domain": "sit-khairulimam.sch.id",
            "published_date": "2026",
            "evidence_note": "Situs resmi SMP IT Khairul Imam Medan selaku sekolah lokasi implementasi Aksi Nyata GerakDampak Academy YCIST.",
        },
    ],
    "CLB-082": [
        {
            "url": "https://smamdamedan.sch.id/",
            "platform": "Website Resmi",
            "title": "Situs Resmi SMA Muhammadiyah 02 Medan",
            "domain": "smamdamedan.sch.id",
            "published_date": "2026",
            "evidence_note": "Situs resmi SMA Muhammadiyah 02 Medan selaku sekolah lokasi implementasi Aksi Nyata P3K & PMR GerakDampak Academy.",
        },
    ],
}

# Clean screenshot queue targets: map collab_id -> list of (url, file_type, caption)
SCREENSHOT_PRIORITIES: Dict[str, List[Tuple[str, str, str]]] = {
    "CLB-005": [("https://www.instagram.com/p/CJdtSWPgZyS/", "Screenshot Sosmed", "Screenshot Post Resmi @kclseasoc (Sea of Change Episode 6)")],
    "CLB-008": [("https://www.instagram.com/p/CObWXTRM1dQ/", "Screenshot Sosmed", "Screenshot Post Speed Networking Outreach SMA YPSIM")],
    "CLB-009": [("https://www.instagram.com/p/CObWXTRM1dQ/", "Screenshot Sosmed", "Screenshot Post Kolaborasi YCIST x INKI Association")],
    "CLB-012": [
        ("https://bpmpntt.kemendikdasmen.go.id/berita/praktik-baik-penerapan-profil-pelajar-pancasila-di-ypsim-medan/", "Screenshot Berita", "Portal Resmi Kemendikdasmen: Kunjungan BSKAP ke YPSIM Medan (2022)"),
        ("https://edukasi.kompas.com/read/2022/01/19/194706871/seperti-ini-praktik-baik-penerapan-profil-pelajar-pancasila-di-sekolah", "Screenshot Berita", "Liputan Kompas Edukasi: Praktik Baik Profil Pelajar Pancasila di YPSIM Medan"),
        ("https://www.kalderanews.com/2022/01/yuk-belajar-profil-pelajar-pancasila-di-yayasan-perguruan-sultan-iskandar-muda-medan/", "Screenshot Berita", "Berita KalderaNews: Kepala BSKAP Kemendikbudristek Mengunjungi YPSIM (Jan 2022)"),
    ],
    "CLB-013": [("https://www.instagram.com/p/CbFOKA1JIqx/", "Screenshot Sosmed", "Post Resmi @anakasuhsultaniskandarmuda: Donasi Komunitas ARMY Medan (2022)")],
    "CLB-014": [
        ("https://www.instagram.com/p/CfdEnmaJ9GQ/", "Screenshot Sosmed", "Post Resmi @anakasuhsultaniskandarmuda: Pembinaan bersama Tanoto Foundation (2022)"),
        ("https://rri.co.id/medan/regional/106800/mengubah-hidup-bersama-tanoto-foundation", "Screenshot Berita", "Berita RRI Medan: Mengubah Hidup Bersama Tanoto Foundation (YPSIM)"),
    ],
    "CLB-015": [
        ("https://www.suaratani.com/2022/08/cegah-anak-tidak-mampu-tak-bisa-kuliah.html", "Screenshot Berita", "Berita SuaraTani: Peletakan Batu Pertama Universitas Satya Terra Bhinneka (Agu 2022)"),
        ("https://www.instagram.com/p/ChriByYgzEV/", "Screenshot Sosmed", "Post IG Peletakan Batu Pertama USTB bersama Mendikbudristek RI (Agu 2022)"),
        ("https://www.youtube.com/watch?v=-PQowLEShS4", "Screenshot Video/Web", "Video Tribun MedanTV: Nadiem Makarim Peletakan Batu Pertama USTB"),
    ],
    "CLB-016": [
        ("https://perpustakaan.kemendagri.go.id/opac/index.php?p=show_detail&id=8316", "Screenshot Video/Web", "Katalog Resmi Perpustakaan Kemendagri: Sofyan Tan Dokter Penakluk Badai (Kompas, 2022)"),
        ("https://siquest.uajy.ac.id/Description/0000061477", "Screenshot Video/Web", "Katalog Bibliografi UAJY: Penerbit Buku Kompas — Sofyan Tan Dokter Penakluk Badai"),
        ("https://www.youtube.com/watch?v=cpEOmVis7JU", "Screenshot Video/Web", "Video Peluncuran Buku Biografi Dokter Sofyan Tan (Sep 2022)"),
    ],
    "CLB-017": [("https://www.instagram.com/p/CjI4fO4p1v1/", "Screenshot Sosmed", "Post Resmi YPSIM x Lions Club Medan Lestari: Pembagian 444 Kacamata Gratis (2022)")],
    "CLB-021": [
        ("https://analisadaily.com/berita/baca/2023/09/16/1046105/lulusan-universitas-satya-terra-bhinneka-diharapkan-jadi-bagian-indonesia-emas-2045/", "Screenshot Berita", "Analisadaily: PKKMB Perdana Universitas Satya Terra Bhinneka & Sofyan Tan Scholarship (Sep 2023)"),
        ("https://www.rmolsumut.id/sekjen-kemenristek-apresiasi-universitas-satya-terra-bhinneka", "Screenshot Berita", "RMOLSUMUT: Liputan PKKMB USTB & Sofyan Tan Scholarship YCIST (Sep 2023)"),
    ],
    "CLB-022": [("https://analisadaily.com/berita/baca/2023/09/16/1046105/lulusan-universitas-satya-terra-bhinneka-diharapkan-jadi-bagian-indonesia-emas-2045/", "Screenshot Berita", "Liputan Analisadaily.com: PKKMB USTB & Sofyan Tan Scholarship YCIST (2023)")],
    "CLB-023": [("https://www.rmolsumut.id/sekjen-kemenristek-apresiasi-universitas-satya-terra-bhinneka", "Screenshot Berita", "Liputan RMOLSUMUT.ID: PKKMB ST Bhinneka & YCIST (2023)")],
    "CLB-029": [
        ("https://www.greenberita.com/2023/12/program-sofyan-tan-scholarship-ujudkan.html", "Screenshot Berita", "GreenBerita: Program Sofyan Tan Scholarship Mahasiswa Perguruan Tinggi termasuk USU"),
        ("https://ypsim.com/program-unggulan/beasiswa/sofyan-tan", "Screenshot Video/Web", "Halaman Resmi YPSIM: Program Beasiswa Sofyan Tan Scholarship"),
    ],
    "CLB-035": [
        ("https://rmolsumut.id/fgd-ycist-perkaya-pemahaman-keberagaman-kerukunan-dan-kesetaraan", "Screenshot Berita", "RMOLSUMUT: Narasumber Antropologi UNIMED pada FGD Harmony Talk YCIST (Mei 2024)"),
        ("https://medan.inews.id/read/449940/diskusi-interaktif-ycist-menggali-makna-kerukunan-dan-kesetaraan", "Screenshot Berita", "iNewsMedan: Diskusi Interaktif FGD Harmony Talk YCIST (Mei 2024)"),
    ],
    "CLB-036": [("https://rmolsumut.id/fgd-ycist-perkaya-pemahaman-keberagaman-kerukunan-dan-kesetaraan", "Screenshot Berita", "Liputan RMOLSUMUT: FGD Harmony Talk Exploring Diversity and Peace Empowerment")],
    "CLB-037": [("https://medan.inews.id/read/449940/diskusi-interaktif-ycist-menggali-makna-kerukunan-dan-kesetaraan", "Screenshot Berita", "Liputan iNewsMedan.id: FGD Harmony Talk YCIST")],
    "CLB-038": [("https://www.lensamedan.co.id/2024/05/agama-perkuat-kerukunan-untuk-wujudkan.html", "Screenshot Berita", "Liputan LensaMedan: FGD Harmony Talk YCIST")],
    "CLB-044": [("https://analisadaily.com/berita/baca/2024/11/03/1057116/ycist-luncurkan-harmony-cards-a-journey-for-peace/", "Screenshot Berita", "Liputan Analisadaily.com: Peluncuran Harmony Cards YCIST (Nov 2024)")],
    "CLB-045": [("https://www.rmolsumut.id/yayasan-cahaya-inspirasi-sofyan-tan-luncurkan-harmony-cards", "Screenshot Berita", "Liputan RMOLSUMUT.ID: Peluncuran Harmony Cards YCIST (Nov 2024)")],
    "CLB-046": [("https://medan.inews.id/read/514581/harmony-cards-inisiatif-ycist-dan-indika-foundation-untuk-memahami-keberagaman", "Screenshot Berita", "Liputan iNewsMedan.id: Peluncuran Harmony Cards YCIST & Indika Foundation (Nov 2024)")],
    "CLB-047": [("https://www.lensamedan.co.id/2024/11/ycist-luncurkan-harmony-cards-journey.html", "Screenshot Berita", "Liputan LensaMedan: Peluncuran Harmony Cards YCIST (Nov 2024)")],
    "CLB-048": [("https://www.kitakininews.co.id/news/15650/peluncuran-harmony-cards-untuk-promosi-perdamaian-di-indonesia/", "Screenshot Berita", "Liputan Kitakini News: Peluncuran Harmony Cards & Pendidikan Dialogis (Nov 2024)")],
    "CLB-050": [("https://jabfungptp.kemendikdasmen.go.id/index.php/2024/11/21/ptp-connect-2024-ajang-kolaborasi-dan-inovasi-teknologi-pembelajaran", "Screenshot Video/Web", "Portal Resmi Pusdatin Kemendikdasmen: Dokumentasi PTP Connect 2024")],
    "CLB-064": [("https://kemdiktisaintek.go.id/news/article/mendiktisaintek-dorong-penguatan-kampus-tingkatkan-kualitas-riset-sains-dan-teknologi", "Screenshot Video/Web", "Portal Resmi Kemdiktisaintek: Penguatan Kampus USTB Diktisaintek Berdampak")],
    "CLB-066": [
        ("https://www.indorelawan.org/activity/dTl4Bd43/beneran-race-malang", "Screenshot Video/Web", "Indorelawan: Informasi Resmi Kegiatan Beneran Race Medan di Museum Negeri Sumut"),
        ("https://www.youtube.com/watch?v=ta8VvgnWiII", "Screenshot Video/Web", "Liputan Video DAAI Magazine: Beneran Race di Museum Negeri Sumatera Utara"),
    ],
    "CLB-067": [("https://www.indorelawan.org/activity/dTl4Bd43/beneran-race-malang", "Screenshot Video/Web", "Bukti Lokasi Museum Negeri Sumatera Utara (UPTD Disbudparekraf) pada Beneran Race Medan")],
    "CLB-068": [
        ("https://www.indorelawan.org/activity/dTl4Bd43/beneran-race-malang", "Screenshot Video/Web", "Indorelawan: Beneran Race Medan bertempat di Museum Negeri Sumatera Utara"),
        ("https://www.youtube.com/watch?v=ta8VvgnWiII", "Screenshot Video/Web", "DAAI Magazine: Permainan Edukasi Beneran Race di Museum Negeri Sumatera Utara"),
    ],
    "CLB-071": [
        ("https://www.gesuri.id/serba-serbi/gebrakan-sofyan-kemenpora-di-st-bhinneka-gelar-3x3-basketball-berhadiah-beasiswa-hingga-ungkap-rahasia-jantung-kedua-b2qbqZbieq", "Screenshot Berita", "Gesuri.id: Turnamen 3x3 Basketball Kemenpora x YCIST Menyebut Perbasi Sumut"),
        ("https://sumut.antaranews.com/berita/329546/sofyan-tan-serahkan-bantuan-bola-basket-ke-perbasi-sumut", "Screenshot Berita", "ANTARA News Sumut: Sinergi dr. Sofyan Tan & Perbasi Sumatera Utara"),
    ],
    "CLB-072": [("https://analisadaily.com/berita/baca/2026/09/20/1077764/gebrakan-sofyan-tan-dan-kemenpora-di-st-bhinneka-ajang-3x3-basketball-bertabur-beasiswa-hingga-rahasia-jantung-kedua-manusia", "Screenshot Berita", "Liputan Analisadaily.com: Kampanye GEMAR & Basketball 3x3 Piala Kemenpora (Sep 2026)")],
    "CLB-073": [("https://www.lensamedan.co.id/2026/09/gebrakan-sofyan-tan-dan-kemenpora-di-st.html", "Screenshot Berita", "Liputan LensaMedan: Kampanye GEMAR & Basketball 3x3 di ST Bhinneka (Sep 2026)")],
    "CLB-074": [("https://www.kitakininews.co.id/tag/Yayasan-Cahaya-Inspirasi-Sofyan-Tan/", "Screenshot Berita", "Indeks Peliputan Kitakini News terkait Yayasan Cahaya Inspirasi Sofyan Tan")],
    "CLB-075": [("https://www.gesuri.id/serba-serbi/gebrakan-sofyan-kemenpora-di-st-bhinneka-gelar-3x3-basketball-berhadiah-beasiswa-hingga-ungkap-rahasia-jantung-kedua-b2qbqZbieq", "Screenshot Berita", "Liputan Gesuri.id Mencatat Kingston School Medan Meraih Juara 2 Turnamen 3x3 (Sep 2026)")],
    "CLB-076": [("https://www.gesuri.id/serba-serbi/gebrakan-sofyan-kemenpora-di-st-bhinneka-gelar-3x3-basketball-berhadiah-beasiswa-hingga-ungkap-rahasia-jantung-kedua-b2qbqZbieq", "Screenshot Berita", "Liputan Gesuri.id Mencatat PrimeOne School Medan Meraih Juara 3 Turnamen 3x3 (Sep 2026)")],
    "CLB-077": [("https://analisadaily.com/berita/baca/2026/09/20/1077764/gebrakan-sofyan-tan-dan-kemenpora-di-st-bhinneka-ajang-3x3-basketball-bertabur-beasiswa-hingga-rahasia-jantung-kedua-manusia", "Screenshot Berita", "Liputan Analisadaily Mencatat SMA Negeri 1 Medan Juara Kategori Putri Turnamen 3x3")],
    "CLB-078": [("https://analisadaily.com/berita/baca/2026/09/20/1077764/gebrakan-sofyan-tan-dan-kemenpora-di-st-bhinneka-ajang-3x3-basketball-bertabur-beasiswa-hingga-rahasia-jantung-kedua-manusia", "Screenshot Berita", "Liputan Analisadaily Mencatat SMA Negeri 13 Medan Juara 3 Putri Turnamen 3x3")],
    "CLB-081": [("https://www.kompasiana.com/adindaameliaputri8038/6af428dbed64154e634ec576/aksi-nyata-gerakdampak-academy-dari-sosialisasi-hingga-edukasi", "Screenshot Berita", "Artikel Kompasiana & Foto Dokumentasi Aksi Nyata GerakDampak Academy di SMP IT Khairul Imam")],
    "CLB-082": [("https://www.kompasiana.com/adindaameliaputri8038/6af428dbed64154e634ec576/aksi-nyata-gerakdampak-academy-dari-sosialisasi-hingga-edukasi", "Screenshot Berita", "Artikel Kompasiana & Foto Dokumentasi Aksi Nyata GerakDampak Academy di SMA Muhammadiyah 02 Medan")],
}


def build_windows_ssl_ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.load_verify_locations(cafile=certifi.where())
    for store in ("ROOT", "CA"):
        try:
            for cert_bytes, encoding, _ in ssl.enum_certificates(store):
                if encoding == "x509_asn":
                    try:
                        ctx.load_verify_locations(cadata=cert_bytes)
                    except Exception:
                        pass
        except Exception:
            pass
    return ctx


def has_banned(text: str) -> bool:
    low = (text or "").lower()
    return any(b in low for b in BANNED_SUBSTRINGS)


def sanitize_filename(name: str, max_len: int = 70) -> str:
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_.")
    if not clean:
        clean = "evidence"
    return clean[:max_len]


def save_optimized_jpeg(src_path: Path, dst_path: Path, quality: int = 82) -> Tuple[bool, int, int]:
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGB")
        w, h = im.size
        if w > 1400:
            nh = max(1, int(h * (1400.0 / w)))
            im = im.resize((1400, nh), Image.Resampling.LANCZOS)
            w, h = im.size
        im.save(dst_path, format="JPEG", quality=quality, optimize=True, progressive=True)
    return dst_path.exists() and dst_path.stat().st_size > 0, w, h


def optimize_pil_image(im: Image.Image, dst_path: Path, quality: int = 82) -> Tuple[bool, int, int]:
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w, h = im.size
    if w > 1400:
        nh = max(1, int(h * (1400.0 / w)))
        im = im.resize((1400, nh), Image.Resampling.LANCZOS)
        w, h = im.size
    im.save(dst_path, format="JPEG", quality=quality, optimize=True, progressive=True)
    return dst_path.exists() and dst_path.stat().st_size > 0, w, h


def clean_link_metadata(link: Dict[str, Any], collab_meta: Dict[str, Any]) -> Dict[str, Any]:
    url = (link.get("url") or "").strip()
    plat = (link.get("platform") or "Portal Berita").strip()
    domain = (link.get("domain") or urlparse(url).netloc.replace("www.", "")).strip()
    if domain.lower() == plat.lower() and plat == "Instagram":
        domain = "Instagram"
    title = (link.get("title") or "").strip()
    if title.lower() == "projects" or len(title) < 12 or title.startswith("http") or title.startswith("Instagram (Instagram)"):
        if "CKsxpj0MhU8" in url:
            title = "Podcast SEA of Change Episode 6: Education Inequality (NIF x KCL ASEAN x YCIST x SabangMerauke)"
        elif "buku.kompas.id" in url:
            title = "Katalog Resmi Penerbit Buku Kompas (buku.kompas.id)"
        else:
            title = f"{domain}: {collab_meta['nama_program'][:78]}"
    pdate = str(link.get("published_date") or "").strip()
    if not pdate or pdate.lower() == "none":
        pdate = collab_meta["tanggal_pelaksanaan"] or "Tidak tercantum"
    # Clean ISO timestamps -> YYYY-MM-DD
    m_dt = re.match(r"^(20\d{2}-\d{2}-\d{2})", pdate)
    if m_dt:
        pdate = m_dt.group(1)
    note = (link.get("evidence_note") or "").strip()
    if not note:
        note = f"Memuat dokumentasi pada {domain} mengenai {collab_meta['nama_program'][:80]}."
    return {
        "url": url,
        "platform": plat,
        "title": title[:180],
        "domain": domain,
        "published_date": pdate,
        "evidence_note": note[:220],
    }


def enrich_links_and_hydrate(data: Dict[str, Any]) -> Dict[str, Any]:
    ctx = build_windows_ssl_ctx()
    # Collect web URLs that may benefit from HTML <title> / og:image / date hydration
    items = data["items"]

    # Merge VERIFIED_EXTRA_LINKS per collab
    for cid, extras in VERIFIED_EXTRA_LINKS.items():
        if cid not in items or items[cid].get("is_internal_sanitized"):
            continue
        existing_urls = {l["url"] for l in items[cid]["local_links"]}
        for ex in extras:
            if ex["url"] not in existing_urls and not has_banned(ex["url"]):
                items[cid]["local_links"].append(dict(ex))
                existing_urls.add(ex["url"])

    # Also share basketball 3x3 verified article images / metadata cleanly across tier 3 GEMAR if absent
    # Hydrate titles/dates for non-social web links via httpx when generic/missing
    url_cache: Dict[str, Dict[str, str]] = {}
    with httpx.Client(
        verify=ctx,
        follow_redirects=True,
        timeout=12,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0"},
    ) as client:
        for cid, meta in items.items():
            if meta.get("is_internal_sanitized"):
                continue
            for lnk in meta["local_links"]:
                u = lnk["url"]
                plat = lnk.get("platform", "")
                if plat in ("Instagram", "Dokumen PDF", "Facebook"):
                    continue
                if u in url_cache:
                    cinfo = url_cache[u]
                    if cinfo.get("title") and (not lnk.get("title") or lnk["title"].startswith(("Portal Berita (", "Website Resmi (", "Blog/Komunitas ("))):
                        lnk["title"] = cinfo["title"]
                    if cinfo.get("date") and (not lnk.get("published_date") or lnk["published_date"] == "Tidak tercantum"):
                        lnk["published_date"] = cinfo["date"]
                    if cinfo.get("og_image"):
                        lnk["_og_image"] = cinfo["og_image"]
                    continue
                if not lnk.get("title") or lnk["title"].startswith(("Portal Berita (", "Website Resmi (", "Blog/Komunitas (")) or "YouTube" in plat:
                    try:
                        r = client.get(u)
                        if r.status_code == 200 and "text/html" in (r.headers.get("content-type") or ""):
                            soup = BeautifulSoup(r.text[:120000], "html.parser")
                            og_t = soup.find("meta", attrs={"property": "og:title"})
                            tt = (og_t.get("content") if og_t else None) or (soup.title.string if soup.title else "")
                            tt = re.sub(r"\s+", " ", (tt or "").strip())
                            pub_m = soup.find("meta", attrs={"property": "article:published_time"})
                            dt = (pub_m.get("content") or "")[:10] if pub_m and pub_m.get("content") else ""
                            og_i = soup.find("meta", attrs={"property": "og:image"})
                            ogi = og_i.get("content") if og_i and og_i.get("content") else ""
                            url_cache[u] = {"title": tt, "date": dt, "og_image": ogi}
                            if tt and (not lnk.get("title") or lnk["title"].startswith(("Portal Berita (", "Website Resmi (", "Blog/Komunitas ("))):
                                lnk["title"] = tt
                            if dt and (not lnk.get("published_date") or lnk["published_date"] == "Tidak tercantum"):
                                lnk["published_date"] = dt
                            if ogi:
                                lnk["_og_image"] = ogi
                    except Exception:
                        url_cache[u] = {}

    # Final normalization of link dicts
    for cid, meta in items.items():
        if meta.get("is_internal_sanitized"):
            meta["evidence_links"] = []
            continue
        cleaned = []
        seen_u: Set[str] = set()
        for lnk in meta["local_links"]:
            u = lnk["url"]
            if u in seen_u or has_banned(u) or has_banned(lnk.get("title", "")):
                continue
            seen_u.add(u)
            cleaned.append(clean_link_metadata(lnk, meta))
        meta["evidence_links"] = cleaned
    return data


def dismiss_overlays_and_capture(page, url: str, out_jpg: Path) -> Tuple[bool, str]:
    """Navigate with headless Chromium, validate against login/captcha/404 walls, dismiss popups, and screenshot."""
    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=28000)
        status = resp.status if resp else 200
        if status >= 400 and status not in (403,):
            return False, f"HTTP_{status}"
        page.wait_for_timeout(1800)
        title = (page.title() or "").lower()
        body_txt = page.evaluate("() => (document.body ? document.body.innerText.slice(0, 1500) : '')").lower()

        if any(w in title for w in ("just a moment", "attention required", "404", "not found", "page not found", "site is down", "suspended")) or len(body_txt.strip()) < 40:
            return False, f"BLOCKED_OR_EMPTY ({title[:40]})"
        if any(c in body_txt for c in ("verify you are human", "checking your browser", "log in to instagram", "sign up for instagram")):
            return False, "WALL_OR_CAPTCHA"

        # Clean up fixed cookie banners / ads / tooltips / sticky bottom bars before capturing screenshot
        page.evaluate("""() => {
            document.querySelectorAll('[class*="cookie"], [id*="cookie"], [class*="popup"], [class*="modal-backdrop"], [class*="joyride"], [class*="tooltip"], [class*="popover"], [role="dialog"], .ad-box, .ads, [class*="close-ads"], [class*="driver-popover"]').forEach(el => {
                el.remove();
            });
            document.querySelectorAll('div, section').forEach(el => {
                const st = getComputedStyle(el);
                if ((st.position === 'fixed' || st.position === 'sticky') && (parseInt(st.zIndex || '0', 10) >= 10 || st.bottom === '0px')) {
                    el.remove();
                }
            });
            document.body.style.overflow = 'visible';
        }""")
        if "bpmpntt.kemendikdasmen.go.id" in url.lower():
            page.evaluate("() => window.scrollTo(0, 440)")
        elif "kompasiana.com" in url.lower():
            page.evaluate("""() => {
                document.querySelectorAll('div, span, button').forEach(el => {
                    if (el.innerText && el.innerText.includes('Vote TOP') && el.innerText.length < 220) {
                        el.remove();
                    }
                });
                const h1 = document.querySelector('h1');
                if (h1) h1.scrollIntoView({ block: 'start' });
                window.scrollBy(0, -40);
            }""")
        page.wait_for_timeout(350)

        tmp_png = out_jpg.with_suffix(".tmp.png")
        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(tmp_png), full_page=False)
        ok, w, h = save_optimized_jpeg(tmp_png, out_jpg, quality=82)
        if tmp_png.exists():
            tmp_png.unlink()
        return ok, f"OK_{w}x{h}"
    except Exception as ex:
        return False, f"ERR:{str(ex)[:60]}"


def capture_ig_posts_with_profile(targets: List[Tuple[str, str, str]]) -> Dict[str, List[Dict[str, Any]]]:
    """Open 1 clean Chrome Persistent Context session (human delays) to screenshot Tier 4A/KCL IG posts cleanly."""
    captured: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    if not targets:
        return captured

    pending: List[Tuple[str, str, str, Path, str]] = []
    for idx, (cid, url, caption) in enumerate(targets, start=1):
        sc_m = re.search(r"instagram\.com/(?:p|reel)/([A-Za-z0-9_-]+)", url)
        sc = sc_m.group(1) if sc_m else f"post{idx}"
        out_jpg = BUKTI_DIR / cid / sanitize_filename(f"ig_shot_{sc}.jpg")
        if out_jpg.exists() and out_jpg.stat().st_size > 15000:
            captured[cid].append({
                "relative_path": f"./bukti_file/{cid}/{out_jpg.name}",
                "file_name": out_jpg.name,
                "file_type": "Screenshot Sosmed",
                "caption": caption,
                "source_url": url,
            })
        else:
            pending.append((cid, url, caption, out_jpg, sc))

    if not pending or not PROFILE_DIR.exists():
        return captured

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            channel="chrome",
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
            viewport={"width": 1200, "height": 900},
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            for idx, (cid, url, caption, out_jpg, sc) in enumerate(pending, start=1):
                time.sleep(random.uniform(3.5, 5.8) if idx > 1 else 1.5)
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(3200)
                    cur_url = page.url.lower()
                    body = page.evaluate("() => (document.body ? document.body.innerText.slice(0, 1200) : '')").lower()
                    if "accounts/login" in cur_url or "log into instagram" in body or "challenge" in cur_url:
                        print(f"  IG_PROFILE_WALL skip {cid} {sc}: {cur_url[:60]}")
                        continue
                    # Focus screenshot on the main article element if present for crisp post framing
                    art = page.locator("article").first
                    tmp_png = out_jpg.with_suffix(".tmp.png")
                    out_jpg.parent.mkdir(parents=True, exist_ok=True)
                    if art.count() > 0:
                        art.screenshot(path=str(tmp_png))
                    else:
                        page.screenshot(path=str(tmp_png), full_page=False)
                    ok, w, h = save_optimized_jpeg(tmp_png, out_jpg, quality=84)
                    if tmp_png.exists():
                        tmp_png.unlink()
                    if ok:
                        captured[cid].append({
                            "relative_path": f"./bukti_file/{cid}/{out_jpg.name}",
                            "file_name": out_jpg.name,
                            "file_type": "Screenshot Sosmed",
                            "caption": caption,
                            "source_url": url,
                        })
                        print(f"  IG_SHOT_OK: {cid} -> {out_jpg.name} ({w}x{h})")
                except Exception as ex:
                    print(f"  IG_SHOT_ERR: {cid} {sc}: {str(ex)[:70]}")
        finally:
            context.close()
    return captured


def build_all_visual_files(data: Dict[str, Any]) -> Dict[str, Any]:
    items = data["items"]
    BUKTI_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Copy & Pillow-optimize local posters & IG photos (cap 18 per collab, prioritizing Poster/Flyer first)
    pdf_doc_cache: Dict[str, pymupdf.Document] = {}
    web_screenshot_cache: Dict[str, Path] = {}
    ctx = build_windows_ssl_ctx()

    for cid, meta in sorted(items.items()):
        if meta.get("is_internal_sanitized"):
            meta["evidence_files"] = []
            continue

        c_dir = BUKTI_DIR / cid
        c_dir.mkdir(parents=True, exist_ok=True)
        files_out: List[Dict[str, Any]] = []
        seen_hashes: Set[str] = set()

        def register_saved(dst: Path, ftype: str, cap: str, src_u: str) -> None:
            if not dst.exists() or dst.stat().st_size == 0 or has_banned(dst.name):
                return
            dg = hashlib.md5(dst.read_bytes()).hexdigest()
            if dg in seen_hashes:
                dst.unlink()
                return
            seen_hashes.add(dg)
            files_out.append({
                "relative_path": f"./bukti_file/{cid}/{dst.name}",
                "file_name": dst.name,
                "file_type": ftype,
                "caption": cap[:180],
                "source_url": src_u if not has_banned(src_u) else "",
            })

        # Sort local images: Poster/Flyer first, then Foto Dokumentasi
        cands = sorted(
            meta.get("local_image_candidates", []),
            key=lambda x: (0 if x["file_type"] == "Poster/Flyer" else 1, x["filename"]),
        )
        # Keep up to 18 distinct local images per collab so galleries are comprehensive & crisp
        for idx, cand in enumerate(cands[:18], start=1):
            src = Path(cand["source_path"])
            if not src.exists():
                continue
            prefix = "poster" if cand["file_type"] == "Poster/Flyer" else "foto"
            out_name = sanitize_filename(f"{prefix}_{idx:02d}_{src.name}")
            if not out_name.lower().endswith(".jpg"):
                out_name += ".jpg"
            dst = c_dir / out_name
            try:
                ok, _, _ = save_optimized_jpeg(src, dst, quality=82)
                if ok:
                    register_saved(dst, cand["file_type"], cand["caption"], cand.get("source_url", ""))
            except Exception:
                continue

        # 2. Render PyMuPDF PDF evidence pages
        for spec in meta.get("pdf_render_specs", []):
            pdf_name = spec["pdf_file"]
            pdf_path = ANTIG / "pdf_documents" / pdf_name
            if not pdf_path.exists():
                continue
            if pdf_name not in pdf_doc_cache:
                pdf_doc_cache[pdf_name] = pymupdf.open(pdf_path)
            doc = pdf_doc_cache[pdf_name]
            pno = int(spec["page"])
            if 1 <= pno <= len(doc):
                pix = doc[pno - 1].get_pixmap(matrix=pymupdf.Matrix(2.0, 2.0), alpha=False)
                pil_im = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                out_name = sanitize_filename(f"pdf_{pdf_path.stem[:24]}_hal{pno}.jpg")
                dst = c_dir / out_name
                ok, _, _ = optimize_pil_image(pil_im, dst, quality=84)
                if ok:
                    register_saved(dst, "Halaman PDF", spec["caption"], spec.get("source_url", ""))

        # 3. For Basket 3x3 Tier 3 schools/media missing local photos (CLB-072..078), attach verified Basket 3x3 article photo cleanly
        if cid in ("CLB-072", "CLB-073", "CLB-075", "CLB-076", "CLB-077", "CLB-078"):
            photo_src = ANTIG / "assets_poster" / (
                "web_nodate_lensamedan_co_id_04f2f4f9.jpg" if cid == "CLB-073" else "web_nodate_analisadaily_com_8bfc6dfb.jpg"
            )
            if photo_src.exists():
                dst = c_dir / sanitize_filename(f"foto_basket_{photo_src.name}")
                ok, _, _ = save_optimized_jpeg(photo_src, dst, quality=82)
                if ok:
                    register_saved(dst, "Foto Dokumentasi", "Foto Dokumentasi Turnamen Basketball 3x3 Piala Kemenpora & YCIST di ST Bhinneka", meta["evidence_links"][0]["url"] if meta["evidence_links"] else "")

        # 4. For LensaMedan Harmony Talk / Harmony Cards (CLB-038 / CLB-047), attach approved LensaMedan event photos
        if cid == "CLB-038":
            for lfn in ("web_nodate_lensamedan_co_id_2b0d69d6.jpg", "web_nodate_lensamedan_co_id_3e22af67.jpg"):
                src = ANTIG / "assets_poster" / lfn
                if src.exists():
                    dst = c_dir / sanitize_filename(f"foto_{src.name}")
                    ok, _, _ = save_optimized_jpeg(src, dst, quality=82)
                    if ok:
                        register_saved(dst, "Foto Dokumentasi", "Foto Liputan LensaMedan: FGD Harmony Talk YCIST", "https://www.lensamedan.co.id/2024/05/agama-perkuat-kerukunan-untuk-wujudkan.html")
        if cid == "CLB-047":
            for lfn in ("web_nodate_lensamedan_co_id_3db55267.jpg", "web_nodate_lensamedan_co_id_5448f54e.jpg"):
                src = ANTIG / "assets_poster" / lfn
                if src.exists():
                    dst = c_dir / sanitize_filename(f"foto_{src.name}")
                    ok, _, _ = save_optimized_jpeg(src, dst, quality=82)
                    if ok:
                        register_saved(dst, "Foto Dokumentasi", "Foto Liputan LensaMedan: Peluncuran Harmony Cards YCIST", "https://www.lensamedan.co.id/2024/11/ycist-luncurkan-harmony-cards-journey.html")

        # 5. Kompasiana GerakDampak Academy images (CLB-081 / CLB-082) - fetch article in-page photos if present
        if cid in ("CLB-081", "CLB-082"):
            komp_url = "https://www.kompasiana.com/adindaameliaputri8038/6af428dbed64154e634ec576/aksi-nyata-gerakdampak-academy-dari-sosialisasi-hingga-edukasi"
            komp_cache_dir = ANTIG / "web_scrape" / "_shot_cache"
            komp_cache_dir.mkdir(parents=True, exist_ok=True)
            cached_komp = sorted(komp_cache_dir.glob("komp_photo_*.jpg"))
            if not cached_komp:
                try:
                    with httpx.Client(verify=ctx, follow_redirects=True, timeout=15, headers={"User-Agent": "Mozilla/5.0"}) as k_client:
                        kr = k_client.get(komp_url)
                        if kr.status_code == 200:
                            soup = BeautifulSoup(kr.text, "html.parser")
                            saved_k = 0
                            seen_k_urls: Set[str] = set()
                            for img_el in soup.select(".readWrapper img"):
                                if img_el.find_parent(class_="readThumbSlider__thumbs") or img_el.find_parent(class_="sidebar-right"):
                                    continue
                                src_u = img_el.get("data-src") or img_el.get("src") or ""
                                if not src_u.startswith("http") or src_u in seen_k_urls:
                                    continue
                                if "assets.kompasiana.com/items/album/" not in src_u:
                                    continue
                                if any(bad in src_u.lower() for bad in ("avatar", "profile", "logo", "icon", "banner")):
                                    continue
                                seen_k_urls.add(src_u)
                                ir = k_client.get(src_u)
                                if ir.status_code == 200 and len(ir.content) > 12000:
                                    with Image.open(io.BytesIO(ir.content)) as im_k:
                                        if im_k.size[0] >= 400 and im_k.size[1] >= 220:
                                            saved_k += 1
                                            k_out = komp_cache_dir / f"komp_photo_{saved_k:02d}.jpg"
                                            optimize_pil_image(im_k, k_out, quality=84)
                                if saved_k >= 2:
                                    break
                except Exception:
                    pass
                cached_komp = sorted(komp_cache_dir.glob("komp_photo_*.jpg"))
            for k_idx, k_src in enumerate(cached_komp[:2], start=1):
                dst = c_dir / sanitize_filename(f"foto_kompasiana_{k_idx:02d}.jpg")
                ok, _, _ = save_optimized_jpeg(k_src, dst, quality=82)
                if ok:
                    register_saved(dst, "Foto Dokumentasi", f"Foto Dokumentasi Aksi Nyata GerakDampak Academy #{k_idx} (Kompasiana)", komp_url)

        meta["evidence_files"] = files_out

    for doc in pdf_doc_cache.values():
        doc.close()

    # 6. Headless Playwright Web/News/YouTube Screenshots for all mapped SCREENSHOT_PRIORITIES + YouTube thumbs
    yt_thumb_cache: Dict[str, Path] = {}
    print("Running Headless Playwright screenshot pass for web/news/YouTube proofs...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        b_ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="id-ID")
        page = b_ctx.new_page()

        # Deduplicate screenshots by URL so shared articles are captured once cleanly then optimized per collab
        url_to_master_shot: Dict[str, Path] = {}
        tmp_shot_dir = ANTIG / "web_scrape" / "_shot_cache"
        tmp_shot_dir.mkdir(parents=True, exist_ok=True)

        for cid, specs in sorted(SCREENSHOT_PRIORITIES.items()):
            for u, ftype, cap in specs:
                if "instagram.com" in u:
                    continue  # Handled in persistent Chrome session below
                if u not in url_to_master_shot:
                    cache_jpg = tmp_shot_dir / f"{hashlib.md5(u.encode()).hexdigest()[:14]}.jpg"
                    if not (cache_jpg.exists() and cache_jpg.stat().st_size > 15000):
                        ok, msg = dismiss_overlays_and_capture(page, u, cache_jpg)
                        print(f"  WEB_SHOT {cid} | {msg} | {u[:75]}")
                        if ok:
                            url_to_master_shot[u] = cache_jpg
                    else:
                        url_to_master_shot[u] = cache_jpg

                master_shot = url_to_master_shot.get(u)
                if master_shot and master_shot.exists():
                    out_name = sanitize_filename(f"web_shot_{hashlib.md5(u.encode()).hexdigest()[:10]}.jpg")
                    dst = BUKTI_DIR / cid / out_name
                    ok, _, _ = save_optimized_jpeg(master_shot, dst, quality=82)
                    if ok:
                        dg = hashlib.md5(dst.read_bytes()).hexdigest()
                        cur_hashes = {hashlib.md5((BUKTI_DIR / cid / f["file_name"]).read_bytes()).hexdigest() for f in items[cid]["evidence_files"] if (BUKTI_DIR / cid / f["file_name"]).exists()}
                        if dg not in cur_hashes:
                            items[cid]["evidence_files"].append({
                                "relative_path": f"./bukti_file/{cid}/{dst.name}",
                                "file_name": dst.name,
                                "file_type": ftype,
                                "caption": cap[:180],
                                "source_url": u,
                            })
                        else:
                            dst.unlink()
        browser.close()

    # 7. Fetch YouTube high-res thumbnails (hqdefault.jpg) via OS-CA httpx for YouTube-backed logs!
    with httpx.Client(verify=ctx, follow_redirects=True, timeout=12) as client:
        for cid, meta in sorted(items.items()):
            if meta.get("is_internal_sanitized"):
                continue
            for lnk in meta.get("evidence_links", []):
                if lnk.get("platform") == "YouTube":
                    m = re.search(r"[?&]v=([A-Za-z0-9_-]{11})", lnk["url"])
                    if not m:
                        continue
                    vid = m.group(1)
                    if vid not in yt_thumb_cache:
                        try:
                            tr = client.get(f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg")
                            if tr.status_code == 200 and len(tr.content) > 4000:
                                tpath = ANTIG / "web_scrape" / "_shot_cache" / f"yt_{vid}.jpg"
                                tpath.parent.mkdir(parents=True, exist_ok=True)
                                tpath.write_bytes(tr.content)
                                yt_thumb_cache[vid] = tpath
                        except Exception:
                            pass
                    if vid in yt_thumb_cache and yt_thumb_cache[vid].exists():
                        dst = BUKTI_DIR / cid / sanitize_filename(f"yt_thumb_{vid}.jpg")
                        ok, _, _ = save_optimized_jpeg(yt_thumb_cache[vid], dst, quality=82)
                        if ok:
                            dg = hashlib.md5(dst.read_bytes()).hexdigest()
                            cur_hashes = {hashlib.md5((BUKTI_DIR / cid / f["file_name"]).read_bytes()).hexdigest() for f in meta["evidence_files"] if (BUKTI_DIR / cid / f["file_name"]).exists()}
                            if dg not in cur_hashes:
                                meta["evidence_files"].append({
                                    "relative_path": f"./bukti_file/{cid}/{dst.name}",
                                    "file_name": dst.name,
                                    "file_type": "Screenshot Video/Web",
                                    "caption": f"Cuplikan Video YouTube: {lnk['title'][:120]}",
                                    "source_url": lnk["url"],
                                })
                            else:
                                dst.unlink()

    # 8. Capture IG screenshots via ONE persistent Chrome profile session for IG-only Tier 4A + KCL/INKI
    ig_targets: List[Tuple[str, str, str]] = []
    for cid, specs in sorted(SCREENSHOT_PRIORITIES.items()):
        for u, _, cap in specs:
            if "instagram.com" in u:
                ig_targets.append((cid, u, cap))
    print(f"Capturing {len(ig_targets)} targeted IG post screenshots via ./.browser_profile...")
    ig_captured = capture_ig_posts_with_profile(ig_targets)
    for cid, new_files in ig_captured.items():
        cur_paths = {f["relative_path"] for f in items[cid]["evidence_files"]}
        for nf in new_files:
            if nf["relative_path"] not in cur_paths:
                items[cid]["evidence_files"].append(nf)

    # Also ensure every public collab without any file tries screenshot of its primary public URL as final safety net
    still_zero = [cid for cid, m in sorted(items.items()) if not m.get("is_internal_sanitized") and len(m["evidence_files"]) == 0]
    if still_zero:
        print(f"Safety-net screenshot pass for remaining zero-file logs: {still_zero}")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
            for cid in still_zero:
                for lnk in items[cid].get("evidence_links", []):
                    u = lnk["url"]
                    if "instagram.com" in u:
                        continue
                    dst = BUKTI_DIR / cid / sanitize_filename(f"web_shot_fallback_{cid}.jpg")
                    ok, msg = dismiss_overlays_and_capture(page, u, dst)
                    if ok:
                        items[cid]["evidence_files"].append({
                            "relative_path": f"./bukti_file/{cid}/{dst.name}",
                            "file_name": dst.name,
                            "file_type": "Screenshot Berita" if lnk["platform"] == "Portal Berita" else "Screenshot Video/Web",
                            "caption": lnk["title"][:160],
                            "source_url": u,
                        })
                        print(f"  SAFETY_SHOT OK {cid}: {msg}")
                        break
            browser.close()

    return data


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["enrich", "build_files", "all"], default="all")
    args = parser.parse_args()

    src_path = OUT_JSON if (args.mode == "build_files" and OUT_JSON.exists()) else LOCAL_MAP_JSON
    data = json.loads(src_path.read_text(encoding="utf-8"))

    if args.mode in ("enrich", "all"):
        data = enrich_links_and_hydrate(data)
    if args.mode in ("build_files", "all"):
        data = build_all_visual_files(data)

    # Summarize
    all_items = data["items"]
    total_links = sum(len(m.get("evidence_links", [])) for m in all_items.values())
    unique_urls = {l["url"] for m in all_items.values() for l in m.get("evidence_links", [])}
    plat_cnt = Counter(l["platform"] for m in all_items.values() for l in m.get("evidence_links", []))
    total_files = sum(len(m.get("evidence_files", [])) for m in all_items.values())
    ftype_cnt = Counter(f["file_type"] for m in all_items.values() for f in m.get("evidence_files", []))
    with_files = sum(1 for m in all_items.values() if len(m.get("evidence_files", [])) > 0)
    with_links = sum(1 for m in all_items.values() if len(m.get("evidence_links", [])) > 0)
    zero_files = [cid for cid, m in sorted(all_items.items()) if len(m.get("evidence_files", [])) == 0]

    data["summary"] = {
        "total_collabs": len(all_items),
        "total_evidence_link_instances": total_links,
        "unique_evidence_urls": len(unique_urls),
        "links_by_platform": dict(plat_cnt),
        "total_evidence_files": total_files,
        "files_by_type": dict(ftype_cnt),
        "collabs_with_links": with_links,
        "collabs_with_visual_files": with_files,
        "visual_coverage_pct": round(100.0 * with_files / len(all_items), 1),
        "collabs_zero_files": zero_files,
    }
    OUT_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nDEEP_EVIDENCE_HUNTER_DONE:", OUT_JSON)
    print("SUMMARY:", json.dumps(data["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
