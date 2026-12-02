# Progres Fase FX ForecastOps Indonesia

Diperbarui: 2 Desember 2026

Tenggat: **progres 4 Desember 2026** · **final 13 Januari 2027** ([Proposal §8](TUGAS%20AKHIR-AAI.pdf))

Status: ✅ selesai · 🟡 sebagian · ⬜ belum. Langkah bertanda ★ ditambahkan setelah daftar awal dicocokkan dengan proposal.

## Ringkasan

| Fase | Selesai | Sebagian | Belum | Total |
|---|---:|---:|---:|---:|
| Tahap 0 Validasi environment | 5 | 0 | 0 | 5 |
| Fase 1 Fondasi dan model | 7 | 1 | 1 | 9 |
| Fase 2 Pipeline AWS | 0 | 4 | 4 | 8 |
| Fase 3 Registry dan dashboard | 2 | 4 | 1 | 7 |
| Fase 4 Robustness, monitoring, dokumentasi | 0 | 4 | 2 | 6 |
| Fase 5 Demo dan perbaikan akhir | 0 | 0 | 4 | 4 |
| **Total** | **14** | **13** | **12** | **39** |

## Tahap 0 Validasi environment · selesai

| # | Langkah | Status | Oleh |
|---|---|---|---|
| 0.A | Environment lokal | ✅ | Tim · [env-report](env-report.txt) |
| 0.B | Audit AWS Learner Lab | ✅ | Tim · [matriks AWS](aws-capability-matrix.md) |
| 0.C | Kelayakan API Bank Indonesia | ✅ | Tim · [temuan BI](bi-api-findings.md) |
| 0.D | Snapshot dan profil data | ✅ | Tim · [profil data](data-profile.md) |
| 0.E | Repo dan CI | ✅ | Tim |

Catatan: hasil uji jadwal saat lab tertutup ([matriks §9](aws-capability-matrix.md#9-uji-ketahanan-lintas-sesi--sedang-berjalan)) dan GET API BI dari Lambda belum tercatat di repo. Keduanya dibawa ke 2.0 dan 2.1. GET API BI dengan User-Agent nama proyek berhasil dari laptop dan dari runner GitHub Actions pada 2 Des 2026; dari Lambda belum.

## Fase 1 Fondasi dan model

| # | Langkah | Status | Oleh | Yang kurang |
|---|---|---|---|---|
| 1.1 | Kontrak data dan kunci data uji | ✅ | Timothy | |
| 1.2 | Kerangka walk-forward | ✅ | Aaron | `src/evaluation/walk_forward.py`. Random walk di snapshot demo identik dengan `jisdor.py`: 475 tanggal, MAE 42,28, RMSE 57,06, akurasi arah 0,6% |
| 1.3 | Baseline random walk | ✅ | Vincent | |
| 1.4 | Feature engineering | ✅ | Vincent, Aaron | `src/features/jisdor.py`: 5 fitur demo + momentum_20, jarak_rata_rata_20, volatilitas_20, hari_target. Dipakai XGBoost di 1.6 |
| 1.5 | ARIMA | ✅ | Aaron | ARIMA(2,1,1) pada log kurs, refit tiap 20 hari. Validasi MAE 42,33 vs random walk 42,28. [Hasil](hasil-arima.md) |
| 1.6 | XGBoost | ✅ | Vincent, Aaron | Walk-forward, 16 kandidat. Terpilih 9 fitur, depth 2, 100 pohon, lr 0,03. Validasi MAE 42,53. [Hasil](hasil-xgboost.md) |
| 1.7 | Perbandingan dan reproducibility | ✅ | Vincent, Aaron | `src/evaluation/bandingkan.py`. Run menyimpan parameter, hash data, commit, versi pustaka. Tidak ada model yang mengalahkan random walk. [Hasil](hasil-perbandingan.md) |
| 1.8 | Bukti trigger otomatis | 🟡 | Timothy, Aaron | Alur harian `src/pipeline/harian.py` jalan ujung ke ujung dengan API BI, dipicu manual dari laptop. Pemicu otomatis menunggu 2.0. [Alur harian](keputusan-arsitektur.md#alur-harian-yang-sudah-jalan) |
| ★1.9 | Evaluasi akhir data uji Jan–Sep 2026 | ⬜ | | Setelah konfigurasi dikunci (proposal §5). Okt–Nov tetap cadangan, keputusan tim 26 Nov (`periode.py`) |

## Fase 2 Pipeline AWS

| # | Langkah | Status | Oleh | Yang kurang |
|---|---|---|---|---|
| ★2.0 | Keputusan Jalur A atau C | 🟡 | Aaron (draf), tim | Usulan Jalur C bersyarat. Menunggu bukti jadwal saat lab tutup dan GET API BI dari Lambda, lalu persetujuan tim. [Usulan](keputusan-arsitektur.md) |
| 2.1 | Lambda ingestion | 🟡 | Aaron | Logika ambil ulang sejak tanggal valid terakhir ada di `src/pipeline/harian.py`. Belum dibungkus Lambda, dan GET dari Lambda belum terbukti |
| 2.2 | Glue job validasi dan fitur | ⬜ | | |
| 2.3 | Skrip training SageMaker | 🟡 | Aaron | Cadangan Docker §6.1 siap: `Dockerfile` alur harian, dibangun dan diuji di CI. SageMaker training job belum diuji. [Container](keputusan-arsitektur.md#container-alur-harian) |
| 2.4 | Step Functions utuh | ⬜ | | Cabang `Catch` belum terbukti di repo |
| 2.5 | EventBridge Scheduler | ⬜ | | |
| 2.6 | Katalog Athena | ⬜ | | |
| 2.7 | Infrastructure as code | 🟡 | | Pola ada di `infra/uji-jadwal/pasang.sh` |

## Fase 3 Registry dan dashboard

| # | Langkah | Status | Oleh | Yang kurang |
|---|---|---|---|---|
| 3.1 | Model registry | 🟡 | Aaron | `src/pipeline/registry.py`: kandidat per run dan penunjuk model aktif, berkas lokal di `artifacts/registry/`. Belum di penyimpanan persisten (menunggu 2.0) |
| 3.2 | Aturan promosi model | ✅ | Aaron | Tanpa langkah gagal, data tidak menyusut, MAE validasi paling banyak Rp1 lebih buruk dari model aktif, prediksi bergeser < 5%. Ditolak = model aktif dipertahankan. [Aturan](keputusan-arsitektur.md#model-registry-dan-aturan-promosi) |
| 3.3 | Penyimpanan prediksi | 🟡 | Vincent | Tulis ke S3 |
| 3.4 | Dashboard halaman prediksi | ✅ | Vincent | |
| 3.5 | Dashboard halaman operasional | 🟡 | Aaron | `dashboard/pages/operasional.py`: run terakhir, waktu pembaruan data, model aktif, evaluasi, riwayat training dan run. Membaca berkas lokal; versi S3 menyusul 3.7. [Halaman](keputusan-arsitektur.md#halaman-operasional) |
| 3.6 | CI/CD | 🟡 | Timothy, Aaron | CI juga jalan untuk push ke `aaron`. Alur harian melatih ulang saat commit berubah, tetapi belum dipicu otomatis oleh CI |
| ★3.7 | Dashboard membaca S3 dan dipasang | ⬜ | | Sekarang hanya lokal dari JSON |

## Fase 4 Robustness, monitoring, dokumentasi

| # | Langkah | Status | Oleh | Yang kurang |
|---|---|---|---|---|
| 4.1 | Skenario (a) API gagal sementara | 🟡 | Aaron | Retry terbatas di alur harian, teruji lokal. Uji di pipeline nyata |
| 4.2 | Skenario (b) respons invalid | 🟡 | Vincent, Aaron | Alur harian menolak dan menyimpan respons invalid tanpa menimpa snapshot, teruji lokal. Uji di pipeline nyata |
| 4.3 | Skenario (c) training gagal | 🟡 | Vincent, Timothy, Aaron | Alur harian mempertahankan JSON dashboard lama, teruji lokal. Uji di pipeline nyata, bukti dicatat di repo |
| 4.4 | Monitoring CloudWatch | ⬜ | | |
| 4.5 | Dokumentasi teknis | 🟡 | | Dokumen audit lengkap. Dokumentasi pipeline menyusul Fase 2 |
| 4.6 | Laporan akhir | ⬜ | | Termasuk lampiran penggunaan GenAI |

## Fase 5 Demo dan perbaikan akhir · 10–13 Januari

Empat langkah, semua ⬜.

## Urutan pengerjaan

| Gelombang | Kapan | Langkah |
|---|---|---|
| 1 Kejar progres | s/d 4 Des | 1.2 → 1.5 → 1.4 → 1.6 → 1.7 |
| 2 Gerbang arsitektur | awal Des | 2.0, sisa 1.8 |
| 3 Pipeline AWS | Des | 2.1 → 2.6, 2.7, 3.3 |
| 4 Registry dan dashboard | pertengahan–akhir Des | 3.1 → 3.2 → 3.5 → 3.7, 3.6 |
| 5 Robustness dan evaluasi | akhir Des–awal Jan | 4.1–4.4, 1.9, 4.5 |
| 6 Final | 10–13 Jan | 4.6, Fase 5 |
