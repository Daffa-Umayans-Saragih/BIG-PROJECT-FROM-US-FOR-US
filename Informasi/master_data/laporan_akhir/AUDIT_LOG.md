# AUDIT LOG — TRANSPARANSI RISET, MIGRASI TERPADU, & SANITASI PRIVASI YCIST

- **Waktu Pembuatan:** 2026-12-09T15:13:16+07:00
- **Status Integrasi `Informasi/gemini_website/`:** `INTEGRATED` (extracted_tables: 2, raw_reports: 1, baris CSV dimuat: 62, media tunggal terpisah: 7)
- **Klasifikasi Akhir:** Tier 1 (`28` mitra / `54` log) | Tier 2 (`3` / `3`) | Tier 3 (`10` / `18`) | Tier 4A (`5` / `7`) -> **Total `46` Mitra & `82` Log** (+ `7` Media Tunggal terpisah).

## 1. Inventarisasi Tools & Kapabilitas
- **Python Environment:** `3.11.6` (`D:\Documents\YCIST\BIG PROJECT FROM US FOR US\.venv\Scripts\python.exe`)
- **Pustaka Utama:** playwright, beautifulsoup4, lxml, httpx, trafilatura, pdfplumber, pypdf, pymupdf, pandas, rapidfuzz, pillow, ddgs, yt-dlp, openpyxl
- **Pencarian & Verifikasi Web:** Agent `search_web` + `ddgs` + `httpx` + `trafilatura` + `partner_profiler.py` (termasuk pengayaan profil 5 entitas Tier 4A).
- **Otomasi Browser & Audit Visual:** Playwright (Chrome Persistent Context `./.browser_profile` untuk audit penuh 520 postingan IG & Facebook Page; Headless Chromium untuk verifikasi dashboard HTML).
- **Ekstraksi PDF & Poster:** pdfplumber, pypdf, PyMuPDF (`pymupdf`), Pillow, Multimodal Vision.

## 2. Audit Sanitasi Privasi, Base64, & Pembuangan Kesalahan Homonim
- **Status Sanitasi:** `CLEAN_ZERO_PRIVATE_LINKS` — **0 kebocoran** tautan Google Workspace pribadi (Drive/Gmail), domain homonim Kutipan #73, maupun nama individu PII pada seluruh keluaran `Informasi/master_data/`.
- **Tautan Pribadi Google Workspace Disanitasi:** **10 URL unik** (`7` Google Drive + `3` Gmail, total **29 kemunculan** dalam sumber mentah Gemini) diganti menjadi label aman `ARSIP_INTERNAL_TERVERIFIKASI (...)`.
- **Redaksi Nama Individu PII Arsip Privat:** **3** redaksi nama berkas/individu penulis dokumen internal privat disanitasi.
- **Pembuangan Kesalahan Homonim Kutipan #73:** Domain portal program eksternal non-YCIST pada Kutipan #73 yang tertukar akronim 'PKS' (= Perjanjian Kerja Sama Beasiswa) dibuang total (**2** kemunculan disaring).
- **Pembersihan Teknis Laporan Markdown Gemini:** **2 baris gambar base64** (`[image1]:`, `[image2]:`) dilewati tanpa membaca blob biner, dan **632 karakter escape ekspor Google Docs** (`https\:`, `\_`, `www\.`) dibersihkan.
- **Perlakuan Khusus Log `GM-04`:** Program Kontribusi Awardee di SMA/SMK SIM (`2026-01-10`, *Hands-On Informatics* & *Alumni Back To School*) dipertahankan pada `MTR-004` (**YPSIM**, Tier 1) dengan kolom `url_sumber` & bukti disanitasi menjadi `ARSIP_INTERNAL_TERVERIFIKASI (Jurnal Perkembangan Awardee — Tautan Pribadi Disanitasi)`.

## 3. Keputusan Audit Tahun 2022 (`C-01` s.d. `C-09`) & Eksklusi Jalur Legislatif/Pribadi
- **Akar Penyebab 0 Log YCIST 2022:** Terbukti faktual akibat **hiatus publikasi 21 bulan** (`Nov 2021 – Jul 2023`) di `@cahaya.inspirasi.sofyantan` (`uncaptured_in_feed = 0`). Seluruh kegiatan pendidikan 2022 dijalankan atas nama YPSIM dan pendirian USTB.
- **Entitas Dimasukkan ke `Tier 4A` (`entitas_penghubung = YPSIM / USTB`):**
  - `C-01`: Indika Foundation *Chatbot Bineka 2.0* (PDF IF 2022 hal. 26 & 31) -> ditambahkan sebagai log kontekstual 2022 (`Tier 4A`) di bawah Indika Foundation tanpa mengubah `awal_kerja_sama` langsung YCIST (`2024-03`).
  - `C-02` & `C-09` (bagian BSKAP): `Kementerian Pendidikan, Kebudayaan, Riset, dan Teknologi RI` (BSKAP digabung ke induk sesuai keputusan pengguna) -> SK Pendirian USTB `No. 601/E/O/2022` & kunjungan Profil Pelajar Pancasila ke YPSIM.
  - `C-04`: `Lions Club Medan Lestari` (pemeriksaan mata & pembagian 444 kacamata gratis Anak Asuh YPSIM).
  - `C-05`: `Komunitas ARMY Medan` (donasi anak yatim Program Anak Asuh YPSIM; ditandai `THIN_SINGLE_SOURCE`).
  - `C-06`: `Tanoto Foundation` (pelatihan guru/kepsek & pembinaan siswa Anak Asuh YPSIM).
  - `C-09` (bagian buku): `Penerbit Buku Kompas` (penerbitan biografi *Sofyan Tan: Dokter Penakluk Badai*, Sep 2022).
- **Catatan Jalur Legislatif `PAMAS DPR RI` (Dikeluarkan dari Tabel Master Sesuai Keputusan Pengguna):**
  - **`C-03`** (`2022-04-11`): Sosialisasi Empat Pilar MPR RI & KIP Kuliah Aspirasi oleh dr. Sofyan Tan (Anggota MPR/DPR RI) bersama salah satu perguruan tinggi swasta di Medan (`130` mahasiswa & orang tua).
  - **`C-08`** (`Agu–Des 2022`): Aktivitas **PAMAS / Rumah Aspirasi dr. Sofyan Tan** bersama sejumlah kampus mitra KIP Kuliah serta pameran foto publik di Plaza Medan Fair (`33` unggahan `@pamasdr.sofyantan`, `0` penyebutan YCIST).
- **Item Dibuang Permanen:** **`C-07`** (`2022-03-08`, Reels promosi PPDB akun pribadi eksternal) sekadar menandai `@cahaya.inspirasi.sofyantan` dalam testimoni pribadi siswa/alumni, bukan kerja sama institusional.

## 4. Volume Sumber & Perbandingan Sebelum vs Sesudah Integrasi
| Kanal Sumber | Metrik Pemindaian Terintegrasi |
|---|---|
| Web Terbuka (`web_discoverer.py` + `partner_profiler.py` + `search_web`) | Total URL web dirangkak: 320, Artikel relevan YCIST: 120, Profil Tier 4A ditambahkan: 5 |
| Dokumen PDF (`pdf_extractor.py`) | PDF diunduh & dipindai: 5 (termasuk Indika Annual Report 2022 [42 hal.], 2023 [51 hal.], 2024 [23 hal.], 2025 [21 hal.], Buku Cerita Perubahan 2025 [35 hal.]) |
| YouTube & LinkedIn (`external_channels.py`) | Video YouTube YCIST: 4, YPSIM 2022: 1 (`OqbCZUl6fl4`), LinkedIn YCIST login valid |
| Instagram (`ig_explorer.py` + Audit 2022 Browser) | Profil: 30, Postingan diekstrak: 11565, Grid YCIST 520/520 utuh |
| Facebook (`fb_explorer.py` & Recheck) | Page diperiksa: 23, Verifikasi motto USTB & SK `601/E/O/2022` |
| Poster & Logo Visual (`assets_poster/`) | Poster unik dianalisis Vision: 245, Deteksi entitas: 501 |
| Arsip Website Gemini (`Informasi/gemini_website/`) | `20` profil utama + `42` log + `7` media peliputan tunggal (terintegrasi penuh & tersanitasi) |

### Statistik Kualitas Data: Pra-Recheck (Tahap 5) vs Pasca-Migrasi Terpadu (Tahap 7)
| Metrik Kualitas Data | Sebelum Recheck (Tahap 5) | Pasca-Migrasi Terpadu (Tier 1–4A) | Keterangan |
|---|---:|---:|---|
| Total Mitra Unik | 28 | **46** | Tier 1: `28` · Tier 2: `3` · Tier 3: `10` · Tier 4A: `5` (+7 media tunggal terpisah) |
| Total Catatan Kolaborasi | 53 | **82** | Tier 1: `54` · Tier 2: `3` · Tier 3: `18` · Tier 4A: `7` |
| Mitra Terverifikasi Lengkap (Pilar 1–5) | 13 | **39** | Seluruh entitas berprofil publik terisi lengkap; sisanya `TIDAK_TERCANTUM` secara jujur |
| Mitra tanpa Visi/Misi (`TIDAK_TERCANTUM`) | 14 | **7** | `Aequum Health`, `5` portal media, & `Komunitas ARMY Medan` memang tidak mempublikasikan visi-misi |
| Mitra tanpa Motto (`TIDAK_TERCANTUM`) | 27 | **33** | Motto baru UNIMED, 5 SMA Basket 3x3, & Lions Club berhasil ditambahkan (0 fabrikasi) |

## 5. Resolusi Tabrakan `alias_map.json` & Entitas Non-Mitra Diblokir
- **8 Entitas Utama Gemini Dipindahkan dari `excluded_non_partners` ke Tier 2/Tier 3:** `Universitas Sumatera Utara` & `Universitas Methodist Indonesia` (`Tier 2`); `SMA Negeri 8 Medan`, `SMA Negeri 13 Medan`, `SMA Negeri 1 Medan`, `Kingston School Medan`, `PrimeOne School Medan`, & `Kitakini News` (`Tier 3`).
- **52 String Non-Mitra / False-Positive Tetap Dikunci di `excluded_non_partners`:** `PSSI`, `BRIN`, `Yayasan Pendidikan POSI`, `Kompasiana` (tetap di lampiran terpisah), entitas non-YCIST jalur legislatif `C-08`, `Partai NasDem`, `DPRD Sumut`, `DLH/Pemko/Satpol PP Medan`, `Plaza Medan Fair`, `Ringroad City Walks`, `Luarkampus.id`, `BRIDA Kota Medan`, dan `19` lembaga rekanan *cohort* Indika Foundation.
- **Sisa Kolom `TIDAK_TERCANTUM` Pasca-Migrasi (`partners_with_missing_fields_count` = 41):**
  - `MTR-001` [Tier 1] MIMPI Movement: motto
  - `MTR-002` [Tier 1] Aequum Health Ltd: tujuan_visi_misi, motto
  - `MTR-003` [Tier 1] Komisi X DPR RI: motto
  - `MTR-004` [Tier 1] Yayasan Perguruan Sultan Iskandar Muda: motto
  - `MTR-005` [Tier 1] King's College London ASEAN Society: motto
  - `MTR-006` [Tier 1] Nusantara Innovation Forum: motto
  - `MTR-007` [Tier 1] SabangMerauke: motto
  - `MTR-008` [Tier 1] INKI Association: motto, website_resmi
  - `MTR-010` [Tier 1] Kementerian Pemuda dan Olahraga RI: motto
  - `MTR-011` [Tier 1] Duta Muda Indonesia: motto, website_resmi
  - `MTR-012` [Tier 1] Majelis Permusyawaratan Rakyat RI: motto
  - `MTR-013` [Tier 1] Indika Foundation: motto
  - `MTR-014` [Tier 1] Campaign.com: motto
  - `MTR-018` [Tier 1] Centre for RISE Universitas Satya Terra Bhinneka: motto
  - `MTR-019` [Tier 1] Sustainability Living Lab Universitas Satya Terra Bhinneka: motto
  - `MTR-020` [Tier 1] Climate-U: motto, akun_sosmed
  - `MTR-021` [Tier 1] Diktisaintek Berdampak (Kemdiktisaintek): motto
  - `MTR-022` [Tier 1] Healing Space Universitas Satya Terra Bhinneka: motto
  - `MTR-023` [Tier 1] Beneran Indonesia: motto
  - `MTR-024` [Tier 1] Dinas Kebudayaan, Pariwisata dan Ekonomi Kreatif Provinsi Sumatera Utara: motto
  - `MTR-025` [Tier 1] UPTD Museum Negeri Sumatera Utara: motto, website_resmi
  - `MTR-026` [Tier 1] Pengurus Provinsi Perbasi Sumatera Utara: motto
  - `MTR-027` [Tier 1] SMP IT Khairul Imam Medan: akun_sosmed
  - `MTR-028` [Tier 1] SMA Muhammadiyah 02 Medan: akun_sosmed
  - `MTR-029` [Tier 2] Universitas Sumatera Utara: motto, akun_sosmed
  - `MTR-030` [Tier 2] Universitas Negeri Medan: akun_sosmed
  - `MTR-031` [Tier 2] Universitas Methodist Indonesia: motto, akun_sosmed
  - `MTR-032` [Tier 3] Analisadaily.com: tujuan_visi_misi, motto, nilai_utama
  - `MTR-033` [Tier 3] RMOLSUMUT.ID: tujuan_visi_misi, motto, nilai_utama, akun_sosmed
  - `MTR-034` [Tier 3] iNewsMedan.id: tujuan_visi_misi, motto, nilai_utama
  - `MTR-035` [Tier 3] LensaMedan: tujuan_visi_misi, motto, nilai_utama, akun_sosmed
  - `MTR-036` [Tier 3] Kitakini News: tujuan_visi_misi, motto, nilai_utama, akun_sosmed
  - `MTR-037` [Tier 3] Kingston School Medan: akun_sosmed
  - `MTR-038` [Tier 3] PrimeOne School Medan: akun_sosmed
  - `MTR-039` [Tier 3] SMA Negeri 1 Medan: akun_sosmed
  - `MTR-040` [Tier 3] SMA Negeri 13 Medan: akun_sosmed
  - `MTR-041` [Tier 3] SMA Negeri 8 Medan: akun_sosmed
  - `MTR-042` [Tier 4A] Kementerian Pendidikan, Kebudayaan, Riset, dan Teknologi RI: motto
  - `MTR-043` [Tier 4A] Komunitas ARMY Medan: tujuan_visi_misi, motto, website_resmi, akun_sosmed
  - `MTR-044` [Tier 4A] Tanoto Foundation: motto
  - `MTR-045` [Tier 4A] Penerbit Buku Kompas: motto

## 6. Audit Pengayaan Bukti Massal (`Deep Evidence Enrichment` — Tautan & Berkas Visual)
| Metrik Evidensi | Pra-Pengayaan (Baseline) | Pasca-Pengayaan Terpadu | Rincian / Keterangan |
|---|---:|---:|---|
| Total Tautan Bukti (`evidence_links`) | 212 | **628** | **278** URL unik lintas platform |
| Total Berkas Visual Lokal (`bukti_file/`) | 0 | **581** | Seluruh gambar teroptimasi (maks 1400px `.jpg`) |
| Cakupan Log dengan Berkas Visual | 0/82 (0.0%) | **81/82 (98.8%)** | Pengecualian aman: `CLB-056` (arsip internal tersanitasi) |
| Distribusi `tingkat_bukti` (S / M / T) | `31 / 7 / 8` | **`37 / 2 / 7`** | 7 mitra naik kelas berbasis bukti independen terverifikasi |

- **Sebaran Tautan per Platform:** Instagram: **401**, Portal Berita: **149**, Website Resmi: **42**, YouTube: **19**, Blog/Komunitas: **9**, Dokumen PDF: **7**, Facebook: **1**
- **Sebaran Berkas Visual per Jenis (`file_type`):** Foto Dokumentasi: **304**, Poster/Flyer: **193**, Screenshot Berita: **31**, Screenshot Video/Web: **30**, Halaman PDF: **16**, Screenshot Sosmed: **7**

### Daftar Entitas Mengalami Peningkatan `tingkat_bukti` (7 Entitas)
| Partner ID | Tier | Nama Mitra | Sebelum | Sesudah | Dasar Verifikasi Primer |
|---|---|---|---|---|---|
| MTR-005 | Tier 1 | King's College London ASEAN Society | `THIN_SINGLE_SOURCE` | **`MODERATE_DUAL_SOURCE`** | Pos resmi akun mitra @kclseasoc (CJdtSWPgZyS) mempublikasikan Episode 6 Sea of Change bersama @nusantaraif (CKsxpj0MhU8) & situs nusantaraif.com. |
| MTR-029 | Tier 2 | Universitas Sumatera Utara | `MODERATE_DUAL_SOURCE` | **`STRONG_MULTI_SOURCE`** | Divalidasi lintas 3+ sumber independen (GreenBerita, YPSIM.com Sofyan Tan Scholarship, Luarkampus, YouTube, & Instagram resmi). |
| MTR-030 | Tier 2 | Universitas Negeri Medan | `MODERATE_DUAL_SOURCE` | **`STRONG_MULTI_SOURCE`** | Divalidasi lintas 5 kanal berita/akademik independen (RMOLSUMUT, iNewsMedan, LensaMedan, Instagram YCIST, & profil SINTA/UNIMED). |
| MTR-037 | Tier 3 | Kingston School Medan | `MODERATE_DUAL_SOURCE` | **`STRONG_MULTI_SOURCE`** | Dikonfirmasi serentak oleh 5+ portal berita daring independen (Analisadaily, Gesuri, RMOLSUMUT, ProSumut, SumutCyber, LensaMedan) pada liputan Basket 3x3 GEMAR. |
| MTR-038 | Tier 3 | PrimeOne School Medan | `MODERATE_DUAL_SOURCE` | **`STRONG_MULTI_SOURCE`** | Dikonfirmasi serentak oleh 5+ portal berita daring independen (Gesuri, Analisadaily, ProSumut, SumutCyber, LensaMedan) serta situs resmi sekolah. |
| MTR-039 | Tier 3 | SMA Negeri 1 Medan | `MODERATE_DUAL_SOURCE` | **`STRONG_MULTI_SOURCE`** | Dikonfirmasi serentak oleh 6 portal berita daring independen (Analisadaily, Gesuri, ProSumut, SumutCyber, LensaMedan, SeputarSumut) pada ajang Basket 3x3. |
| MTR-040 | Tier 3 | SMA Negeri 13 Medan | `MODERATE_DUAL_SOURCE` | **`STRONG_MULTI_SOURCE`** | Dikonfirmasi serentak oleh 5+ portal berita daring independen (Analisadaily, Gesuri, ProSumut, SumutCyber, LensaMedan) pada ajang Basket 3x3. |
