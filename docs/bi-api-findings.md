# Temuan Web Service Bank Indonesia — wsKursBI

**Diperiksa:** 25 November 2026
**Menjawab langkah:** 0.C di rencana Tahap 0
**Menjawab proposal bagian 3.1:** *"keberhasilan permintaan langsung dari lingkungan pengembangan dan AWS masih harus dibuktikan"*

---

## Ringkasan

Pengambilan data JISDOR **terbukti bisa** dari browser, dengan rentang tanggal yang dipatuhi
dan riwayat historis tersedia. Yang **belum** terbukti: apakah klien otomatis (Lambda) juga
diizinkan.

---

## 1. Cara memanggil

Endpoint publik:

```
https://www.bi.go.id/biwebservice/wskursbi.asmx
```

> WSDL mengiklankan `http://www.bi.go.id:9090/wskursbi.asmx` — alamat internal, **jangan
> dipakai**. Pakai URL publik di atas.

Pemanggilan yang terbukti jalan adalah **HTTP GET** ke `.asmx/<namaOperasi>` dengan parameter
di query string — protokol HttpGet bawaan ASP.NET, bukan SOAP:

```
https://www.bi.go.id/biwebservice/wskursbi.asmx/getSubKursJisdor3?mts=USD&startDate=YYYY-MM-DD&endDate=YYYY-MM-DD
```

### Operasi JISDOR yang tersedia

| Operasi | Parameter | Kegunaan |
|---|---|---|
| `getSubKursJisdor1` | — | Nilai terbaru |
| `getSubKursJisdor2` | `tgl` | Satu tanggal |
| **`getSubKursJisdor3`** | **`mts`, `startDate`, `endDate`** | **Rentang tanggal — yang kita pakai** |
| `getSubKursJisdor4` | `startDate` | Sejak satu tanggal |

`mts` adalah **kode mata uang**. Untuk JISDOR isinya `USD`.

---

## 2. Bentuk response

ADO.NET DataSet `diffgram` — XML, bukan JSON:

```
<DataSet>
  <xs:schema> ... definisi kolom ... </xs:schema>
  <diffgr:diffgram>
    <NewDataSet>
      <Table diffgr:id="Table1" msdata:rowOrder="0"> ... satu hari ... </Table>
      <Table diffgr:id="Table2" msdata:rowOrder="1"> ... </Table>
    </NewDataSet>
  </diffgr:diffgram>
</DataSet>
```

Urutan barisnya **menurun** — tanggal terbaru lebih dulu.

### Kolom

| Kolom | Tipe | Contoh | Dipakai? |
|---|---|---|---|
| `id_subkursasing` | int | `2365` | ❌ jangan dipakai, lihat jebakan #3 |
| `lnk_subkursasing` | int | `23` | ❌ id internal mata uang |
| `nil_subkursasing` | decimal | `1.00` | ❌ satuan, selalu 1 |
| `beli_subkursasing` | decimal | `18303.00` | ✅ **nilai JISDOR** |
| `jual_subkursasing` | decimal | `18303.00` | identik dengan `beli` |
| `tgl_subkursasing` | dateTime | `2026-11-25T00:00:00+07:00` | ✅ **tanggal observasi** |
| `mts_subkursasing` | string | `"USD "` | ✅ untuk validasi |

---

## 3. Jebakan yang harus ditangani parser

**#1 — Nama kolom menyesatkan.** Semua berakhiran `_subkursasing` ("kurs asing") padahal ini
JISDOR. BI memakai ulang skema tabel yang sama. Bukan tanda salah endpoint.

**#2 — `mts` punya spasi di belakang.** Nilainya `"USD "`, bukan `"USD"`. Wajib `.strip()`,
kalau tidak pencocokan string gagal diam-diam dan validasi mata uang selalu meleset.

**#3 — `id_subkursasing` TIDAK bisa dipakai mendeteksi data bolong.** Kenaikannya tidak
konsisten antar periode:

| Periode | Pola kenaikan |
|---|---|
| Nov 2026 | +1 per hari kerja (2352 → 2365) |
| Jan 2020 | +2 dalam sepekan, +6 melintasi akhir pekan (4863, 4865, 4871, 4873) |

Lebih jauh lagi, id tahun 2020 (±4900) justru **lebih besar** daripada id tahun 2026 (±2360),
yang berarti penomorannya pernah di-reset. Deteksi hari bolong harus memakai **kalender hari
kerja**, bukan selisih id.

**#4 — `beli` selalu sama dengan `jual`.** Wajar: JISDOR kurs referensi tunggal, tidak punya
spread seperti kurs transaksi. Pakai salah satu saja, tapi **validasi bahwa keduanya sama** —
kalau suatu hari berbeda, berarti ada yang berubah di sisi BI dan harus ditinjau.

---

## 4. Hasil uji

| # | Uji | Permintaan | Hasil | Status |
|---|---|---|---|---|
| 1 | WSDL terbaca | GET `?WSDL` | 63 KB, 24 operasi | ✅ |
| 2 | Rentang pendek | 17–21 Nov 2026 | **4 baris**: 20, 19, 18, 17 Nov | ✅ |
| 3 | Akhir pekan dilewati | idem | 21 Nov (Sabtu) tidak muncul | ✅ |
| 4 | Rentang historis | 2–31 Jan 2020 | **22 baris**, 31 Jan → 2 Jan | ✅ |
| 5 | Kelengkapan hari kerja | Jan 2020 | 22 baris = **tepat** jumlah hari kerja Jan 2020, tanpa bolong | ✅ |
| 6 | Parameter tanggal dipatuhi | uji 2 & 4 | Hasil berubah sesuai rentang, bukan default | ✅ |
| 7 | Nilai hari ini terbit | 25 Nov, dibaca 20.53 WIB | 18.303 sudah ada | ✅ |

Nilai masuk akal: Januari 2020 di kisaran 13.600–13.960, November 2026 di kisaran
18.059–18.303.

---

## 5. ⚠️ Perbedaan browser dan klien otomatis

Ini bagian paling penting dan belum selesai.

| Cara memanggil | Hasil |
|---|---|
| GET WSDL, `curl` User-Agent bawaan | ❌ koneksi di-reset |
| GET WSDL, User-Agent browser | ✅ 200 |
| **POST SOAP** dari laptop | ❌ **ditolak WAF**: *"Akses Ditolak. URL yang Anda minta ditolak"* + Support ID |
| **GET** `.asmx/getSubKursJisdor3?...` dari browser | ✅ data keluar |

### Hipotesis

Yang diblokir kemungkinan besar adalah **metode POST-nya**, bukan "bukan browser". Semua
pemanggilan GET yang dicoba berhasil; satu-satunya yang ditolak adalah POST SOAP.

Kalau hipotesis ini benar, pipeline kita cukup memakai **GET biasa** — memakai antarmuka
HttpGet yang memang disediakan layanan itu sendiri, tanpa perlu menyamar sebagai browser.

### Batasan yang kita pegang

WAF Bank Indonesia adalah kontrol akses milik pihak lain. Kalau permintaan ditolak, kita
**tidak** mengakalinya dengan memalsukan cookie, `Referer`, atau identitas browser. Pilihan
yang sah hanya tiga: pakai antarmuka yang memang dibuka, pakai jalur unduhan resmi, atau
minta izin.

---

## 6. Yang masih harus diuji

| # | Uji | Kenapa penting |
|---|---|---|
| 1 | **GET dari dalam Lambda** | Penentu apakah ingestion bisa otomatis. Diminta eksplisit proposal 3.1 |
| 2 | Rentang satu tahun penuh | Apakah ada batas jumlah baris per permintaan |
| 3 | Rentang 2013–2026 sekaligus | Menentukan perlu dipecah per tahun atau tidak |
| 4 | Tanggal mulai paling awal | Proposal menyebut JISDOR ada sejak 20 Mei 2013 — perlu konfirmasi |
| 5 | Perilaku rentang kosong | Akhir pekan saja, hari libur, tanggal masa depan, rentang terbalik |
| 6 | Perilaku sebelum jam 15.15 WIB | Menentukan jam aman untuk EventBridge |
| 7 | Keandalan | 20 permintaan berurutan: berapa error rate dan latensinya |

---

## 7. Rencana parser

```python
import pandas as pd

df = pd.read_xml(xml_mentah, xpath=".//Table")
df = df.rename(columns={"tgl_subkursasing": "tanggal", "beli_subkursasing": "kurs"})
df["tanggal"] = pd.to_datetime(df["tanggal"]).dt.date
df["mata_uang"] = df["mts_subkursasing"].str.strip()  # jebakan #2
```

Validasi yang wajib jalan sebelum data dianggap sah, sesuai proposal bagian 3.2:

- `mata_uang == "USD"` untuk semua baris
- `beli == jual` untuk semua baris
- `kurs` numerik dan **positif**
- `tanggal` unik, tidak ada duplikat
- tidak ada tanggal akhir pekan
- tidak ada tanggal melebihi hari ini
