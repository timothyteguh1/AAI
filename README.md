# FX ForecastOps Indonesia

Prediksi kurs USD/IDR (JISDOR) satu hari kerja ke depan dengan pipeline MLOps otomatis.

Proyek mata kuliah **TF4580 Applied Artificial Intelligence**.

| Anggota | NRP |
|---|---|
| Vincent Tanujaya | C14230159 |
| Timothy Teguh | C14230133 |
| Christopher Aaron | C14240137 |

Proposal lengkap: [`docs/TUGAS AKHIR-AAI.pdf`](docs/TUGAS%20AKHIR-AAI.pdf)

---

## Ringkasan

Sistem mengambil data JISDOR dari web service Bank Indonesia setiap hari kerja, melatih ulang
model, mengevaluasinya, lalu menyajikan hasilnya di dashboard. Tiga pendekatan dibandingkan pada
tanggal pengujian yang sama:

| Model | Peran |
|---|---|
| Random walk | Baseline — prediksi besok = kurs terakhir |
| ARIMA | Pendekatan statistik deret waktu, pada log JISDOR |
| XGBoost | Gradient boosting pada log return, dari fitur lag/rolling/momentum |

Metrik: **MAE**, **RMSE**, dan **directional accuracy**, dievaluasi dengan *walk-forward validation*.

Sistem ini **tidak** memberikan rekomendasi transaksi.

---

## Prasyarat

| Kebutuhan | Versi | Catatan |
|---|---|---|
| Python | **3.11** | Dipilih agar cocok dengan runtime AWS Lambda & Glue Python Shell |
| Git | mana saja | |
| AWS CLI | v2 | Hanya untuk yang mengerjakan bagian AWS |

> **Khusus pengguna macOS:** XGBoost butuh OpenMP runtime yang tidak ada bawaan di macOS.
> Tanpa ini, `import xgboost` akan gagal dengan error `libomp.dylib not found`.
> ```bash
> brew install libomp
> ```
> Pengguna Windows dan Linux tidak perlu langkah ini.

---

## Instalasi

### Cara A — dengan `uv` (disarankan)

`uv` memasang Python 3.11 sendiri, jadi kamu tidak perlu repot mengatur versi Python di sistem.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Lalu di folder project:

```bash
uv sync
```

Selesai. Semua paket terpasang dengan versi yang **persis sama** untuk semua anggota tim, karena
terkunci di `uv.lock`.

Menjalankan sesuatu:

```bash
uv run python src/example.py
```

### Cara B — dengan `pip` biasa

Kalau tidak mau pakai `uv`, pastikan kamu sudah punya Python 3.11, lalu:

```bash
python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt -r requirements-dev.txt
```

Di Windows, aktivasinya:

```bash
python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt -r requirements-dev.txt
```

> `requirements.txt` dihasilkan otomatis dari `uv.lock`, jadi versinya identik dengan Cara A.
> **Jangan diedit manual** — kalau perlu menambah paket, ubah `pyproject.toml` lalu jalankan:
> ```bash
> uv add <nama-paket> && uv export --no-hashes --no-dev --no-emit-project -o requirements.txt
> ```

### Verifikasi

```bash
uv run python -c "import pandas, xgboost, statsmodels, streamlit; print('OK')"
```

Laporan environment yang sudah terverifikasi ada di [`docs/env-report.txt`](docs/env-report.txt).

---

## Kredensial AWS — PENTING

Kredensial AWS Academy Learner Lab **tidak boleh masuk ke repo ini**. Token-nya berganti setiap
sesi lab, jadi menyimpannya di repo pun percuma selain berbahaya.

Simpan di `~/.aws/credentials` (di luar folder project) dengan nama profile `learnerlab`:

```ini
[learnerlab]
aws_access_key_id = ...
aws_secret_access_key = ...
aws_session_token = ...
```

Ambil isinya dari **AWS Academy → Learner Lab → AWS Details → AWS CLI → Show** setiap kali
memulai sesi baru.

`.gitignore` sudah memblokir `credentials`, `.env`, dan `*.pem`, tapi tetap periksa sendiri
sebelum commit. Kredensial yang pernah ter-push tetap tercatat di riwayat git walau sudah dihapus
di commit berikutnya.

---

## Struktur folder

```
src/ingestion/     pengambilan data dari web service Bank Indonesia
src/features/      feature engineering (lag, rolling, momentum, day-of-week)
src/models/        baseline, ARIMA, XGBoost
src/evaluation/    walk-forward validation, metrik
infra/             definisi resource AWS
dashboard/         aplikasi Streamlit
tests/             unit test
docs/              proposal, laporan temuan, bukti pengujian
data/              tidak di-commit (lihat .gitignore)
```

---

## Status

Tahap 0 — validasi environment & kelayakan teknis.

| Langkah | Status |
|---|---|
| 0.A Environment lokal | ✅ selesai |
| 0.B Audit AWS Learner Lab | 🔶 sebagian — S3, Lambda, EventBridge, LabRole terbukti |
| 0.C Kelayakan web service BI | 🔶 sebagian — dari browser ✅, dari Lambda ❓ |
| 0.D Snapshot & profiling data | ✅ selesai — 3.274 hari, 2013–2026 |
| 0.E Repo & CI | ✅ selesai |

## Menjalankan test

```bash
uv run pytest -v        # test
uv run ruff check .     # lint
uv run ruff format .    # rapikan format
```

CI menjalankan ketiganya otomatis setiap push, plus pemindaian pola kredensial AWS.

Tenggat: **progress 4 Desember 2026** · **final 13 Januari 2027**
