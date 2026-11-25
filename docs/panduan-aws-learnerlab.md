# Panduan AWS Academy Learner Lab

Langkah ini diulang **setiap kali** memulai sesi lab baru, karena kredensial Learner Lab
kedaluwarsa begitu sesi berakhir.

---

## Bagian 1 — Nyalakan lab

1. Masuk ke **AWS Academy** → kelas **Learner Lab** → tombol **Start Lab**
2. Tunggu titik bulat di samping tulisan **AWS** berubah jadi **hijau**. Biasanya butuh
   beberapa puluh detik
3. Catat **sisa waktu** dan **sisa kredit** yang ditampilkan di halaman itu

> Sesi lab punya batas waktu. Kalau habis, resource yang sedang jalan bisa berhenti dan
> kredensial CLI-nya tidak berlaku lagi. Kalau mendekati habis, tekan **Start Lab** lagi untuk
> memperpanjang.

---

## Bagian 2 — Lihat-lihat console dulu

Klik tulisan **AWS** yang hijau tadi → console AWS terbuka di tab baru.

Yang perlu dilihat dan dicatat:

| # | Lihat di mana | Catat apa |
|---|---|---|
| 1 | Pojok kanan atas, di samping nama akun | **Nama region** (contoh: N. Virginia / us-east-1) |
| 2 | Klik dropdown region itu | Berapa region yang bisa dipilih? Semua, atau cuma satu? |
| 3 | Kotak pencarian atas, ketik nama layanan | Apakah layanan berikut bisa dibuka tanpa pesan error? |

Layanan yang perlu dicoba buka satu per satu — cukup **buka halamannya saja**, belum perlu
membuat apa pun:

- [ ] **S3**
- [ ] **Lambda**
- [ ] **IAM** → menu **Roles**
- [ ] **EventBridge** → menu **Schedules**
- [ ] **AWS Glue**
- [ ] **Step Functions**
- [ ] **SageMaker AI**
- [ ] **Athena**
- [ ] **CloudWatch**

Untuk tiap layanan, catat salah satu dari tiga hasil:

- **BISA** — halamannya terbuka normal
- **TERBUKA TAPI KOSONG** — halaman muncul tapi ada pesan semacam *not authorized* /
  *access denied* saat memuat daftar
- **TIDAK BISA** — layanan tidak ketemu atau langsung ditolak

---

## Bagian 3 — Ambil kredensial untuk terminal

1. Kembali ke halaman Learner Lab
2. Klik **AWS Details** (di dekat tombol Start Lab)
3. Di baris **AWS CLI**, klik **Show**
4. Muncul blok teks seperti ini:

   ```ini
   [default]
   aws_access_key_id=...
   aws_secret_access_key=...
   aws_session_token=...
   ```

5. **Copy seluruh blok itu**

> Jangan tempelkan isinya ke chat, pesan WhatsApp, atau file di dalam folder project.
> Tempelnya hanya ke `~/.aws/credentials`, yang berada di luar repo.

---

## Bagian 4 — Simpan kredensial

Buka file kredensial:

```bash
mkdir -p ~/.aws && open -e ~/.aws/credentials
```

Tempel blok tadi, lalu **ganti baris `[default]` menjadi `[learnerlab]`**:

```ini
[learnerlab]
aws_access_key_id=ASIA...
aws_secret_access_key=...
aws_session_token=...
```

Simpan dengan `Cmd+S`, tutup.

Kenapa diganti namanya: supaya kalau suatu saat kamu punya akun AWS pribadi, keduanya tidak
saling menimpa. Semua perintah di proyek ini memakai `--profile learnerlab` secara eksplisit,
jadi tidak akan pernah salah akun.

---

## Bagian 5 — Verifikasi

```bash
aws sts get-caller-identity --profile learnerlab
```

Kalau berhasil, keluar JSON berisi `UserId`, `Account`, dan `Arn`.

Kalau muncul `ExpiredToken`, berarti sesi lab sudah habis — ulangi dari Bagian 1.

---

## Pembaruan tiap sesi

Setiap kali **Start Lab** lagi, kredensialnya **baru**. Cukup ulangi Bagian 3 dan 4 —
timpa isi blok `[learnerlab]` yang lama.
