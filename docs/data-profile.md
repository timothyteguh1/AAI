# Profil Data JISDOR

**Sumber:** `getSubKursJisdor3?mts=USD&startDate=2013-05-20&endDate=2026-11-25`
**Diunduh:** 25 November 2026 lewat browser
**Mentah:** `data/raw/getSubKursJisdor3.xml` (1,5 MB)
**Terkurasi:** `data/curated/jisdor.parquet` (44 KB)
**Menjawab langkah:** 0.D di rencana Tahap 0

---

## Ringkasan

**3.274 hari kerja, 20 Mei 2013 sampai 25 November 2026.** Seluruh riwayat terambil dalam
**satu permintaan** — tidak perlu dipecah per tahun.

Tanggal pertamanya **persis 20 Mei 2013**, sama dengan yang disebut proposal bagian 3.1.

---

## Integritas — semuanya bersih

| Pemeriksaan (proposal bagian 3.2) | Hasil |
|---|---|
| Tanggal duplikat | **0** |
| Mata uang selain USD | **0** |
| `beli` ≠ `jual` | **0** |
| Kurs kosong, nol, atau negatif | **0** |
| Baris jatuh di akhir pekan | **0** |
| Tanggal melebihi hari ini | **0** |

Tidak satu pun pemeriksaan menemukan masalah. Datanya bisa dipakai apa adanya.

---

## Kelengkapan hari kerja

| | Jumlah |
|---|---|
| Hari kerja kalender (Sen–Jum) | 3.528 |
| Ada di data | 3.274 |
| **Tidak ada** | **254 (7,2%)** |

254 hari yang hilang itu **bukan cacat data** — itu hari libur nasional, saat BI memang
tidak menerbitkan JISDOR. Sebarannya 11–24 hari per tahun, konsisten dengan jumlah hari
libur nasional Indonesia:

| Tahun | Hilang | | Tahun | Hilang |
|---|---|---|---|---|
| 2013 | 11 | | 2020 | 20 |
| 2014 | 18 | | 2021 | 13 |
| 2015 | 16 | | 2022 | 14 |
| 2016 | 15 | | 2023 | 21 |
| 2017 | 22 | | 2024 | 24 |
| 2018 | 22 | | 2025 | 24 |
| 2019 | 15 | | 2026 | 19 |

**Konsekuensi desain:** hari-hari ini **tidak boleh diisi kurs buatan**, sesuai perintah
proposal bagian 3.2. Fitur lag dan rolling harus dihitung di atas urutan **hari
perdagangan**, bukan hari kalender. "Satu hari kerja ke depan" setelah Jumat berarti Senin
— atau Selasa kalau Senin libur.

---

## Perilaku nilai

| | Nilai | Tanggal |
|---|---|---|
| Terendah | **9.760** | 20 Mei 2013 |
| Tertinggi | **18.303** | 25 November 2026 |

Log return harian: simpangan baku **0,00419** (sekitar 0,42% per hari), rentang −2,50%
sampai +3,51%.

Hanya **dua** hari dengan pergerakan di atas 3%:

| Tanggal | Kurs |
|---|---|
| 19 Maret 2020 | 15.712 |
| 20 Maret 2020 | 16.273 |

Keduanya jatuh tepat pada puncak kepanikan pasar awal pandemi COVID-19. Ini **bukan
outlier yang perlu dibuang** — ini peristiwa nyata, dan justru berguna: periode itu masuk
ke data pelatihan dan menguji apakah model sanggup menghadapi guncangan.

Volatilitas serendah 0,42% per hari juga memperkuat peringatan Meese & Rogoff [3] yang
dikutip proposal: pada deret sehalus ini, baseline random walk adalah lawan yang berat.
Hasil akhir tetap dilaporkan apa adanya.

---

## Kecukupan untuk skema pengujian proposal bagian 5

| Periode | Hari | Cukup? |
|---|---|---|
| Pelatihan — s/d 2023 | **2.583** | ✅ sangat cukup |
| Validasi — 2024–2025 | **475** | ✅ cukup untuk walk-forward |
| Pengujian — Jan–Sep 2026 | **176** | ✅ memadai |
| *Belum terpakai — Okt–Nov 2026* | *40* | — |

Rancangan split di proposal **bisa dijalankan apa adanya.**

### Keputusan yang perlu diambil

Ada **40 hari kerja** (1 Oktober – 25 November 2026) yang berada di luar semua periode,
karena proposal ditulis saat data itu belum ada.

| Pilihan | Untung | Rugi |
|---|---|---|
| **Tetap Jan–Sep 2026** | Persis seperti proposal, tidak perlu penjelasan apa pun | 40 hari terbaru menganggur |
| **Perpanjang ke Nov 2026** | Periode uji 23% lebih panjang, termasuk data termutakhir | Menyimpang dari tulisan proposal |

Proposal bagian 5 sendiri sudah membuka pintunya: *"batas tersebut dapat disesuaikan
setelah kualitas dan kelengkapan data diperiksa."* Pemeriksaan itu sudah dilakukan di
dokumen ini, jadi dua-duanya bisa dipertanggungjawabkan.

**Belum diputuskan — menunggu keputusan tim.**

---

## Cara menghasilkan ulang

```bash
uv run python -c "
from src.ingestion.parse_jisdor import parse_jisdor_xml, validasi
df = validasi(parse_jisdor_xml(open('data/raw/getSubKursJisdor3.xml','rb').read()))
df.to_parquet('data/curated/jisdor.parquet', index=False)
print(len(df), 'baris')
"
```

Parser dan validasinya ada di `src/ingestion/parse_jisdor.py`, diuji oleh
`tests/test_parse_jisdor.py`. Modul yang sama nanti dipakai Lambda, sehingga jalur manual
dan jalur otomatis memakai logika yang identik.
