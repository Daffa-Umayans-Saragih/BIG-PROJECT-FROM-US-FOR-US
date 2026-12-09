# AUTONOMOUS_PIPELINE.md — Alur Kerja Otonomus 7 Tahap (Gabungan Scrape, Merge, Recheck, & Analisis)

Setiap tahap wajib memperbarui statusnya (`PENDING` -> `IN_PROGRESS` -> `COMPLETED`) beserta timestamp dan daftar file output ke dalam file `Informasi/master_data/pipeline_state.json`. Jika saat mulai ditemukan `pipeline_state.json`, lanjutkan langsung dari tahap terakhir yang belum `COMPLETED`.

---

## TAHAP 1: Persiapan Lingkungan & Audit Awal
1. Verifikasi keberadaan seluruh struktur folder sesuai `docs/CONTEXT.md`; buat otomatis jika ada yang belum tersedia.
2. Periksa lingkungan Python/Node lokal. Buat virtual environment (`.venv` di root proyek) jika belum ada, lalu instal dependensi inti: `playwright`, `beautifulsoup4`, `httpx`, `trafilatura`, `pdfplumber`, `pypdf`, `pandas`, `rapidfuzz`, `pillow`. Jalankan `playwright install chromium` jika browser Playwright belum terpasang.
3. Periksa isi folder `Informasi/gemini_website/` (cek apakah file riset dari Website Gemini sudah ada). Catat ketersediaannya di `pipeline_state.json` untuk dipakai pada Tahap 5.

---

## TAHAP 2: Penjelajahan Internet Mendalam & Ekstraksi Dokumen PDF (`src/scraping_internet/`)
Bangun dan jalankan pipeline penjelajahan web multi-lapis:

1. **Multi-Query Deep Web Crawler (`web_discoverer.py`)**:
   - Lakukan pencarian luas lintas variasi kata kunci dan operator pencarian:
     - `"Yayasan Cahaya Inspirasi Sofyan Tan"`
     - `"YCIST"` + kombinasi: `Medan`, `Sofyan Tan`, `mitra`, `partner`, `kolaborasi`, `kerja sama`, `MoU`, `beasiswa`, `kebhinekaan`, `toleransi`, `perdamaian`, `kampus`, `sekolah`
     - `"Sofyan Tan Scholarship"` / `"Beasiswa Sofyan Tan"`
     - Nama program & entitas terhubung: `"Harmony Cards" YCIST`, `"Gerak Dampak Academy" YCIST`, `"InspirAction" YCIST`, `"Cahaya Inspirasi Sofyan Tan" "Sultan Iskandar Muda"`, serta setiap nama program baru yang ditemukan selama crawling (*snowball search*).
     - Kueri domain & file khusus: `filetype:pdf "Yayasan Cahaya Inspirasi Sofyan Tan"`, `filetype:pdf "YCIST" Medan`, `site:.ac.id "Yayasan Cahaya Inspirasi Sofyan Tan"`, `site:.go.id "Yayasan Cahaya Inspirasi Sofyan Tan"`.
   - Kunjungi seluruh URL relevan yang ditemukan (bukan hanya cuplikan snippet pencarian), ekstrak teks artikel penuh, tanggal terbit, serta seluruh entitas institusi yang disebut.
   - Simpan hasil mentah ke `Informasi/antigravity/web_scrape/YYYY-MM-DD_web_discovery.json`.

2. **PDF Downloader & Evidence Extractor (`pdf_extractor.py`)**:
   - Unduh setiap file PDF publik yang menyebut YCIST / Yayasan Cahaya Inspirasi Sofyan Tan ke `Informasi/antigravity/pdf_documents/`.
   - Ekstrak teks penuh dan cari setiap paragraf/tabel yang menyebut YCIST beserta nomor halaman dan konteks kerja samanya.
   - Simpan ringkasan ekstraksi ke `Informasi/antigravity/pdf_documents/YYYY-MM-DD_pdf_extracted.json`.

3. **Kanal Web Tambahan (YouTube & LinkedIn Publik)**:
   - Telusuri video YouTube dan halaman publik LinkedIn yang mencantumkan YCIST / Yayasan Cahaya Inspirasi Sofyan Tan; ambil judul, tanggal, deskripsi, dan nama pihak/mitra yang berkolaborasi.
   - Simpan ke `Informasi/antigravity/web_scrape/YYYY-MM-DD_youtube_linkedin.json`.

---

## TAHAP 3: Penjelajahan Media Sosial Mendalam & Analisis Poster (`src/scraping_sosmed/`)
Gunakan **Browser Subagent** atau **Playwright Persistent Context** (`user_data_dir="./.browser_profile"`) agar sesi login tersimpan aman.

### Protokol Jeda Login (Human-in-the-Loop)
- Buka Instagram dan Facebook. Jika belum login atau muncul tantangan keamanan/captcha:
  1. Simpan progres saat ini ke `pipeline_state.json` dengan status `WAITING_FOR_LOGIN`.
  2. Beri tahu pengguna secara jelas untuk melakukan login manual di jendela browser yang terbuka, lalu konfirmasi setelah selesai.
  3. Begitu pengguna mengonfirmasi login selesai, lanjutkan Tahap 3 hingga Tahap 7 secara otonomus tanpa berhenti lagi.

### Eksekusi Scraping Sosmed (Human-Paced)
Terapkan jeda acak 3.5–8 detik antar aksi scroll/klik agar aman dari pembatasan platform.

1. **Instagram Deep Explorer (`ig_explorer.py`)**:
   - Identifikasi akun resmi YCIST serta akun ekosistem terkait (mis. Sofyan Tan, YP Sultan Iskandar Muda, akun program beasiswa/acara YCIST).
   - Sisir **4 sumber data di Instagram**:
     a. **Bio & Linktree/Tautan Bio**: Periksa semua tautan mitra/program yang dipasang di bio.
     b. **Seluruh Feed & Reels** (dari terbaru hingga paling lama): Ambil URL postingan, tanggal unggah, teks *caption* penuh, **semua akun di header Instagram Collab**, dan semua `@mention`.
     c. **Tab Tagged (Ditandai)**: Gulir hingga postingan paling awal untuk menangkap semua unggahan kolaborasi yang dibuat oleh pihak mitra/komunitas lalu menandai YCIST.
     d. **Pencarian Tagar Program**: Telusuri tagar relevan (`#YCIST`, `#YayasanCahayaInspirasiSofyanTan`, `#SofyanTanScholarship`, `#HarmonyCards`, `#InspirAction`, dan tagar lain yang ditemukan).
   - Simpan hasil ke `Informasi/antigravity/instagram/YYYY-MM-DD_instagram_full.json`.

2. **Facebook Deep Explorer (`fb_explorer.py`)**:
   - Telusuri Halaman (Page) dan pencarian postingan publik Facebook terkait YCIST / Yayasan Cahaya Inspirasi Sofyan Tan.
   - Ekstrak postingan lini masa, tab **About**, tab **Events** (acara lampau & daftar *Co-host*), dan album foto acara.
   - Simpan hasil ke `Informasi/antigravity/facebook/YYYY-MM-DD_facebook_full.json`.

3. **Poster & Visual Logo Intelligence (`poster_analyzer.py`)**:
   - Unduh seluruh gambar poster/flyer kegiatan dari Instagram, Facebook, dan berita web ke `Informasi/antigravity/assets_poster/`.
   - Analisis setiap poster menggunakan kapabilitas **Multimodal Vision** (dibantu OCR bila perlu) untuk mengekstrak:
     - Nama acara & tanggal pelaksanaan.
     - Seluruh teks dan **logo institusi** di header maupun footer (penyelenggara, *co-organizer*, sponsor, donatur, pendukung acara, *media partner*, dan *community partner*).
   - Simpan hasil ekstraksi poster ke `Informasi/antigravity/assets_poster/YYYY-MM-DD_poster_extracted.json`.

---

## TAHAP 4: Penggalian Profil Mendalam Setiap Mitra (`src/scraping_internet/partner_profiler.py`)
1. Kumpulkan daftar **seluruh nama pihak/mitra unik** yang muncul dari Tahap 2 (Web/PDF/YT/LinkedIn), Tahap 3 (IG/FB/Poster), dan `Informasi/gemini_website/` (jika tersedia).
2. Untuk SETIAP mitra, kunjungi situs web resmi, profil LinkedIn resmi, atau halaman publik terpercaya mitra tersebut guna menggali secara mendalam **Poin 3**:
   - Deskripsi resmi organisasi/perusahaan/kampus/instansi.
   - Tujuan utama, visi, dan misi resmi.
   - Motto atau tagline resmi (isi `"TIDAK_TERCANTUM"` jika memang tidak ditemukan).
   - Nilai-nilai utama (*core values*) yang dianut dan ditonjolkan (mis. kebhinekaan, toleransi lintas agama/etnis, perdamaian, pendidikan inklusif, keberlanjutan lingkungan, pemberdayaan generasi muda, inovasi sosial, dll.).
3. Simpan hasil ke `Informasi/antigravity/web_scrape/YYYY-MM-DD_partner_profiles.json`.

---

## TAHAP 5: Penggabungan, Deduplikasi, & Normalisasi (`src/processing/merge_pipeline.py`)
Bangun dan jalankan skrip `src/processing/merge_pipeline.py` untuk melebur seluruh sumber data mentah menjadi dataset tunggal:
- Membaca seluruh file di `Informasi/gemini_website/` (baik `.csv` di `extracted_tables/` maupun `.md` di `raw_reports/`, jika sudah diisi pengguna; jika kosong, tetap lanjutkan dari sumber Antigravity dan catat di log bahwa file Gemini Website belum ditambahkan).
- Membaca seluruh file JSON di `Informasi/antigravity/` (`web_scrape/`, `pdf_documents/`, `instagram/`, `facebook/`, `assets_poster/`).
- Melakukan normalisasi entitas & deduplikasi cerdas (fuzzy matching + kamus alias) sehingga variasi nama seperti `"YP SIM"` / `"Yayasan Perguruan Sultan Iskandar Muda"` atau `"USTB"` / `"Universitas Satya Terra Bhinneka"` menyatu dalam satu `partner_id` (`MTR-001`, `MTR-002`, dst.).
- Menentukan `awal_kerja_sama` berdasarkan tanggal paling awal yang terverifikasi lintas seluruh bukti.
- Menulis 4 output baku ke `Informasi/master_data/` sesuai skema di `docs/CONTEXT.md`:
  1. `profil_mitra.csv`
  2. `log_kerja_sama.csv`
  3. `master_ycist.json`
  4. `missing_fields_audit.json` (daftar setiap mitra/kegiatan yang masih memiliki kolom `"TIDAK_TERCANTUM"`).

---

## TAHAP 6: Siklus Audit & Recheck Otonomus 6 Lapis (`docs/RECHECK_PROTOCOL.md`)
Setelah Tahap 5 selesai, JANGAN langsung berhenti. Baca `docs/RECHECK_PROTOCOL.md` dan jalankan audit serta penjelajahan putaran kedua secara otonomus:
1. Baca `Informasi/master_data/missing_fields_audit.json`.
2. Lakukan penelusuran ulang terfokus (*targeted deep dive*) untuk menambal setiap kolom `"TIDAK_TERCANTUM"` (khususnya profil/visi-misi/motto/nilai mitra serta tanggal pasti awal kerja sama).
3. Verifikasi ulang apakah ada nama program baru yang belum ditelusuri balik (reverse-search di Google, IG, FB, dan PDF) serta apakah ada logo di `assets_poster/` yang belum tercatat sebagai mitra.
4. Periksa konsistensi silang: pastikan setiap `partner_id` di `log_kerja_sama.csv` memiliki profil lengkap di `profil_mitra.csv`, dan tidak ada entri tanpa URL sumber / bukti poster.
5. Jalankan ulang `src/processing/merge_pipeline.py` untuk memperbarui seluruh file di `Informasi/master_data/`.

---

## TAHAP 7: Analisis Akhir & Penyusunan Laporan Komprehensif (`src/analysis/generate_report.py`)
Bangun dan jalankan `src/analysis/generate_report.py` untuk menghasilkan seluruh dokumen final di `Informasi/master_data/laporan_akhir/`:
1. **`LAPORAN_KOMPREHENSIF_MITRA_YCIST.md`**:
   - Ringkasan Eksekutif (total mitra unik per kategori, rentang tahun kerja sama, program paling kolaboratif).
   - Direktori Profil Mendalam Setiap Mitra (menjawab rinci Poin 1, 2, 3, 4, dan 5 lengkap dengan kutipan nilai-nilai yang dianut serta tautan bukti).
   - Tabel Kronologis Seluruh Kerja Sama dari awal hingga terbaru.
   - Pemetaan Keselarasan Nilai (*Value Alignment Matrix*): pengelompokan mitra berdasarkan nilai utama (Kebhinekaan & Toleransi, Pendidikan & Beasiswa, Lingkungan & Iklim, Kepemudaan & Olahraga, Pemberdayaan Sosial, dll.).
2. **`analisis_statistik_dan_nilai.json`**: Data agregat siap pakai untuk visualisasi/dashboard di masa depan.
3. **`AUDIT_LOG.md`**: Laporan transparansi eksekusi — mencatat seluruh tools yang digunakan, jumlah URL/PDF/postingan IG/FB/poster yang dipindai, perbandingan jumlah temuan sebelum vs sesudah Tahap 6 (Recheck), daftar sumber yang tidak bisa diakses (jika ada), dan status integrasi file `Informasi/gemini_website/`.