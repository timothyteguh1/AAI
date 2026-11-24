# Panduan GitHub Desktop — FX ForecastOps Indonesia

Dokumen ini dipakai dua kali:

- **Bagian 1** untuk Timothy — mengunggah project ke GitHub pertama kali
- **Bagian 2** untuk Vincent & Christopher — mengambil project dan mulai ikut kerja
- **Bagian 3** alur kerja harian bertiga

---

# BAGIAN 1 — Upload pertama kali (Timothy)

Project ini **sudah** berupa repository git di laptop (`git init` sudah dijalankan), tapi belum
pernah di-commit dan belum terhubung ke GitHub. Jadi kita tidak memulai dari nol — tinggal
memperkenalkannya ke GitHub Desktop.

## Langkah 1 — Pastikan GitHub Desktop sudah login

Buka **GitHub Desktop** → menu **GitHub Desktop** → **Settings** → tab **Accounts**.

Kalau belum login, klik **Sign in** dan masuk pakai akun GitHub-mu. Kalau belum punya akun
GitHub sama sekali, daftar dulu di github.com.

> Catatan: email yang tercatat di konfigurasi git laptop ini adalah `c14230133@john.petra.ac.id`.
> Email itu akan menempel di setiap commit dan ikut terlihat kalau repo dibuat publik. Kalau tidak
> nyaman, ganti sekarang sebelum commit pertama — jauh lebih repot mengubahnya nanti.

## Langkah 2 — Tambahkan project ke GitHub Desktop

Menu **File** → **Add Local Repository...**

Pilih folder:

```
/Users/macbook/Project/AAI
```

Klik **Add Repository**. GitHub Desktop akan mengenali bahwa folder ini sudah repo git.

## Langkah 3 — PERIKSA daftar file sebelum commit ⚠️

Di panel kiri, GitHub Desktop menampilkan semua file yang akan ikut ter-commit. **Baca daftarnya
satu per satu.** Yang boleh muncul hanya ini:

```
.gitignore
.python-version
README.md
pyproject.toml
requirements.txt
requirements-dev.txt
uv.lock
docs/TUGAS AKHIR-AAI.pdf
docs/env-report.txt
docs/panduan-github.md
```

**Kalau ada yang berikut muncul di daftar, JANGAN commit — bilang dulu:**

- apa pun yang mengandung kata `credentials`, `secret`, `token`, atau `.env`
- folder `.venv/` atau `data/`
- file `.parquet` atau `.csv`

Semua itu seharusnya sudah diblokir `.gitignore`, tapi memeriksa sendiri jauh lebih murah daripada
menghapus kredensial dari riwayat git. **Kredensial yang sudah pernah ter-push akan tetap ada di
riwayat walaupun dihapus di commit berikutnya** — satu-satunya jalan keluar yang benar adalah
mencabut kredensialnya.

## Langkah 4 — Commit pertama

Di kotak kiri bawah:

- **Summary:** `Setup awal: environment Python 3.11 dan struktur project`
- **Description:** boleh dikosongkan

Klik **Commit to master**.

## Langkah 5 — Publish ke GitHub

Klik tombol **Publish repository** di bagian atas. Akan muncul dialog:

| Kolom | Isi |
|---|---|
| **Name** | `fx-forecastops-id` |
| **Description** | `Prediksi USD/IDR harian dengan pipeline MLOps — TF4580` |
| **Keep this code private** | ✅ **centang** |

Soal private: centang dulu. Repo tugas kuliah lebih aman private sampai selesai — dan karena
proyek ini menyentuh kredensial AWS, kesalahan kecil jadi tidak langsung terekspos ke publik.
Nanti bisa diubah jadi publik kapan saja lewat Settings di web GitHub.

Klik **Publish repository**. Selesai — repo sudah ada di GitHub.

## Langkah 6 — Undang Vincent & Christopher

Di GitHub Desktop, klik **Repository** → **View on GitHub** (membuka browser).

Di halaman repo: **Settings** → **Collaborators** → **Add people**.

Masukkan username GitHub mereka, pilih role **Write** supaya mereka bisa push. Mereka akan
dapat email undangan yang harus diterima dulu.

---

# BAGIAN 2 — Untuk Vincent & Christopher

## Langkah 1 — Terima undangan

Cek email, klik link undangan, terima.

## Langkah 2 — Clone

Buka **GitHub Desktop** → **File** → **Clone Repository...** → tab **GitHub.com** → pilih
`fx-forecastops-id` → tentukan folder tujuan di laptop masing-masing → **Clone**.

## Langkah 3 — Pasang environment

Buka terminal di folder hasil clone. Ikuti [README.md](../README.md) bagian **Instalasi**.

Ringkasnya, kalau pakai `uv`:

```bash
uv sync
```

**Yang pakai macOS wajib jalankan ini juga**, kalau tidak XGBoost akan gagal di-import:

```bash
brew install libomp
```

## Langkah 4 — Pastikan jalan

```bash
uv run python -c "import pandas, xgboost, statsmodels, streamlit; print('OK')"
```

Kalau muncul `OK`, environment-mu sudah sama persis dengan yang lain.

---

# BAGIAN 3 — Alur kerja harian

## Sebelum mulai kerja

Buka GitHub Desktop, klik **Fetch origin** lalu **Pull origin**. Ini mengambil pekerjaan terbaru
teman-temanmu. **Selalu lakukan ini dulu** — lupa pull adalah penyebab nomor satu conflict.

## Setelah selesai mengerjakan sesuatu

1. Lihat daftar perubahan di panel kiri, periksa tidak ada yang aneh
2. Tulis **Summary** yang jelas (lihat panduan di bawah)
3. **Commit to master**
4. Klik **Push origin**

## Menulis pesan commit

Tulis apa yang berubah, bukan "update" atau "fix".

| Buruk | Baik |
|---|---|
| `update` | `Tambah parser response JISDOR dari wsKursBI` |
| `fix bug` | `Perbaiki penanganan tanggal akhir pekan di ingestion` |
| `progress` | `Tambah fitur rolling volatility 5 dan 20 hari` |

Alasannya praktis: saat demo nanti, riwayat commit adalah bukti kontribusi tiap anggota. Proposal
bagian 8 menyatakan setiap anggota harus bisa mempertanggungjawabkan kontribusinya — riwayat
commit yang rapi membuat itu gampang dibuktikan.

## Pembagian kerja

Proposal bagian 8 membagi tanggung jawab jadi tiga:

| Bidang | Folder utama |
|---|---|
| Data engineering & kualitas data | `src/ingestion/`, `src/features/` |
| Pemodelan & evaluasi | `src/models/`, `src/evaluation/` |
| MLOps, deployment & monitoring | `infra/`, `.github/workflows/`, `dashboard/` |

Selama tiap orang bekerja di foldernya sendiri, conflict jarang terjadi walau semua commit ke
branch yang sama. Kalau nanti mulai sering bentrok, baru kita pindah ke sistem branch per fitur.

## Kalau kena conflict

Jangan panik dan jangan asal pilih. Conflict artinya dua orang mengubah baris yang sama. GitHub
Desktop akan menandai filenya — buka, cari tanda `<<<<<<<` dan `>>>>>>>`, lalu putuskan bersama
yang bersangkutan versi mana yang benar. Kalau ragu, tanya dulu sebelum menyimpan.

---

## Yang tidak boleh masuk repo

| Jangan | Kenapa |
|---|---|
| Kredensial AWS Learner Lab | Rahasia, dan tokennya berganti tiap sesi — percuma disimpan |
| Folder `data/` | Besar, dan bisa diambil ulang dari API kapan saja |
| Folder `.venv/` | Ratusan MB, tiap orang punya sendiri |
| File model (`.pkl`, `.json` hasil training) | Artefak, bukan kode sumber |

Semua sudah diblokir di `.gitignore`.
