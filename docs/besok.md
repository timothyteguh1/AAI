# Yang dikerjakan besok — 26 November 2026

Dibuat malam 25 November. Dua pertanyaan di bawah menentukan bentuk arsitektur, dan
keduanya tidak bisa dijawab tanpa sesi lab menyala.

---

## Langkah pembuka (Timothy)

1. AWS Academy → **Start Lab**, tunggu titik hijau
2. **AWS Details** → **AWS CLI** → **Show** → salin bloknya
3. Tempel ke `~/.aws/credentials`, ganti `[default]` jadi `[learnerlab]`, simpan
4. Bilang "sudah" — tidak perlu kirim isinya

---

## ① Apakah jadwal selamat lintas sesi lab? — PALING PENTING

**Terpasang:** 25 November 19.10 WIB · **Lab ditutup:** malam 25 November

```bash
aws s3 ls s3://fx-forecastops-132079191772/_uji-jadwal/ --profile learnerlab --region us-east-1
```

Nama tiap file adalah waktu UTC saat Lambda dipanggil. Yang dicari: adakah file
bertimestamp pada jam-jam ketika lab tertutup.

| Hasil | Artinya |
|---|---|
| File muncul tiap jam semalaman | **Jalur A** — arsitektur proposal jalan apa adanya |
| File berhenti saat lab ditutup | **Jalur C** — pemicu harian pindah ke luar Learner Lab, didokumentasikan terbuka |

Setelah terbaca, **hapus resource ujinya** (perintah ada di `aws-capability-matrix.md`
bagian 11) supaya tidak menembak tiap jam sepanjang proyek.

---

## ② Apakah Lambda bisa memanggil API Bank Indonesia?

Diminta eksplisit oleh proposal bagian 3.1. Dari browser sudah terbukti bisa; dari klien
otomatis belum.

Uji dengan **GET biasa** ke antarmuka yang memang disediakan layanan:

```
https://www.bi.go.id/biwebservice/wskursbi.asmx/getSubKursJisdor3?mts=USD&startDate=...&endDate=...
```

**Batasan yang dipegang:** kalau WAF Bank Indonesia menolak, kita **tidak** mengakalinya
dengan memalsukan cookie, `Referer`, atau identitas browser. Pilihan yang sah hanya tiga:
pakai antarmuka yang memang dibuka, pakai jalur unduhan resmi, atau minta izin.

| Hasil | Artinya |
|---|---|
| Lambda dapat data | Ingestion otomatis jalan, proposal bagian 3.1 terpenuhi |
| Lambda ditolak | Ingestion otomatis tidak bisa dari sumber ini — bahas dengan dosen |

---

## ③ Sisa audit AWS

Tiga layanan di arsitektur proposal yang belum pernah benar-benar dijalankan:

| Layanan | Yang diuji | Kalau gagal |
|---|---|---|
| **Glue Python Shell** | Job sepele: baca S3, tulis Parquet | Feature engineering pindah ke Lambda — data kita kecil, tidak butuh Spark |
| **Step Functions** | State machine dengan cabang `Catch` | Ini bukti robustness proposal 6.1, harus dicari jalan lain |
| **SageMaker training job** | Satu job `ml.t3.medium` | Training pindah ke Docker, sesuai klausul proposal 6.1 |

> Dokumen resmi Learner Lab menyatakan ketiganya diizinkan. Yang belum pasti hanya apakah
> **Glue Python Shell** termasuk — batasan tertulisnya menyebut worker type `G.1X` dan
> `Standard`, dan itu istilah untuk job Spark, bukan Python Shell.

---

## ④ Yang bisa jalan tanpa menunggu AWS

Data sudah ada di `data/curated/jisdor.parquet`, jadi bagian pemodelan tidak terhalang:

- Feature engineering: lag return, rata-rata bergerak, volatilitas bergulir, momentum, hari dalam minggu
- Baseline random walk
- ARIMA pada log JISDOR
- XGBoost pada log return
- Kerangka walk-forward validation

---

## Keputusan yang masih menunggu tim

1. **Periode uji** — tetap Jan–Sep 2026 sesuai proposal, atau diperpanjang sampai Nov 2026? Ada 40 hari kerja yang menganggur. Alasan kedua pilihan ada di `data-profile.md`
2. **Pembagian kerja** — siapa pegang data engineering, pemodelan, dan MLOps (proposal bagian 8)
3. **Nama branch** — `master` atau diganti `main`

---

## Pengingat

Semua keputusan desain tetap mengacu ke proposal. Kalau ada yang terpaksa menyimpang —
misalnya Jalur B atau C — proposal bagian 6.1 mengizinkannya dengan satu syarat:
*"perubahan tersebut akan didokumentasikan secara terbuka."* Jadi setiap penyimpangan
ditulis, bukan didiamkan.

**Tenggat progress: 4 Desember 2026 — tinggal 9 hari.**
