# RECHECK_PROTOCOL.md — Protokol Audit 6 Lapis (Zero Blind-Spot Verification)

Dokumen ini dijalankan SETELAH putaran pertama scraping & penggabungan data selesai. Tujuan utamanya adalah memastikan tidak ada satu pun mitra, dokumen, atau postingan media sosial yang terlewat, serta menambal kolom `"TIDAK_TERCANTUM"`.

## Lapis 1: Audit Kelengkapan 5 Pilar per Mitra
Periksa `Informasi/master_data/profil_mitra.csv` dan `log_kerja_sama.csv`:
- Apakah ada mitra di `log_kerja_sama.csv` yang belum memiliki entri lengkap di `profil_mitra.csv`?
- Untuk setiap mitra yang kolom `deskripsi_organisasi`, `tujuan_visi_misi`, `motto`, atau `nilai_utama`-nya masih `"TIDAK_TERCANTUM"`, jalankan pencarian ulang terfokus ke situs resmi mitra, profil LinkedIn resmi mitra, atau akta/profil publik organisasi tersebut.

## Lapis 2: Audit Celah Media Sosial (Instagram & Facebook)
Verifikasi ulang secara spesifik:
1. **Tab Tagged Instagram**: Apakah scroll sudah mencapai postingan paling bawah (paling lama)? Sering kali kolaborasi tahun-tahun awal hanya muncul di tab Tagged akun mitra.
2. **Instagram Collab & Reels**: Apakah nama akun kedua/ketiga pada fitur *Collab* sudah diekstrak seluruhnya (bukan hanya akun utama)?
3. **Facebook Events & Foto**: Apakah tab *Events* (acara lampau/past events) dan deskripsi album foto di halaman Facebook YCIST sudah diperiksa?
4. **Reverse Search dari Nama Program**: Untuk setiap nama program yang ditemukan di berita (misal *Harmony Cards*, *Gerak Dampak Academy*, *InspirAction*, *Sofyan Tan Scholarship*), lakukan pencarian tagar (`#HarmonyCards`, `#YCIST`, `#SofyanTanScholarship`, dll.) di Instagram dan Facebook untuk menangkap mitra pendukung yang tidak di-tag langsung.

## Lapis 3: Audit Visual Poster & Flyer (`assets_poster/`)
- Pastikan setiap poster kegiatan memiliki daftar seluruh logo/nama institusi yang tertera di header dan footer.
- Jika ditemukan logo/nama organisasi di poster yang belum ada di `profil_mitra.csv` (sering terjadi pada *media partner*, sponsor lokal, atau komunitas pendukung), tambahkan ke database dan telusuri profilnya.

## Lapis 4: Audit Dokumen PDF & Publikasi Eksternal
- Periksa kembali apakah ada laporan tahunan mitra besar (misal Indika Foundation, kementerian, universitas mitra, atau lembaga donor) yang menyebut YCIST di dalam teks PDF tetapi terlewat oleh pencarian HTML biasa.
- Ekstrak nomor halaman dan kutipan kalimat relevan sebagai bukti autentik.

## Lapis 5: Validasi Kronologi (`awal_kerja_sama`)
- Bandingkan tanggal paling awal di berita web vs tanggal postingan paling awal di IG/FB vs tanggal pada poster/PDF.
- Pastikan kolom `awal_kerja_sama` mencatat tanggal paling tua yang terverifikasi secara akurat (format `YYYY-MM-DD` atau `YYYY-MM` jika tanggal pasti tidak tersedia).

## Lapis 6: Pembaruan Final
- Jalankan ulang `src/processing/merge_pipeline.py` dan `src/analysis/generate_report.py`.
- Catat log perubahan (jumlah mitra sebelum vs sesudah recheck, jumlah program kerja sama baru yang ditemukan) di `Informasi/master_data/laporan_akhir/AUDIT_LOG.md`.