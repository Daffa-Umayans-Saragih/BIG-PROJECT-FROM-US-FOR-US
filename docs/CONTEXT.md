# CONTEXT.md — Standar Arsitektur & Integritas Data Proyek Riset YCIST

## 1. Identitas & Tujuan Proyek
Proyek ini bertujuan mengumpulkan, memverifikasi, dan menganalisis seluruh jejaring mitra, kolaborator, sponsor, dan pihak kerja sama **Yayasan Cahaya Inspirasi Sofyan Tan (YCIST)** dari seluruh ekosistem digital:
1. Web terbuka (Google Search, portal berita lokal/nasional, situs resmi institusi, dokumen PDF/laporan tahunan).
2. Media sosial (Instagram, Facebook, YouTube, LinkedIn — termasuk fitur *Collab*, *Tagged*, *Caption*, *Reels/Video*, dan teks/logo pada gambar poster).

Semua data harus menjawab **5 Pilar Riset Utama**:
1. **Pihak Mitra**: Nama lengkap, alias, kategori (NGO, Kampus, Sekolah, Pemerintah, Perusahaan, Komunitas, Media).
2. **Awal Kerja Sama**: Tanggal/bulan/tahun paling awal tercatat.
3. **Profil & Nilai Mitra**: Deskripsi organisasi, tujuan/visi-misi, motto, dan nilai-nilai yang dianut/ditonjolkan (kebhinekaan, toleransi, keberlanjutan, pendidikan, dll.).
4. **Daftar Kerja Sama**: Semua program/kegiatan kolaborasi yang pernah berlangsung.
5. **Detail Setiap Kerja Sama**: Kapan dilakukan, media publikasi & URL sumber, bentuk kerja sama, dan tujuan kegiatan.

## 2. Peta Direktori Mutlak
Seluruh agen dan skrip WAJIB mematuhi jalur folder berikut:
- `Informasi/gemini_website/raw_reports/` -> Arsip laporan mentah dari Website Gemini (READ-ONLY bagi skrip).
- `Informasi/gemini_website/extracted_tables/` -> CSV hasil ekstraksi Website Gemini (READ-ONLY bagi skrip).
- `Informasi/antigravity/web_scrape/` -> Output JSON/CSV scraping web, berita, dan situs resmi mitra.
- `Informasi/antigravity/pdf_documents/` -> File PDF laporan/modul yang diunduh + hasil ekstraksi teksnya.
- `Informasi/antigravity/instagram/` -> Output JSON/CSV postingan, collab, reels, dan tab tagged Instagram.
- `Informasi/antigravity/facebook/` -> Output JSON/CSV postingan, foto, dan event Facebook.
- `Informasi/antigravity/assets_poster/` -> Screenshot poster/flyer acara & JSON hasil pembacaan logo/teks mitra.
- `Informasi/master_data/` -> SATU-SATUNYA tempat menyimpan dataset gabungan yang sudah bersih.
- `src/scraping_internet/` -> Semua kode scraper web, pencarian dokumen, & parser PDF.
- `src/scraping_sosmed/` -> Semua kode/otomasi browser scraping Instagram, Facebook, dll.
- `src/processing/` -> Semua kode pembersihan, deduplikasi, normalisasi, dan merge ke `master_data/`.
- `src/analysis/` -> Semua kode analisis dan pembuatan laporan akhir.

## 3. Skema Database Baku (`Informasi/master_data/`)

### Tabel 1: `profil_mitra.csv` (Delimiter: `;`, Encoding: `utf-8-sig`, `25` Kolom)
Kolom wajib:
`partner_id;nama_mitra;alias;kategori;tier_relasi;entitas_penghubung;tingkat_bukti;awal_kerja_sama;kolaborasi_terakhir;tahun_terakhir;tahun_awal;kolaborasi_terakhir_sort_key;rentang_kolaborasi;indikasi_aktivitas;jenis_identifikasi;label_identifikasi;daftar_jalur_identifikasi;deskripsi_organisasi;tujuan_visi_misi;motto;nilai_utama;website_resmi;akun_sosmed;sumber_temuan;status_verifikasi`
- **`indikasi_aktivitas`**: Klasifikasi keterkinian faktual berbasis `tahun_terakhir`: `Aktif Terkini (2025–2026)`, `Periode Menengah (2023–2024)`, atau `Historis / Awal (2020–2022)`.
- **`jenis_identifikasi`, `label_identifikasi`, & `daftar_jalur_identifikasi`**: Klasifikasi deterministik jejak keterkaitan langsung YCIST (prioritas `IG_RESMI_COLLAB` > `IG_TAGGED_MENTION` > `MEDIA_WEB_EKSPLISIT` > `JEJARING_EKOSISTEM`) berdasarkan pos/collab `@cahaya.inspirasi.sofyantan`, tab *Tagged*/mention, liputan berita/web eksplisit YCIST, atau jejaring saudara (`YPSIM`/`USTB`) & arsip internal tersanitasi.

### Tabel 2: `log_kerja_sama.csv` (Delimiter: `;`, Encoding: `utf-8-sig`, `19` Kolom)
Kolom wajib:
`collab_id;partner_id;nama_mitra;tier_relasi;entitas_penghubung;jenis_identifikasi;label_identifikasi;nama_program;tanggal_pelaksanaan;tahun;media_publikasi;url_sumber;bentuk_kerja_sama;tujuan_kegiatan;bukti_dokumen_atau_poster;sumber_ekstraksi;jumlah_link_bukti;jumlah_file_bukti;daftar_file_bukti`

### Klasifikasi 4 Tier (`tier_relasi` & `entitas_penghubung`) dan Tingkat Bukti (`tingkat_bukti`)
- **`Tier 1`**: Mitra Operasional & Strategis Langsung YCIST (`entitas_penghubung = YCIST`), termasuk 3 sub-unit otonom USTB (`Centre for RISE USTB`, `Sustainability Living Lab USTB`, `Healing Space USTB`) yang ditandai `parent_entity: "Universitas Satya Terra Bhinneka"` pada `master_ycist.json`.
- **`Tier 2`**: Kepakaran Akademisi & Kampus Studi terkait program/beasiswa YCIST (`UNIMED`, `USU`, `UMI`).
- **`Tier 3`**: Penerima Manfaat Kompetisi & Media Peliputan Berulang (`5` SMA pemenang Basket 3x3 + `5` portal media berulang). Tujuh (`7`) saluran media peliputan tunggal dicatat terpisah pada blok lampiran `single_coverage_media` di `master_ycist.json`, laporan Markdown, dan tab lampiran dashboard (tidak dimasukkan ke tabel utama `profil_mitra.csv` maupun `log_kerja_sama.csv`).
- **`Tier 4A`**: Jejaring Ekosistem Pendidikan & Sosial Saudara Non-YCIST Langsung Tahun 2022 (`entitas_penghubung = YPSIM` atau `YPSIM / USTB`, meliputi `C-01`, `C-02`, `C-04`, `C-05`, `C-06`, `C-09` dengan `BSKAP` digabung ke induk `Kemendikbudristek RI`). Jalur legislatif `PAMAS DPR RI` (`C-03`, `C-08`) hanya dicatat ringkas di `AUDIT_LOG.md`, dan `C-07` dibuang permanen.
- **`tingkat_bukti`**: `STRONG_MULTI_SOURCE`, `MODERATE_DUAL_SOURCE`, atau `THIN_SINGLE_SOURCE` (menandai secara transparan `7` entitas bertumpu bukti tunggal: `6` Tier 1 + `1` Tier 4A `Komunitas ARMY Medan`; `MTR-005` King's College London ASEAN Society dinaikkan ke `MODERATE_DUAL_SOURCE` pasca-verifikasi pos langsung `@kclseasoc`).

### File Terpadu: `master_ycist.json` & Arsip Visual Portabel `bukti_file/` + `logo_mitra/`
Struktur JSON hierarkis di mana setiap objek mitra di array `partners` memuat profil lengkap (termasuk `tier_relasi`, `entitas_penghubung`, `tingkat_bukti`, `jenis_identifikasi`, `label_identifikasi`, `daftar_jalur_identifikasi`, `logo_path`, `logo_source_url`, dan `parent_entity`) serta array bersarang `collaborations`. Setiap objek kolaborasi di `collaborations` menyimpan `jenis_identifikasi`, `label_identifikasi`, `evidence_links` (array objek `{url, platform, title, domain, published_date, evidence_note, interaction_type}`), dan `evidence_files` (array objek `{relative_path, file_name, file_type, caption, source_url}` yang merujuk ke berkas portabel di `Informasi/master_data/laporan_akhir/bukti_file/<collab_id>/`). Root `master_ycist.json` juga menyimpan blok terpisah `single_coverage_media` (`7` kanal), `tier_summary` (Tier 1 vs Tier 1–3 vs Tier 1–4A), `evidence_enrichment_summary`, `logo_enrichment_summary`, `identification_summary`, serta `privacy_sanitization_audit`.

## 4. Aturan Kualitas, Sanitasi Privasi, & Anti-Halusinasi
1. **Zero Fabrication**: Dilarang keras mengarang nama mitra, tanggal, motto, atau nilai organisasi. Jika tidak ditemukan di sumber mana pun setelah ditelusuri, isi dengan `"TIDAK_TERCANTUM"`.
2. **Provenance Wajib**: Setiap baris data di `log_kerja_sama.csv` wajib menyertakan `url_sumber` asli (tautan berita, tautan PDF, permalink IG/FB, atau penanda arsip internal yang disanitasi untuk dokumen non-publik terverifikasi).
3. **Privacy Sanitization & Homonym Guard**: Seluruh tautan Google Workspace pribadi (`drive.google.com`, `mail.google.com`), nama individu/dokumen PII arsip privat, serta kesalahan homonim Kutipan #73 (`khidmat-kesra.online`) WAJIB disanitasi otomatis sebelum ditulis ke `Informasi/master_data/` menjadi `"ARSIP_INTERNAL_TERVERIFIKASI (Tautan Pribadi Disanitasi)"` (atau `"ARSIP_INTERNAL_TERVERIFIKASI (Jurnal Perkembangan Awardee — Tautan Pribadi Disanitasi)"` khusus untuk log kontribusi awardee 2026). Sumber mentah di `Informasi/gemini_website/` bersifat *read-only*.
4. **Human-Paced Social Scraping**: Saat menggunakan Browser Subagent atau Playwright pada Instagram/Facebook, wajib memakai jeda acak (`random.uniform(3.5, 8.0)` detik) antar scroll/klik, membatasi sesi agar akun tidak terkena *rate-limit*, dan meminta intervensi login manual pengguna jika menemui halaman login atau captcha.
5. **Deduplikasi Cerdas**: Nama mitra yang sama dengan penulisan berbeda (misal `"YP SIM"` dan `"Yayasan Perguruan Sultan Iskandar Muda"`, atau `"USTB"` dan `"Universitas Satya Terra Bhinneka"`) wajib disatukan ke satu `partner_id` dengan mencatat variasi namanya di kolom `alias`.
