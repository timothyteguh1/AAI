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
| Scheduler tetap memanggil Lambda saat lab tutup | Komentar di [`infra/uji-jadwal/handler.py`](../infra/uji-jadwal/handler.py) (commit 27 Nov): jawabannya tidak, karena policy `voc-cancel-cred`. Matriks §9 masih berstatus "sedang berjalan" | **Klaim, belum ada bukti tercatat** |
| Klien otomatis boleh GET API BI | 2 Des 2026 dari laptop, `curl` dengan User-Agent nama proyek apa adanya: status 200, `text/xml`, 7 baris 24 Nov–2 Des. Enam baris yang tumpang-tindih identik dengan snapshot demo | Terbukti **dari laptop saja**. Lambda dan runner CI belum, karena WAF bisa memperlakukan IP pusat data berbeda |
| Glue Python Shell cocok dengan kode proyek | Dokumentasi AWS: Python 3.9, pandas 1.4.2 di profil analytics. Proyek memakai Python 3.11 dan pandas ≥2.2. [Kajian kelayakan](proposal-feasibility.md) | Dari dokumen, belum diuji di lab |
| Step Functions dengan `Catch`, SageMaker training job | Belum diuji. [Matriks §10](aws-capability-matrix.md#10-yang-masih-harus-diuji) | Belum ada |

## Yang harus diambil dari AWS sebelum memutuskan

Timothy, atau siapa pun yang memegang sesi lab, menempelkan hasil berikut ke matriks §9 dan §10:

1. **Daftar object `_uji-jadwal/` beserta jam tutup dan buka lab.** Satu object per jam selama lab tutup berarti Jalur A. Celah tepat di jam tutup berarti Jalur C. Kalau mungkin, sertakan metrik `InvocationAttemptCount` atau `TargetErrorCount` dari Scheduler di jam yang sama.
   ```bash
   aws s3 ls s3://fx-forecastops-132079191772/_uji-jadwal/ --profile learnerlab --region us-east-1
   ```
2. **Apakah resource uji jadwal sudah dihapus.** Kalau belum, hapus sekarang dengan perintah di [matriks §11](aws-capability-matrix.md#11-pembersihan-setelah-selesai). Jadwal tiap jam yang tertinggal memakan budget lab $50.
3. **Hasil GET API BI dari Lambda.** Pakai [`infra/uji-api-bi/handler.py`](../infra/uji-api-bi/handler.py) apa adanya. Catat status, tipe konten, dan jumlah baris. Kalau WAF menolak, jangan diakali dengan cookie, `Referer`, atau identitas browser.
4. **Satu Glue Python Shell job sepele**, baca S3 lalu tulis Parquet. Kalau ditolak atau paketnya tidak cocok, feature engineering pindah ke Lambda.

## Kalau Jalur C dipilih

Komentar di kode menyebut `voc-cancel-cred`. Kalau penyebabnya memang kredensial lab dicabut saat sesi tutup, pemicu eksternal saja tidak cukup. Pemicu dari luar tetap tidak bisa menjangkau resource lab yang sedang tertutup, jadi komputasi dan penyimpanan juga harus di luar lab.

| Komponen | Usulan | Alasan |
|---|---|---|
| Pemicu jadwal | GitHub Actions `schedule` setelah rilis JISDOR 15.15 WIB, plus `workflow_dispatch` untuk pemicu manual | Jadwal GitHub bisa tertunda atau terlewat, jadi setiap run mengambil ulang sejak tanggal valid terakhir |
| Pemicu kode | Workflow yang sama, dijalankan setelah CI lulus di branch utama | Sesuai dua pemicu di proposal §6 |
| Komputasi | Runner GitHub Actions menjalankan `python -m src.pipeline.harian` | Kode yang sama bisa dibungkus Lambda atau Docker untuk demo Learner Lab |
| Penyimpanan snapshot dan hasil | **Belum diputuskan.** Pilihan: artifact GitHub Actions yang diwariskan antar-run (retensi maksimal 90 hari), atau penyimpanan objek di luar lab | Data tidak boleh di-commit ke repo |

Dua batasan GitHub Actions perlu diingat. Pertama, `schedule` hanya jalan dari branch default (`master`), jadi workflow harian baru bisa diuji setelah di-merge. Kedua, akses API BI dari runner GitHub belum terbukti, sehingga uji pertama sebaiknya lewat `workflow_dispatch`.

## Kalau Jalur A dipilih

Arsitektur proposal jalan apa adanya. Modul `src/pipeline/harian.py` dibungkus sebagai Lambda atau langkah Step Functions. Glue tetap menunggu uji nomor 4 di atas.

## Yang tidak berubah apa pun jalurnya

- Logika harian di `src/pipeline/harian.py`: ambil data BI, validasi, tambah snapshot, jalankan model, tulis JSON dashboard. Modul ini tidak bergantung pada pemicu.
- Tiga skenario ketahanan §6.1 diuji di modul yang sama: retry terbatas, respons invalid tidak menimpa data, dan kegagalan model tidak menimpa hasil dashboard sebelumnya.
- Bukti untuk progres 4 Desember: Scheduler → Lambda → S3 saat lab aktif ([matriks §8](aws-capability-matrix.md#8-hasil-uji-langsung)). Alur otomatis utuh (langkah 1.8) masih menunggu keputusan ini.

## Keputusan tim yang masih terbuka

1. Jalur A atau C, setelah bukti nomor 1 dan 3 masuk.
2. Tempat penyimpanan snapshot dan hasil kalau Jalur C.
3. Apakah model untuk prediksi harian boleh dilatih dengan data periode uji Januari–September 2026. [Perbandingan](hasil-perbandingan.md#prediksi-hari-kerja-berikutnya)
