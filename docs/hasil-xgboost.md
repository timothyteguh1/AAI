# Pemilihan Hiperparameter XGBoost

Dijalankan 2 Desember 2026 · Langkah 1.6 · [Kode](../src/models/xgboost_jisdor.py) · [Fitur](../src/features/jisdor.py) · [Proposal §4.3 dan §5](TUGAS%20AKHIR-AAI.pdf)

**Data:** snapshot demo salinan reksadana-id, 3.278 observasi, 20 Mei 2013 sampai 1 Desember 2026. [Sumber snapshot](../README.md#demo-lokal)

**Hasil: XGBoost dengan 9 fitur, max_depth 2, 100 pohon, learning rate 0,03, latih ulang tiap 20 hari kerja.** Di validasi 2024–2025, model ini lebih buruk sedikit dari random walk dan ARIMA.

## Aturan pemilihan

Aturan ini ditulis di kode sebelum angka validasi dilihat.

1. Grid terbatas sebanyak 16 kandidat: set fitur {demo 5, lengkap 9} × max_depth {2, 3} × jumlah pohon {100, 300} × learning rate {0,03; 0,1}.
2. Semua kandidat dinilai walk-forward di validasi 2024–2025. Latih ulang tiap 20 hari kerja dengan jendela membesar sejak 2013, sama dengan ARIMA.
3. Kandidat dengan langkah gagal didiskualifikasi. Pemenang adalah MAE validasi terendah. Kalau seri, menang model yang lebih sederhana.

Model memprediksi log return observasi berikutnya, lalu hasilnya dikalikan ke kurs terakhir. Jumlah pohon dipilih dari validasi, bukan dengan early stopping pada data uji seperti di Ar-Rahmah dan Yasin. Data uji Januari–September 2026 tidak dipakai.

## Validasi walk-forward 2024–2025

475 tanggal target, nol langkah gagal untuk semua kandidat. Enam terbaik dari 16 kandidat. Akurasi arah di tabel ini memakai perbandingan persis; angka resmi dengan toleransi Rp0,5 ada di [perbandingan resmi](hasil-perbandingan.md).

| Fitur | Kedalaman | Pohon | Learning rate | MAE (Rp) | RMSE (Rp) | Akurasi arah |
|---|---:|---:|---:|---:|---:|---:|
| **lengkap** | **2** | **100** | **0,03** | **42,53** | 57,17 | 52,8% |
| demo | 2 | 100 | 0,03 | 42,54 | 57,11 | 52,2% |
| lengkap | 3 | 100 | 0,03 | 42,63 | 57,12 | 52,6% |
| demo | 3 | 100 | 0,03 | 42,69 | 57,12 | 52,4% |
| lengkap | 3 | 300 | 0,03 | 42,76 | 57,13 | 52,0% |
| lengkap | 2 | 300 | 0,03 | 42,81 | 57,43 | 53,9% |

Kandidat terburuk (demo, kedalaman 3, 300 pohon, learning rate 0,1) mencapai MAE 44,02. Tabel lengkap dibuat oleh `python -m src.models.xgboost_jisdor`.

## Perbandingan sementara

Ketiga model diukur pada 475 tanggal yang sama. Akurasi arah memakai toleransi Rp0,5 dari langkah 1.7. [Perbandingan resmi](hasil-perbandingan.md)

| Model | MAE (Rp) | RMSE (Rp) | Akurasi arah |
|---|---:|---:|---:|
| Random walk | **42,28** | 57,06 | 0,6% |
| ARIMA(2,1,1) | 42,33 | **57,06** | 25,7% |
| XGBoost lengkap d2 n100 lr0,03 | 42,53 | 57,17 | 51,4% |

## Temuan

- **Semakin sederhana modelnya, semakin baik hasilnya.** MAE naik terus seiring pohon bertambah, learning rate naik, dan kedalaman bertambah. Kandidat terpilih berada di ujung grid yang paling sederhana. Model paling sederhana yang mungkin, yaitu meramal retur nol, adalah random walk itu sendiri. Ini tanda bahwa fitur historis hampir tidak membawa informasi tentang retur hari berikutnya. Grid tidak diperluas sesudah angka terlihat, karena perluasan seperti itu termasuk memilih dengan data validasi.
- **Fitur tambahan 1.4 tidak membawa perbedaan berarti.** Set lengkap unggul Rp0,02 di MAE, tetapi kalah Rp0,06 di RMSE dibanding set demo.
- **Akurasi arah 51,4% lebih rendah dari tebakan sederhana.** Pada data validasi, kurs naik di 251 dari 475 hari, turun di 221 hari, dan tetap di 3 hari. Selalu menebak "naik" mendapat 52,8%.
- XGBoost demo di `laporan-progres-1.md` dilatih sekali sampai 2023 dan mendapat MAE 42,55. Versi walk-forward hampir sama, sehingga latih ulang tidak banyak mengubah hasil.

## Catatan untuk laporan

- MAE validasi kandidat terpilih bias ke bawah karena 16 kandidat dibandingkan di data yang sama. Angka yang tidak bias baru didapat dari evaluasi akhir (langkah 1.9).
- `hari_target` memakai kalender Senin–Jumat. Pada hari sebelum libur nasional, nilainya hanya perkiraan.
- Hasil memakai `random_state=42` dan `n_jobs=2`. Dua run dengan pengaturan yang sama memberi prediksi identik (diuji di `tests/test_xgboost_jisdor.py`).

## Cara menjalankan ulang

```bash
uv run python -m src.models.xgboost_jisdor --data data/curated/jisdor-demo.parquet
```

Hasil lengkap ditulis ke `artifacts/xgboost-pemilihan.json`. Folder itu tidak di-commit. Pada laptop M-series, run memakan sekitar 80 detik.
