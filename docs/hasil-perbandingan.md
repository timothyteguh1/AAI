# Perbandingan Random Walk, ARIMA, dan XGBoost

Langkah 1.7 · Periode validasi 2024–2025 · [Kode](../src/evaluation/bandingkan.py) · [Proposal §5](TUGAS%20AKHIR-AAI.pdf)

**Tidak ada model yang mengalahkan random walk.** Selisih MAE ketiga model hanya Rp0,25 pada sekitar Rp42, tanpa uji signifikansi. Hasil ini belum layak dibaca sebagai peringkat.

## Hasil

475 tanggal target yang sama untuk ketiga model, nol langkah gagal.

| Model | Konfigurasi terkunci | MAE (Rp) | RMSE (Rp) | MAPE | Akurasi arah |
|---|---|---:|---:|---:|---:|
| Random walk | kurs terakhir | 42,28 | 57,06 | 0,262% | 0,6% |
| ARIMA | (2,1,1) tanpa drift, log kurs, refit tiap 20 hari | 42,33 | 57,06 | 0,263% | 25,7% |
| XGBoost | 9 fitur, depth 2, 100 pohon, lr 0,03, refit tiap 20 hari | 42,53 | 57,17 | 0,264% | 51,4% |
| *Pembanding: selalu menebak "naik"* | | | | | *52,8%* |

Akurasi arah memakai tiga kategori: naik, turun, dan tetap. JISDOR terbit dalam rupiah bulat, jadi prediksi yang bergeser kurang dari Rp0,5 dari kurs terakhir dihitung "tetap".

- Random walk selalu memprediksi "tetap", padahal kurs hanya tidak berubah pada 3 dari 475 hari.
- ARIMA meramal perubahan di bawah Rp0,5 pada 253 dari 475 langkah. Langkah itu dihitung "tetap", padahal kurs hampir selalu berubah, sehingga akurasinya turun ke 25,7%.
- XGBoost dan ARIMA sama-sama tidak mengalahkan tebakan "selalu naik" (52,8%).

Rincian pemilihan tiap model: [ARIMA](hasil-arima.md) · [XGBoost](hasil-xgboost.md)

## Catatan run

| | |
|---|---|
| Run ID | `20261202T123321Z-b7571c5` |
| Commit kode | `b7571c5d36818e5994fcd02bc62262bb7156d982`, tanpa perubahan yang belum di-commit |
| Data | Bank Indonesia (salinan reksadana-id), 3.278 observasi, 20 Mei 2013 sampai 1 Desember 2026 |
| SHA-256 berkas Parquet | `4c60b4f1312d9fdbd0b20ba617ea876f6e952b802a0e8a2cf15378a8d852dadf` |
| SHA-256 isi `tanggal,kurs` | `4849791450058c71a8f13833d6f715965644b3aaf80d3fbd6fabbf91d4389158` |
| Lingkungan | Python 3.11.16, pandas 3.1.1, numpy 2.4.6, statsmodels 0.15.0, xgboost 3.2.0 |
| Waktu latih total | ARIMA 8,9 detik untuk 24 latih ulang, XGBoost 1,0 detik untuk 24 latih ulang |

Hash berkas Parquet bisa berbeda antar laptop walaupun datanya sama, karena byte Parquet tergantung cara file ditulis. Untuk mencocokkan data antaranggota, pakai hash isi.

## Prediksi hari kerja berikutnya

Dihitung dari kurs 1 Desember 2026 (Rp18.392):

| Model | Prediksi |
|---|---:|
| Random walk | Rp18.392,00 |
| ARIMA | Rp18.392,00 |
| XGBoost | Rp18.397,11 |

Model untuk prediksi ini dilatih pada **semua** data yang tersedia, termasuk periode uji Januari–September 2026. Evaluasi validasi di atas tidak terpengaruh. Sejak 2 Desember 2026 ini menjadi kebijakan alur harian: model prediksi harian dilatih dengan semua data, sedangkan data uji tetap terkunci untuk evaluasi dan pemilihan parameter. [Keputusan dan alasannya](keputusan-arsitektur.md#keputusan-yang-sudah-diambil)

## Catatan untuk laporan

- Angka validasi ARIMA dan XGBoost bias ke bawah karena validasi ikut dipakai memilih konfigurasi. Angka yang tidak bias baru didapat dari evaluasi akhir (langkah 1.9).
- Evaluasi akhir dijalankan dengan perintah yang sama dan izin eksplisit:

```bash
uv run python -m src.evaluation.bandingkan --data data/curated/jisdor-demo.parquet \
  --sumber 'Bank Indonesia (salinan reksadana-id)' --bagian uji --alasan-uji 'evaluasi akhir 1.9'
```

## Cara menjalankan ulang

```bash
uv run python -m src.evaluation.bandingkan --data data/curated/jisdor-demo.parquet \
  --sumber 'Bank Indonesia (salinan reksadana-id)' --dashboard artifacts/jisdor-demo.json
uv run streamlit run dashboard/app.py
```

Catatan run lengkap tersimpan di `artifacts/runs/<run_id>.json`. Opsi `--dashboard` juga menulis JSON yang dibaca dashboard, kini dengan ketiga model. Run memakan sekitar 25 detik.
