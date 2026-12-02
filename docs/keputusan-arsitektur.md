# Usulan Keputusan Arsitektur: Jalur A atau C

Langkah ★2.0 · Draf 2 Desember 2026 · **Status: usulan, menunggu bukti AWS dan persetujuan tim** · [Proposal §6 dan §6.1](TUGAS%20AKHIR-AAI.pdf)

**Usulan: Jalur C untuk otomatisasi harian, Learner Lab untuk demo arsitektur saat sesi aktif.** Usulan ini bersyarat. Satu-satunya dasar bahwa jadwal mati saat lab tutup adalah komentar di kode uji, belum ada bukti yang tercatat. Kalau bukti menunjukkan jadwal tetap jalan, usulan berubah ke Jalur A.

## Tiga jalur

| Jalur | Isi | Status terhadap proposal |
|---|---|---|
| A | Seluruh arsitektur §6 di Learner Lab: EventBridge Scheduler → Lambda → Glue → Step Functions → SageMaker | Sesuai proposal |
| B | Tetap di Learner Lab, tetapi layanan yang tidak bisa dipakai diganti. Glue diganti Lambda, training SageMaker diganti Docker | Penggantian training ke Docker diizinkan §6.1. Penggantian Glue wajib didokumentasikan |
| C | Pemicu harian, komputasi, dan penyimpanan dipindah ke luar Learner Lab. Learner Lab dipakai untuk demo arsitektur saat sesi aktif | Penyimpangan dari §6. Wajib didokumentasikan terbuka (§6.1) |

Definisi Jalur B di atas adalah tafsiran dokumen ini. Matriks AWS dan `besok.md` hanya menyebut A dan C secara eksplisit.

## Bukti yang sudah ada

| Pertanyaan | Bukti | Kekuatan |
|---|---|---|
| Scheduler memanggil Lambda saat lab aktif | Object `20261125T121017Z.json` berisi `"sumber": "eventbridge-scheduler"`. [Matriks §8](aws-capability-matrix.md#8-hasil-uji-langsung) | Terbukti |
| Scheduler tetap memanggil Lambda saat lab tutup | Komentar di [`infra/uji-jadwal/handler.py`](../infra/uji-jadwal/handler.py) (commit 27 Nov): jawabannya tidak, karena policy `voc-cancel-cred`. Uji ulang dipasang di akun Aaron 2 Des 21.29 WIB, dibaca setelah sesi lab berikutnya. [Matriks §12](aws-capability-matrix.md#12-uji-ulang-di-akun-learner-lab-aaron--2-desember-2026) | **Klaim, uji ulang sedang berjalan** |
| Klien otomatis boleh GET API BI | 2 Des 2026 dari laptop, `curl` dengan User-Agent nama proyek apa adanya: status 200, `text/xml`, 7 baris 24 Nov–2 Des, identik dengan snapshot demo. Di hari yang sama dari **runner GitHub Actions**, di dalam container alur harian: 8 baris 23 Nov–2 Des, lolos validasi, 1 percobaan. [Run CI](https://github.com/timothyteguh1/AAI/actions/runs/46896766821) | Terbukti dari laptop, dari IP pusat data GitHub, dan **dari Lambda** (akun Aaron, 2 Des 14.29 UTC: status 200, 4 baris 17–21 Nov). [Matriks §12](aws-capability-matrix.md#12-uji-ulang-di-akun-learner-lab-aaron--2-desember-2026) |
| Glue Python Shell cocok dengan kode proyek | Dokumentasi AWS: Python 3.9, pandas 1.4.2 di profil analytics. Proyek memakai Python 3.11 dan pandas ≥2.2. [Kajian kelayakan](proposal-feasibility.md) | Dari dokumen, belum diuji di lab |
| Step Functions dengan `Catch`, SageMaker training job | Belum diuji. [Matriks §10](aws-capability-matrix.md#10-yang-masih-harus-diuji) | Belum ada |

## Yang harus diambil dari AWS sebelum memutuskan

Timothy, atau siapa pun yang memegang sesi lab, menempelkan hasil berikut ke matriks §9 dan §10:

1. **Daftar object `_uji-jadwal/` beserta jam tutup dan buka lab.** Sedang berjalan di akun Aaron. Satu object per jam selama lab tutup berarti Jalur A. Celah tepat di jam tutup berarti Jalur C. Kalau mungkin, sertakan metrik `InvocationAttemptCount` atau `TargetErrorCount` dari Scheduler di jam yang sama.
   ```bash
   aws s3 ls s3://fx-forecastops-132079191772/_uji-jadwal/ --profile learnerlab --region us-east-1
   ```
2. **Apakah resource uji jadwal sudah dihapus.** Untuk akun Timothy masih perlu dicek. Di akun Aaron dihapus setelah hasilnya terbaca. Kalau belum, hapus sekarang dengan perintah di [matriks §11](aws-capability-matrix.md#11-pembersihan-setelah-selesai). Jadwal tiap jam yang tertinggal memakan budget lab $50.
3. ✅ **Hasil GET API BI dari Lambda.** Selesai 2 Des di akun Aaron: berhasil. Pakai [`infra/uji-api-bi/handler.py`](../infra/uji-api-bi/handler.py) apa adanya. Catat status, tipe konten, dan jumlah baris. Kalau WAF menolak, jangan diakali dengan cookie, `Referer`, atau identitas browser.
4. **Satu Glue Python Shell job sepele**, baca S3 lalu tulis Parquet. Kalau ditolak atau paketnya tidak cocok, feature engineering pindah ke Lambda.

## Kalau Jalur C dipilih

Komentar di kode menyebut `voc-cancel-cred`. Kalau penyebabnya memang kredensial lab dicabut saat sesi tutup, pemicu eksternal saja tidak cukup. Pemicu dari luar tetap tidak bisa menjangkau resource lab yang sedang tertutup, jadi komputasi dan penyimpanan juga harus di luar lab.

| Komponen | Usulan | Alasan |
|---|---|---|
| Pemicu jadwal | GitHub Actions `schedule` setelah rilis JISDOR 15.15 WIB, plus `workflow_dispatch` untuk pemicu manual | Jadwal GitHub bisa tertunda atau terlewat, jadi setiap run mengambil ulang sejak tanggal valid terakhir |
| Pemicu kode | Workflow yang sama, dijalankan setelah CI lulus di branch utama | Sesuai dua pemicu di proposal §6 |
| Komputasi | Runner GitHub Actions menjalankan `python -m src.pipeline.harian` | Kode yang sama bisa dibungkus Lambda atau Docker untuk demo Learner Lab |
| Penyimpanan snapshot dan hasil | **Belum diputuskan.** Pilihan: artifact GitHub Actions yang diwariskan antar-run (retensi maksimal 90 hari), atau penyimpanan objek di luar lab | Data tidak boleh di-commit ke repo |

Dua batasan GitHub Actions perlu diingat. Pertama, `schedule` hanya jalan dari branch default (`master`), jadi workflow harian baru bisa diuji setelah di-merge. Kedua, akses API BI dari runner GitHub sudah terbukti sekali lewat `workflow_dispatch`, tetapi belum diuji berulang. Branch `aaron` tidak akan di-merge ke `master` (keputusan Aaron, 2 Desember 2026), jadi jadwal GitHub Actions dari branch ini tidak akan pernah menembak. Kalau Jalur C dipilih, pemicu jadwal harus dipasang dari `master` oleh anggota tim lain atau dari tempat lain, misalnya cron di mesin yang selalu menyala.

## Kalau Jalur A dipilih

Arsitektur proposal jalan apa adanya. Modul `src/pipeline/harian.py` dibungkus sebagai Lambda atau langkah Step Functions. Glue tetap menunggu uji nomor 4 di atas.

## Yang tidak berubah apa pun jalurnya

- Logika harian di `src/pipeline/harian.py`: ambil data BI, validasi, tambah snapshot, jalankan model, tulis JSON dashboard. Modul ini tidak bergantung pada pemicu.
- Tiga skenario ketahanan §6.1 diuji di modul yang sama: retry terbatas, respons invalid tidak menimpa data, dan kegagalan model tidak menimpa hasil dashboard sebelumnya.
- Bukti untuk progres 4 Desember: Scheduler → Lambda → S3 saat lab aktif ([matriks §8](aws-capability-matrix.md#8-hasil-uji-langsung)). Alur otomatis utuh (langkah 1.8) masih menunggu keputusan ini.

## Alur harian yang sudah jalan

[`src/pipeline/harian.py`](../src/pipeline/harian.py) sudah berjalan ujung ke ujung dari laptop, dipicu manual, pada 2 Desember 2026:

| | |
|---|---|
| Pengambilan | 1 percobaan, rentang 21 Nov–2 Des, 8 baris. Tujuh tanggal yang tumpang-tindih (23 Nov–1 Des) identik dengan snapshot |
| Observasi baru | 2 Desember 2026, Rp18.403 |
| Run model | `20261202T125045Z-67a37b5`, kode tanpa perubahan belum di-commit, 3.279 observasi, MAE validasi sama dengan [perbandingan resmi](hasil-perbandingan.md) |
| Run ulang hari yang sama | "tidak ada data baru", snapshot tidak berubah, model tidak dilatih ulang |
| Promosi | Run `20261202T130314Z-b77b90c` menjadi model aktif pertama di registry |
| Dashboard | Terbaca tanpa error dengan `JISDOR_HASIL=artifacts/jisdor-harian.json` |

Alur ini menulis ke snapshot terpisah, `data/curated/jisdor-harian.parquet`. Snapshot demo yang hash-nya tercatat di perbandingan resmi tidak pernah ditulis. Setiap run meninggalkan respons mentah di `data/raw/jisdor/` dan catatan status di `artifacts/status/`: tahap, jumlah percobaan, jumlah observasi baru, durasi, dan pesan galat.

Tiga skenario ketahanan §6.1 sudah diuji dengan tes lokal di [`tests/test_harian.py`](../tests/test_harian.py), belum di pipeline cloud:

| Skenario | Perilaku |
|---|---|
| (a) API gagal sementara | Timeout, gangguan jaringan, HTTP 429 dan 5xx dicoba sampai 3 kali, dengan jeda 2 lalu 4 detik di antaranya. HTTP 4xx lain dan sertifikat tidak valid tidak dicoba ulang |
| (b) Respons invalid | Ditolak, respons disimpan untuk diperiksa, snapshot tidak berubah. Kurs lama yang berubah, tanggal lama yang hilang atau baru muncul, dan respons kosong untuk rentang tersimpan juga ditolak |
| (c) Model gagal | JSON dashboard sebelumnya tetap. Data valid tetap tersimpan, dan run berikutnya melatih ulang walaupun tidak ada data baru |

Python di macOS memakai `/etc/ssl/cert.pem` yang belum memuat GlobalSign Root R46 milik bi.go.id, jadi pengambilan memakai bundel CA `certifi`. Verifikasi sertifikat tidak dimatikan.

```bash
uv run python -m src.pipeline.harian \
  --benih data/curated/jisdor-demo.parquet \
  --sumber 'Bank Indonesia (salinan reksadana-id s/d 1 Des 2026, wsKursBI sesudahnya)'
JISDOR_HASIL=artifacts/jisdor-harian.json uv run streamlit run dashboard/app.py
```

`--latih-prediksi` bernilai baku `semua` sejak keputusan 2 Desember di bawah. Pilihannya tercatat di setiap run. Opsi `tanpa-uji` juga sudah dicoba dengan ketiga model sungguhan (run `20261202T125412Z-c17ff1c`): model dilatih sampai 31 Desember 2025, dan prediksinya dari kurs 2 Desember adalah Rp18.403,00 untuk random walk dan ARIMA serta Rp18.408,66 untuk XGBoost. `--benih` hanya dipakai saat snapshot harian belum ada.

## Container alur harian

[`Dockerfile`](../Dockerfile) membungkus alur harian sesuai klausul Docker di proposal §6.1. Container ini berlaku untuk kedua jalur: dijalankan di runner atau mesin mana pun untuk Jalur C, atau menjadi cadangan bila training SageMaker tertahan di Jalur A.

- Image `python:3.11.16-slim` memasang dependensi dari `uv.lock` yang sama dengan laptop dan CI.
- Target `uji` menjalankan seluruh tes di dalam container. Target `harian` menjalankan `src.pipeline.harian` sebagai user non-root.
- Data dan artefak tidak masuk image. Keduanya dipasang sebagai volume.
- Commit kode diberikan lewat `KODE_COMMIT` karena image tidak memuat git.
- CI membangun dan menguji image di setiap push. Saat dipicu manual, CI juga menjalankan `--cek-sumber` untuk menguji akses API BI dari runner.

```bash
docker build --build-arg KODE_COMMIT=$(git rev-parse HEAD) -t fx-harian .
docker run --rm -v "$PWD/data:/app/data" -v "$PWD/artifacts:/app/artifacts" fx-harian
docker run --rm fx-harian --cek-sumber
```

Image dibangun dan diuji di CI, bukan di laptop, karena Docker belum terpasang di laptop Aaron. Run penuh di container dengan snapshot sungguhan belum dilakukan, karena snapshot tidak ada di runner.

## Model registry dan aturan promosi

[`src/pipeline/registry.py`](../src/pipeline/registry.py) mencatat setiap run harian sebagai kandidat di `artifacts/registry/kandidat/`. Dashboard hanya diperbarui saat kandidat dipromosikan, dan `aktif.json` menunjuk ke model aktif. Aturan ditetapkan 2 Desember 2026, sebelum registry dipakai. Kandidat dipromosikan bila semua aturan terpenuhi:

1. Tidak ada langkah validasi yang gagal, untuk semua model.
2. Jumlah observasi tidak lebih sedikit dari data model aktif.
3. MAE validasi tiap model paling banyak Rp1 lebih buruk dari model aktif.
4. Prediksi hari kerja berikutnya terhingga dan bergeser kurang dari 5% dari kurs terakhir.

Kandidat pertama, saat belum ada model aktif, cukup lolos aturan 1 dan 4. Kandidat yang ditolak tetap dicatat bersama alasannya, dan model aktif lama dipertahankan. Alur harian melatih ulang bila ada data baru, commit kode berubah, atau pilihan data latih berubah. Kandidat dengan kombinasi yang sama tidak dilatih ulang.

Periode validasi tetap 2024–2025, jadi MAE validasi tidak berubah dari hari ke hari selama kode sama. Aturan 3 terutama menangkap perubahan kode atau revisi data yang memperburuk model.

## Halaman operasional

[`dashboard/pages/operasional.py`](../dashboard/pages/operasional.py) memenuhi halaman operasional proposal §7. Halaman ini muncul sebagai menu kedua di sidebar dashboard, tanpa mengubah `dashboard/app.py`. Isinya:

- Run terakhir dan statusnya. Run yang gagal ditampilkan sebagai peringatan merah lengkap dengan tahap dan pesannya, kandidat yang ditolak sebagai peringatan kuning.
- Tanggal data terakhir dan kapan observasi baru terakhir masuk.
- Model aktif: tanggal data latihnya, run, dan waktu promosi.
- Hasil evaluasi model aktif: MAE, RMSE, MAPE, akurasi arah, jumlah tanggal dinilai, dan langkah gagal.
- Riwayat training: setiap kandidat dengan keputusan promosi, alasan penolakan, dan MAE per model.
- Riwayat 30 run terakhir: status, tahap, observasi baru, percobaan ambil, durasi, dan pesan galat.

Data dibaca oleh [`src/pipeline/operasional.py`](../src/pipeline/operasional.py) dari `artifacts/status/`, `artifacts/registry/`, dan `artifacts/runs/`. Lokasinya bisa diganti dengan `JISDOR_ARTEFAK`. Berkas catatan yang rusak dilewati dan jumlahnya ditampilkan. Tampilan sudah diperiksa dengan catatan run nyata 2 Desember di desktop dan mobile.

```bash
JISDOR_HASIL=artifacts/jisdor-harian.json uv run streamlit run dashboard/app.py
```

## Keputusan yang sudah diambil

**Model prediksi harian dilatih dengan semua data, termasuk periode uji Januari–September 2026.** Diputuskan Aaron, 2 Desember 2026. Perlu dikabarkan ke Timothy dan Vincent.

- Proposal §6 meminta setiap observasi baru yang valid memicu training. Opsi `tanpa-uji` membuat parameter model berhenti di akhir 2025, sehingga observasi baru tidak pernah melatih ulang model.
- Kunci data uji di `periode.py` tetap berlaku. Data uji tidak dipakai untuk evaluasi validasi maupun pemilihan parameter, dan konfigurasi ketiga model sudah dikunci dari validasi 2024–2025.
- Evaluasi akhir 1.9 tetap tidak bias, karena walk-forward hanya melihat data sebelum tiap tanggal target.
- Opsi `tanpa-uji` tetap tersedia untuk perbandingan.

## Keputusan tim yang masih terbuka

1. Jalur A atau C, setelah bukti nomor 1 dan 3 masuk.
2. Tempat penyimpanan snapshot dan hasil kalau Jalur C.
