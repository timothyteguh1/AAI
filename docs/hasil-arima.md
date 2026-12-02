# Pemilihan Orde ARIMA

Dijalankan 2 Desember 2026 · Langkah 1.5 · [Kode](../src/models/arima.py) · [Proposal §4.2 dan §5](TUGAS%20AKHIR-AAI.pdf)

**Data:** snapshot demo salinan reksadana-id, 3.278 observasi, 20 Mei 2013 sampai 1 Desember 2026. Ini bukan snapshot BI tim (3.274 observasi). [Sumber snapshot](../README.md#demo-lokal)

**Hasil: ARIMA(2,1,1) tanpa drift pada log kurs, latih ulang tiap 20 hari kerja.** Di validasi 2024–2025, hasilnya praktis sama dengan random walk.

## Aturan pemilihan

Aturan ini ditulis di kode sebelum angka validasi dilihat.

1. Tentukan d dari uji ADF dan KPSS pada log kurs periode latih. Hasil yang bertentangan dianggap belum stasioner.
2. Estimasi grid p, q ∈ {0, 1, 2}, dengan dan tanpa drift, hanya pada periode latih (sampai 2023, 2.583 observasi). ARIMA(0,1,0) tanpa drift dikeluarkan karena setara random walk. Kandidat yang tidak konvergen dibuang.
3. Nilai tiga kandidat dengan AIC terendah lewat walk-forward di validasi 2024–2025. Latih ulang tiap 20 hari kerja, sama dengan run yang dilaporkan.
4. Kandidat dengan langkah gagal didiskualifikasi. Pemenang adalah MAE validasi terendah. Kalau seri, menang yang parameternya lebih sedikit.

Data uji Januari–September 2026 tidak dipakai.

## Stasioneritas log kurs, periode latih

| Deret | ADF konstanta (p) | ADF konstanta + tren (p) | KPSS (p) |
|---|---:|---:|---:|
| Level | 0,008 | 0,001 | ≤ 0,01 |
| Selisih pertama | < 0,001 | < 0,001 | ≥ 0,10 |

Pada level, ADF menolak akar unit tetapi KPSS menolak stasioneritas. Hasil ini bertentangan, sehingga level dianggap belum stasioner. Selisih pertama lolos kedua uji. **d = 1.**

## Kandidat di periode latih

Enam teratas menurut AIC dari 17 kandidat. Tabel lengkap dibuat oleh `python -m src.models.arima`.

| Kandidat | k | AIC | BIC | Konvergen |
|---|---:|---:|---:|---|
| ARIMA(2,1,1) + drift | 4 | −20.754,4 | −20.725,1 | ya |
| ARIMA(2,1,1) | 3 | −20.754,2 | −20.730,8 | ya |
| ARIMA(1,1,2) + drift | 4 | −20.753,3 | −20.724,1 | ya |
| ARIMA(1,1,2) | 3 | −20.753,0 | −20.729,6 | ya |
| ARIMA(1,1,0) + drift | 2 | −20.752,3 | −20.734,7 | ya |
| ARIMA(2,1,2) + drift | 5 | −20.751,5 | −20.716,4 | **tidak** |

Selisih AIC antarkandidat kecil, sekitar 3 poin. BIC lebih memilih model sederhana: BIC terbaik ARIMA(1,1,0) tanpa drift (−20.739,3). Tiga kandidat yang tidak konvergen: ARIMA(2,1,2) + drift, ARIMA(0,1,1) + drift, dan ARIMA(0,1,1).

## Validasi walk-forward 2024–2025

475 tanggal target, nol langkah gagal untuk semua kandidat.

| Model | MAE (Rp) | RMSE (Rp) | MAPE | Akurasi arah | Refit tidak konvergen |
|---|---:|---:|---:|---:|---:|
| **ARIMA(2,1,1)** | **42,33** | 57,06 | 0,263% | 50,9% | 2 dari 24 |
| ARIMA(1,1,2) + drift | 42,47 | 56,80 | 0,264% | 52,0% | 4 dari 24 |
| ARIMA(2,1,1) + drift | 62,04 | 119,86 | 0,383% | 53,5% | 1 dari 24 |
| *Random walk (pembanding)* | *42,28* | *57,06* | *0,262%* | *0,6%* | — |

**ARIMA(2,1,1) tidak mengungguli random walk.** MAE-nya lebih buruk Rp0,05 dan RMSE-nya sama sampai dua desimal. Ini sejalan dengan Meese dan Rogoff yang dikutip proposal. Parameter di periode latih menjelaskan alasannya: AR1 = 0,99 dan MA1 = −0,86 hampir saling meniadakan, sehingga prediksinya dekat dengan kurs terakhir.

ARIMA(2,1,1) + drift gagal karena satu estimasi ulang. Sejak sekitar 20 Juni 2024, prediksinya meleset sekitar Rp600 di bawah kurs selama satu jendela refit. Aturan MAE menyingkirkannya.

Akurasi arah random walk hanya 0,6% karena random walk selalu menebak "tetap", dan kurs tidak berubah hanya pada 3 dari 475 hari. Akurasi arah di tabel ini dihitung dengan perbandingan persis. Pada 235 dari 475 langkah, prediksi ARIMA hanya bergeser kurang dari Rp0,01 dari kurs terakhir, sehingga angka 50,9% sebagian besar berasal dari pergeseran yang tidak berarti. Sejak langkah 1.7, prediksi yang bergeser kurang dari Rp0,5 dihitung "tetap" karena JISDOR terbit dalam rupiah bulat. Dengan aturan itu akurasi arah ARIMA(2,1,1) menjadi 25,7%. [Perbandingan resmi](hasil-perbandingan.md)

## Residu ARIMA(2,1,1) di periode latih

Residu pertama (level) dibuang. Hasil: 2.582 residu.

| Uji | Lag 10 (p) | Lag 20 (p) | Arti |
|---|---:|---:|---|
| Ljung-Box residu (df dikurangi p + q) | 0,24 | 0,17 | Tidak ada autokorelasi tersisa yang signifikan |
| Ljung-Box residu kuadrat | < 0,001 | < 0,001 | Ada heteroskedastisitas (volatility clustering) |

Struktur rata-rata sudah tertangkap. Varians tidak konstan, wajar untuk data kurs, dan ARIMA memang tidak memodelkannya. Dampaknya ke interval prediksi, bukan ke prediksi titik yang dinilai di proyek ini. Orde tidak diubah demi lolos uji.

## Catatan untuk laporan

- MAE validasi ARIMA(2,1,1) bias ke bawah karena validasi ikut dipakai memilih. Angka yang tidak bias baru didapat dari evaluasi akhir (langkah 1.9).
- Prediksi dikembalikan ke rupiah dengan `exp`. Hasilnya median, bukan rata-rata, ramalan log. Pada volatilitas harian sekitar 0,4%, selisihnya sekitar Rp0,15.
- Latih ulang tiap 20 hari kerja menghemat biaya. Di antara latih ulang, model tetap memfilter riwayat terbaru dengan parameter tetap, jadi asal prediksi selalu kurs terakhir.
- XGBoost di `laporan-progres-1.md` dilatih sekali, bukan walk-forward. Perbandingan sah ketiga model menunggu langkah 1.6 dan 1.7.

## Cara menjalankan ulang

```bash
uv run python -m src.models.arima --data data/curated/jisdor-demo.parquet
```

Hasil lengkap ditulis ke `artifacts/arima-pemilihan.json`. Folder itu tidak di-commit. Pada laptop M-series, run memakan sekitar 75 detik.
