# Matriks Kapabilitas AWS Academy Learner Lab

**Sumber:** README resmi Learner Lab, *Instructions last updated: 2025-06-24*
**Diperiksa:** 25 November 2026
**Akun:** budget **$50**, terpakai **$0.90** saat pemeriksaan

Dokumen ini menjawab langkah **0.B** di rencana Tahap 0.

> **Dua tingkat keyakinan dipakai di sini:**
> **[DOK]** = dinyatakan hitam di atas putih oleh README resmi
> **[UJI]** = belum pasti, harus dibuktikan sendiri dengan percobaan

---

## 1. Region

**[DOK]** Akses dibatasi ke **`us-east-1`** dan **`us-west-2`**. Region lain akan menampilkan
pesan error.

**Keputusan:** pakai **`us-east-1`** untuk semua resource. Alasannya bukan selera — key pair
`vockey` bawaan hanya tersedia di `us-east-1`, dan contoh-contoh di README memakai region itu.
Resource yang tersebar di dua region hanya menyulitkan tanpa manfaat.

---

## 2. IAM — penentu bentuk semua kode deployment

**[DOK]** Kutipan langsung README:

> *"Extremely limited access. You cannot create users or groups. You cannot create roles,
> except that you can create service-linked roles."*

Sudah disediakan role bernama **`LabRole`**, yang README gambarkan sebagai punya izin
*"very similar to the permissions you have as a user in the console."*

**Konsekuensi untuk proyek ini:** setiap resource yang butuh role — Lambda, Glue job,
Step Functions state machine, SageMaker training job — **wajib menunjuk ke `LabRole`**.
Kita tidak akan pernah menulis kode yang membuat role baru.

ARN-nya nanti berbentuk `arn:aws:iam::<ACCOUNT_ID>:role/LabRole`.

---

## 3. Status layanan yang dipakai proposal

| Layanan | Status | Batasan yang relevan | Dampak ke kita |
|---|---|---|---|
| **S3** | **[DOK] Bisa** | Bisa pakai LabRole | Aman — penyimpanan raw + Parquet |
| **Lambda** | **[DOK] Bisa** | Maks **10** eksekusi bersamaan | Aman — kita hanya 1× per hari kerja |
| **EventBridge** | **[DOK] Bisa** | Bisa pakai LabRole | Perlu **[UJI]**, lihat bagian 4 |
| **Step Functions** | **[DOK] Bisa** | **Tidak ada batasan tercantum sama sekali** | Aman — orkestrasi + execution history |
| **Glue** | **[DOK] Bisa** | Worker type: G.1X / Standard · maks 10 worker · konkurensi 1 | Perlu **[UJI]**, lihat bagian 5 |
| **SageMaker** | **[DOK] Bisa** | Instance terbatas: `ml.t3.medium`, `ml.t3.large`, `ml.t3.xlarge`, `ml.m5.large`, `ml.m5.xlarge`, `ml.c5.large`, `ml.c5.xlarge` · maks 2 notebook · maks 2 app | Aman — model kita kecil, `ml.t3.medium` lebih dari cukup |
| **Athena** | **[DOK] Bisa** | Bisa pakai LabRole | Aman — perlu set lokasi hasil query di S3 |
| **CloudWatch** | **[DOK] Bisa** | Tidak ada batasan tercantum | Aman — log & metrik |
| **IAM** | **[DOK] Sangat terbatas** | Tidak bisa buat role | Wajib `LabRole` di mana-mana |

**Kesimpulan sementara: Jalur A (full AWS sesuai proposal) layak secara dokumen.**
Tidak ada satu pun layanan di arsitektur bagian 6 proposal yang dilarang.

---

## 4. [UJI] Apakah jadwal tetap menembak saat sesi lab tutup?

Ini pertanyaan paling menentukan di seluruh proyek, dan **README tidak menjawabnya secara
langsung.** Yang bisa kita simpulkan dari dokumen:

**Yang mendukung "tetap jalan":**

- *"This environment is long-lived... any data and resources that you created in the AWS
  account will be retained."*
- README **sangat teliti** menyebut apa saja yang berhenti saat sesi berakhir: EC2 di-stop lalu
  di-start lagi, SageMaker notebook di-stop dan tidak di-start lagi, EMR cluster rusak total,
  RDS mungkin tidak ikut di-stop. **EventBridge dan Lambda tidak disebut sama sekali** di
  daftar itu — padahal penulisnya jelas berusaha lengkap
- Lambda dan EventBridge tidak punya konsep "sesi". Yang berakhir saat timer habis adalah
  kredensial *kita*, bukan kemampuan AWS menjalankan resource serverless

**Yang belum pasti:** semua di atas tetap **penalaran**, bukan bukti. Resource yang "retained"
artinya tidak dihapus — belum tentu aktif menembak.

**Cara membuktikan:** pasang satu EventBridge schedule `rate(1 hour)` ke Lambda sepele yang
hanya menulis log. Biarkan semalaman dengan sesi lab tertutup. Besok cek CloudWatch Logs —
kalau ada entri bertimestamp pada jam-jam saat lab tutup, pertanyaan ini terjawab permanen.

Biayanya mendekati nol dan jawabannya menentukan Jalur A atau C. Harus dipasang **hari ini**.

---

## 5. [UJI] Apakah Glue Python Shell diizinkan?

Proposal bagian 6 secara spesifik menyebut **Glue Python Shell**. Tapi README menulis
batasannya begini:

> *"Allowed Worker type: G.1X, Standard"*

`G.1X` dan `Standard` adalah tipe worker untuk job **Spark**. Job **Python Shell** tidak memakai
"worker type" sama sekali — satuannya DPU (0.0625 atau 1 DPU). Jadi kalimat itu bisa dibaca dua
cara: (a) batasan ini hanya berlaku untuk job Spark dan Python Shell bebas, atau (b) hanya dua
tipe itu yang boleh, sehingga Python Shell ditolak.

**Cara membuktikan:** buat satu Glue Python Shell job sepele yang membaca file dari S3 dan
menulis Parquet. Kalau ditolak, feature engineering pindah ke Lambda — ini tetap masuk akal
karena data kita kecil (±3.300 baris, satu kolom angka) dan sama sekali tidak butuh Spark.

---

## 6. ⚠️ Risiko budget — lebih serius dari dugaan awal

**[DOK]** Kutipan README:

> *"If you exceed your lab budget your lab account will be disabled and all progress and
> resources will be lost."*

Ini bukan sekadar "pipeline berhenti". **Akun dinonaktifkan dan semua isinya hilang** — kode
infrastruktur, data di S3, model terlatih, bukti execution history. Semua.

Diperparah satu hal: **[DOK]** data budget berasal dari AWS Budgets yang baru diperbarui tiap
**8–12 jam**. Jadi angka di layar selalu tertinggal dari kenyataan, dan kita bisa menembus batas
tanpa sadar.

**Aturan yang kita pegang:**

| Aturan | Alasan |
|---|---|
| **Jangan pernah** membuat SageMaker Studio domain, notebook instance, atau Canvas app | Ini resource yang menyala terus-menerus dan paling cepat menghabiskan budget. Proposal kita tidak membutuhkannya |
| Training **hanya** lewat training job batch | Job mati sendiri setelah selesai. Sudah sesuai proposal bagian 6.1: tanpa endpoint yang selalu aktif |
| Tidak ada EC2, RDS, NAT Gateway, EMR | Tidak ada di arsitektur, dan ini jenis resource yang menagih per jam |
| Pakai instance terkecil: `ml.t3.medium` | Data kita ±3.300 baris. Instance lebih besar tidak mempercepat apa pun |
| Cek sisa budget **tiap kali** Start Lab | Angkanya tertinggal 8–12 jam, jadi harus dipantau rutin |
| Backup ke GitHub, jangan hanya di S3 | Kalau akun hilang, kode dan hasil evaluasi harus tetap ada |

Aturan terakhir itu yang paling penting. Selama kode infrastruktur, skrip training, dan hasil
evaluasi tersimpan di repo, kehilangan akun AWS jadi musibah yang bisa dipulihkan — bukan
kiamat yang membatalkan tugas akhir.

---

## 7. Hasil dibanding dugaan awal

| Dugaan sebelum baca dokumen | Kenyataan | Nilai |
|---|---|---|
| Region terkunci us-east-1 saja | us-east-1 **dan** us-west-2 | ❌ Salah |
| Tidak bisa buat IAM role, ada `LabRole` | Persis begitu | ✅ Benar |
| S3 bisa penuh | Benar | ✅ |
| Lambda bisa, pakai LabRole | Benar, plus batas 10 konkuren | ✅ |
| CloudWatch bisa | Benar | ✅ |
| EventBridge — tidak yakin | Diizinkan | ✅ Ternyata aman |
| Step Functions — tidak yakin | Diizinkan, tanpa batasan sama sekali | ✅ Ternyata aman |
| **Glue paling dicurigai bermasalah** | Diizinkan; hanya Python Shell yang masih ambigu | ❌ Terlalu pesimis |
| SageMaker terbatas instance-nya | Benar, daftarnya eksplisit | ✅ Benar |
| Athena bisa | Benar | ✅ |

Dua dugaan meleset, dan keduanya meleset ke arah **lebih baik** dari perkiraan. Yang tidak
terduga justru datang dari arah lain: beratnya konsekuensi melebihi budget.

---

## 8. Hasil uji langsung

Diuji **25 November 2026** dari laptop, profile `learnerlab`.

| # | Uji | Hasil | Bukti |
|---|---|---|---|
| 1 | Kredensial & identitas | ✅ **BISA** | `arn:aws:sts::132079191772:assumed-role/voclabs/user5424975=...` — benar assumed-role, bukan user IAM |
| 2 | `LabRole` ada | ✅ **ADA** | `arn:aws:iam::132079191772:role/LabRole`, dibuat 2026-10-28 |
| 3 | S3 buat bucket | ✅ **BISA** | Bucket proyek: `fx-forecastops-132079191772` |
| 4 | S3 tulis / baca / hapus | ✅ **BISA** | Upload 38 B, download kembali, isi identik, lalu terhapus |
| 5 | Lambda dibuat dengan `LabRole` | ✅ **BISA** | Fungsi `uji-jadwal`, runtime `python3.11`, invoke manual balas `200` |
| 6 | Lambda menulis ke S3 pakai `LabRole` | ✅ **BISA** | Object tertulis tanpa perlu kebijakan izin tambahan |
| 7 | EventBridge Scheduler membuat jadwal | ✅ **BISA** | `uji-jadwal-tiap-jam`, `rate(1 hour)`, status `ENABLED` |
| 8 | Scheduler benar-benar menembak Lambda | ✅ **BISA** | Object `20261125T121017Z.json` berisi `"sumber": "eventbridge-scheduler"` — bukan hasil invoke manual |
| 9 | `LabRole` dipakai sebagai role scheduler | ✅ **BISA** | Tidak perlu membuat role baru, sesuai batasan IAM Learner Lab |

### Nilai tetap yang dipakai di seluruh proyek

| Nama | Nilai |
|---|---|
| Account ID | `132079191772` |
| Region | `us-east-1` |
| Profile AWS CLI | `learnerlab` |
| Role untuk semua resource | `arn:aws:iam::132079191772:role/LabRole` |
| Bucket proyek | `fx-forecastops-132079191772` |

> Bucket lain yang sudah ada di akun (`a2i-230133`, `a2i-c14230133`, dibuat Oktober 2026)
> berasal dari tugas lain dan **tidak boleh disentuh**.

## 9. Uji ketahanan lintas sesi — SEDANG BERJALAN

**Dipasang:** 25 November 2026, 19.10 WIB
**Dibaca:** pagi 26 November 2026

| Komponen | Nilai |
|---|---|
| Lambda | `uji-jadwal` |
| Schedule | `uji-jadwal-tiap-jam`, `rate(1 hour)` |
| Bukti | `s3://fx-forecastops-132079191772/_uji-jadwal/` |
| Kode | `infra/uji-jadwal/` |

**Yang sudah terbukti:** saat sesi lab **aktif**, scheduler menembak Lambda dengan benar.

**Yang masih ditunggu:** apakah tembakan tetap terjadi pada jam-jam ketika sesi lab **tutup**.

**Cara membaca hasilnya besok:** daftar isi prefiks `_uji-jadwal/` di S3. Nama tiap object
adalah timestamp UTC saat Lambda dipanggil. Kalau ada object bertimestamp pada jam-jam saat
lab tertutup, jadwal selamat lintas sesi.

| Hasil | Artinya | Tindakan |
|---|---|---|
| Ada object tiap jam semalaman | Penjadwalan selamat | **Jalur A** — lanjut sesuai proposal |
| Object berhenti saat lab ditutup | Penjadwalan ikut mati | **Jalur C** — pemicu harian pindah ke luar Learner Lab, didokumentasikan terbuka |

---

## 10. Yang masih harus diuji

| # | Uji | Kenapa | Prioritas |
|---|---|---|---|
| 10 | Glue Python Shell job sepele | Menentukan tempat feature engineering | Menyusul |
| 11 | Step Functions dengan cabang `Catch` | Bukti robustness proposal 6.1 | Menyusul |
| 12 | SageMaker training job `ml.t3.medium` | Tempat training ARIMA & XGBoost | Menyusul |
| 13 | Panggil API Bank Indonesia **dari Lambda** | Diminta eksplisit proposal 3.1 | ✅ **Terbukti** 2 Des 2026, lihat §12 |

---

## 11. Pembersihan setelah selesai

Setelah pertanyaan bagian 9 terjawab, hapus resource uji ini — jangan ditinggalkan menembak
tiap jam sepanjang proyek tanpa guna:

```bash
aws scheduler delete-schedule --name uji-jadwal-tiap-jam --profile learnerlab --region us-east-1
aws lambda delete-function --function-name uji-jadwal --profile learnerlab --region us-east-1
aws s3 rm s3://fx-forecastops-<ACCOUNT_ID>/_uji-jadwal/ --recursive --profile learnerlab --region us-east-1
```

---

## 12. Uji ulang di akun Learner Lab Aaron — 2 Desember 2026

Bukti §8–§9 ada di akun Timothy (`132079191772`). Akun Aaron (`489202716529`) adalah akun terpisah, jadi uji yang menentukan 2.0 diulang di sana. Skrip [`infra/uji-jadwal/pasang.sh`](../infra/uji-jadwal/pasang.sh) dan [`infra/uji-api-bi/jalankan.sh`](../infra/uji-api-bi/jalankan.sh) membaca ID akun dari kredensial aktif, jadi bisa dipakai di akun anggota mana pun.

| # | Uji | Hasil | Bukti |
|---|---|---|---|
| 1 | Identitas dan `LabRole` | ✅ | `arn:aws:iam::489202716529:role/LabRole` |
| 2 | SageMaker training job pernah jalan di akun ini | ✅ | Dua job `sagemaker-xgboost-2026-10-28-*` dari tugas lain, bukan dari proyek ini |
| 3 | Bucket proyek | ✅ | `fx-forecastops-489202716529` |
| 4 | Lambda `uji-jadwal` → S3, invoke manual | ✅ | Object `_uji-jadwal/20261202T142928Z.json`, `"sumber": "manual-aaron"` |
| 5 | **GET API BI dari Lambda** | ✅ **Terbukti** | 14.29 UTC: status 200, `text/xml`, 3.296 byte, 4 baris untuk 17–21 Nov, sama dengan uji browser. User-Agent nama proyek apa adanya. Lambda langsung dihapus |

Resource yang sudah ada sebelumnya dan **tidak boleh disentuh**: bucket `a2i-240137`, lima Lambda bawaan lab (`RedshiftOverwatch`, `MainMonitoringFunction`, `ModLabRole`, `RoleCreationFunction`, `RedshiftEventSubscription`), dan dua training job SageMaker 28 Oktober.

### Uji lintas sesi — SEDANG BERJALAN

| Komponen | Nilai |
|---|---|
| Schedule | `uji-jadwal-tiap-jam`, `rate(1 hour)`, dibuat 2 Des 2026 14.29 UTC (21.29 WIB) |
| Tembakan otomatis pertama | 14.30 UTC (21.30 WIB), kurang dari satu menit setelah jadwal dibuat. Object `20261202T143002Z.json` berisi `"sumber": "eventbridge-scheduler"` |
| Sesi lab berakhir | Sekitar 18.18 UTC (01.18 WIB, 3 Des), saat timer 4 jam habis |
| Bukti | `s3://fx-forecastops-489202716529/_uji-jadwal/` |

Cara membaca setelah Start Lab berikutnya:

```bash
aws s3 ls s3://fx-forecastops-489202716529/_uji-jadwal/ --profile learnerlab --region us-east-1
```

Object `sumber: eventbridge-scheduler` bertimestamp sesudah sesi berakhir berarti jadwal selamat lintas sesi (Jalur A). Deretan yang berhenti tepat saat sesi berakhir berarti Jalur C. Setelah terbaca, hapus schedule dan Lambda dengan perintah §11.
