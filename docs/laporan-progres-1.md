# Laporan Progres 1 FX ForecastOps Indonesia

TF4580 Applied Artificial Intelligence

Proyek ini memprediksi kurs JISDOR USD/IDR satu hari kerja ke depan. Pada progres pertama, alur lokal dari snapshot data hingga dashboard sudah dapat didemokan.

## Status repo

| Bagian | Progres |
|---|---|
| **Data dan preprocessing** | Snapshot demo berisi **3.278 observasi** dari 20 Mei 2013 hingga 1 Desember 2026. Demo memakai salinan publik data BI. Parser XML sudah memeriksa struktur respons, duplikat, tanggal, mata uang, dan nilai kurs. [Sumber snapshot](../README.md#demo-lokal) · [Parser](../src/ingestion/parse_jisdor.py) |
| **Pembagian periode** | Latih sampai 2023 (**2.583** observasi), validasi 2024–2025 (**475**), uji akhir Januari–September 2026 (**176**), dan cadangan (**44**). Fitur di setiap tanggal prediksi memakai kurs yang sudah tersedia saat itu. [Pembagian periode](../src/evaluation/periode.py) · [Notebook](../notebooks/prediksi-jisdor.ipynb) |
| **Model** | Random walk memakai kurs terakhir. XGBoost dilatih sekali pada periode latih dengan fitur lag, rata-rata bergerak, dan volatilitas log return. [Skrip model](../src/models/jisdor.py) |
| **Notebook** | Semua sel sudah dijalankan. Notebook mencakup EDA data latih, ukuran input XGBoost, tabel perbandingan model, analisis galat, dan prediksi terbaru. [Notebook JISDOR](../notebooks/prediksi-jisdor.ipynb) |
| **Dashboard** | Streamlit menampilkan kurs terakhir, prediksi per model, grafik aktual dan prediksi, serta MAE dan RMSE. Skrip membaca Parquet dan menulis JSON yang dapat dibaca dashboard dari path terpisah. Uji input rusak mempertahankan hasil valid sebelumnya. [Dashboard](../dashboard/app.py) · [Cara menjalankan](../README.md#demo-lokal) |
| **Pengujian dan CI** | **36 tes lokal lulus**, beserta lint dan cek format Ruff. Smoke test ARIMA mencatat peringatan konvergensi. Workflow GitHub Actions sudah memuat lint, format, tes, dan pengecekan pola kredensial. [Workflow CI](../.github/workflows/ci.yml) |
| **AWS** | Uji awal membuktikan **EventBridge → Lambda → S3** saat Learner Lab aktif. Akses data BI dari Lambda dan eksekusi lintas sesi masih perlu dibuktikan sebelum menjalankan pipeline harian di AWS. [Matriks uji AWS](aws-capability-matrix.md#8-hasil-uji-langsung) · [Kajian kelayakan](proposal-feasibility.md) |

## Hasil validasi 2024–2025

| Model | MAE (Rp/USD) | RMSE (Rp/USD) | MAPE |
|---|---:|---:|---:|
| Random walk | **42,28** | 57,06 | **0,262%** |
| XGBoost | 42,55 | **56,99** | 0,264% |

Kedua model dinilai pada 475 tanggal yang sama. Random walk punya MAE lebih rendah Rp0,27 dan XGBoost punya RMSE lebih rendah Rp0,07. [Hasil notebook](../notebooks/prediksi-jisdor.ipynb)

## Tahap berikutnya

1. Tambahkan ARIMA dan bandingkan ketiga model satu hari kerja ke depan. Tetapkan konfigurasi dari validasi sebelum menjalankan uji akhir.
2. Buktikan Lambda menerima data JISDOR yang valid dan periksa penjadwalan saat lab tertutup. Setelah itu, sambungkan snapshot di S3, job model, dan keluaran untuk dashboard.
