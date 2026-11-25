"""Parser response wsKursBI getSubKursJisdor3 menjadi DataFrame tervalidasi.

Modul ini sengaja tidak tahu-menahu soal cara data itu didapat. Yang masuk adalah XML
mentah — entah dari permintaan HTTP di Lambda, entah dari file yang diunduh lewat browser.
Dengan begitu logika parsing dan validasinya sama persis di kedua jalur, dan bisa diuji
tanpa menyentuh jaringan sama sekali.

Validasinya menolak data yang mencurigakan, bukan memperbaikinya diam-diam. Pipeline yang
diam-diam membetulkan data adalah pipeline yang menyembunyikan masalah.
"""

from __future__ import annotations

import io

import pandas as pd

# Nama kolom di response memakai akhiran "_subkursasing" ("kurs asing") walaupun ini JISDOR.
# Bank Indonesia memakai ulang skema tabel yang sama untuk beberapa jenis kurs.
KOLOM_TANGGAL = "tgl_subkursasing"
KOLOM_BELI = "beli_subkursasing"
KOLOM_JUAL = "jual_subkursasing"
KOLOM_MATA_UANG = "mts_subkursasing"

ZONA = "Asia/Jakarta"
MATA_UANG_DIHARAPKAN = "USD"
TANGGAL_JISDOR_PERTAMA = pd.Timestamp("2013-05-20")


class DataTidakValid(ValueError):
    """Response terbaca, tapi isinya tidak lolos pemeriksaan."""


def parse_jisdor_xml(xml: str | bytes) -> pd.DataFrame:
    """Ubah XML diffgram jadi DataFrame dua kolom: `tanggal` dan `kurs`.

    Mengembalikan DataFrame kosong kalau response memang tidak berisi baris — ini sah,
    misalnya ketika rentang yang diminta hanya berisi akhir pekan atau hari libur.
    """
    # `pd.read_xml` menolak bytes mentah, padahal itu justru yang dikembalikan klien HTTP
    # di Lambda. Dibungkus di sini supaya pemanggil tidak perlu memikirkannya.
    sumber = io.BytesIO(xml) if isinstance(xml, bytes) else io.StringIO(xml)

    try:
        mentah = pd.read_xml(sumber, xpath=".//Table")
    except ValueError:
        # pandas melempar ValueError kalau xpath tidak menemukan satu node pun.
        return _bingkai_kosong()

    if mentah.empty:
        return _bingkai_kosong()

    kurang = {KOLOM_TANGGAL, KOLOM_BELI, KOLOM_JUAL, KOLOM_MATA_UANG} - set(mentah.columns)
    if kurang:
        raise DataTidakValid(f"Kolom yang diharapkan tidak ada: {sorted(kurang)}")

    df = pd.DataFrame(
        {
            "tanggal": (
                pd.to_datetime(mentah[KOLOM_TANGGAL], utc=True)
                .dt.tz_convert(ZONA)
                .dt.normalize()
                .dt.tz_localize(None)
            ),
            "kurs": pd.to_numeric(mentah[KOLOM_BELI], errors="coerce"),
            "kurs_jual": pd.to_numeric(mentah[KOLOM_JUAL], errors="coerce"),
            # Nilainya datang dengan spasi di belakang: "USD ". Tanpa strip, setiap
            # pembandingan string gagal diam-diam.
            "mata_uang": mentah[KOLOM_MATA_UANG].astype("string").str.strip(),
        }
    )

    return df.sort_values("tanggal").reset_index(drop=True)


def validasi(df: pd.DataFrame, batas_atas: pd.Timestamp | None = None) -> pd.DataFrame:
    """Jalankan pemeriksaan proposal bagian 3.2. Melempar `DataTidakValid` bila gagal.

    Mengembalikan DataFrame berisi kolom `tanggal` dan `kurs` saja.
    """
    if df.empty:
        return _bingkai_kosong()

    batas_atas = batas_atas or pd.Timestamp.now(tz=ZONA).normalize().tz_localize(None)
    masalah: list[str] = []

    salah_mata_uang = df.loc[df["mata_uang"] != MATA_UANG_DIHARAPKAN, "mata_uang"].unique()
    if len(salah_mata_uang):
        masalah.append(f"mata uang bukan {MATA_UANG_DIHARAPKAN}: {list(salah_mata_uang)}")

    # JISDOR adalah kurs referensi tunggal, jadi beli dan jual selalu sama. Kalau suatu
    # hari berbeda, ada yang berubah di sisi BI dan harus ditinjau manusia.
    if beda := int((df["kurs"] != df["kurs_jual"]).sum()):
        masalah.append(f"{beda} baris dengan beli != jual")

    if buruk := int(df["kurs"].isna().sum() + (df["kurs"] <= 0).sum()):
        masalah.append(f"{buruk} baris dengan kurs kosong atau tidak positif")

    if dup := int(df["tanggal"].duplicated().sum()):
        masalah.append(f"{dup} tanggal duplikat")

    if pekan := int(df["tanggal"].dt.day_of_week.isin([5, 6]).sum()):
        masalah.append(f"{pekan} baris jatuh pada akhir pekan")

    # Menolak data yang mengaku sudah terbit padahal belum waktunya.
    if depan := int((df["tanggal"] > batas_atas).sum()):
        masalah.append(f"{depan} baris bertanggal setelah {batas_atas.date()}")

    if awal := int((df["tanggal"] < TANGGAL_JISDOR_PERTAMA).sum()):
        masalah.append(f"{awal} baris sebelum JISDOR pertama terbit")

    if masalah:
        raise DataTidakValid("; ".join(masalah))

    return df[["tanggal", "kurs"]].reset_index(drop=True)


def _bingkai_kosong() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "tanggal": pd.Series(dtype="datetime64[ns]"),
            "kurs": pd.Series(dtype="float64"),
        }
    )
