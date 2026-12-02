"""Kerangka walk-forward satu hari kerja ke depan (proposal bagian 5).

Setiap langkah memprediksi satu observasi JISDOR. Langkah masuk ke suatu periode menurut
tanggal targetnya. Model hanya menerima baris yang terbit sebelum tanggal target, sehingga
asal prediksi untuk target validasi pertama adalah observasi terakhir 2023. Urutan langkah
mengikuti baris data (hari perdagangan), bukan hari kalender.
"""

from __future__ import annotations

import time
from typing import Protocol

import numpy as np
import pandas as pd

from src.evaluation.periode import RENTANG, periksa_izin

KOLOM_HASIL = [
    "model",
    "tanggal",
    "tanggal_asal",
    "kurs_asal",
    "aktual",
    "prediksi",
    "gagal",
    "pesan",
    "dilatih",
    "durasi_latih_detik",
]


class Peramal(Protocol):
    """Model yang bisa dinilai walk-forward.

    `latih` dan `prediksi` sama-sama menerima riwayat sampai observasi sebelum target.
    `latih` dipanggil sesuai `refit_tiap`; di antaranya `prediksi` tetap menerima riwayat
    terbaru, sehingga model bisa memperbarui state tanpa estimasi ulang.
    """

    nama: str

    def latih(self, riwayat: pd.DataFrame) -> None: ...

    def prediksi(self, riwayat: pd.DataFrame) -> float: ...


class SemuaLangkahGagal(RuntimeError):
    pass


def siapkan(data: pd.DataFrame) -> pd.DataFrame:
    data = data[["tanggal", "kurs"]].copy()
    data["tanggal"] = pd.to_datetime(data["tanggal"])
    data["kurs"] = pd.to_numeric(data["kurs"])
    data = data.sort_values("tanggal").reset_index(drop=True)
    if data["tanggal"].isna().any() or data["tanggal"].duplicated().any():
        raise ValueError("Tanggal JISDOR harus terisi dan unik.")
    kurs = data["kurs"]
    if kurs.isna().any() or not np.isfinite(kurs).all() or kurs.le(0).any():
        raise ValueError("Kurs JISDOR harus terisi, positif, dan terbatas.")
    return data


def indeks_target(data: pd.DataFrame, bagian: str) -> np.ndarray:
    rentang = RENTANG[bagian]
    terpilih = data["tanggal"] <= rentang.akhir
    if rentang.awal is not None:
        terpilih &= data["tanggal"] >= rentang.awal
    indeks = np.flatnonzero(terpilih.to_numpy())
    # Target pertama butuh minimal satu observasi sebelumnya sebagai asal.
    return indeks[indeks >= 1]


def jalankan(
    data: pd.DataFrame,
    model: Peramal,
    bagian: str = "validasi",
    refit_tiap: int = 1,
) -> pd.DataFrame:
    periksa_izin(bagian)
    if refit_tiap < 1:
        raise ValueError("refit_tiap minimal 1.")

    data = siapkan(data)
    indeks = indeks_target(data, bagian)
    if len(indeks) == 0:
        raise ValueError(f"Tidak ada observasi target pada periode {bagian!r}.")

    baris = []
    sudah_dilatih = False
    for langkah, i in enumerate(indeks):
        riwayat = data.iloc[:i].copy()
        asal = data.iloc[i - 1]
        hasil = {
            "model": model.nama,
            "tanggal": data["tanggal"].iat[i],
            "tanggal_asal": asal["tanggal"],
            "kurs_asal": float(asal["kurs"]),
            "aktual": float(data["kurs"].iat[i]),
            "prediksi": np.nan,
            "gagal": False,
            "pesan": None,
            "dilatih": False,
            "durasi_latih_detik": np.nan,
        }
        try:
            # Latih ulang menurut jadwal, atau dicoba lagi kalau latihan sebelumnya gagal.
            if langkah % refit_tiap == 0 or not sudah_dilatih:
                mulai = time.perf_counter()
                hasil["dilatih"] = True
                sudah_dilatih = False
                model.latih(riwayat)
                sudah_dilatih = True
                hasil["durasi_latih_detik"] = time.perf_counter() - mulai

            prediksi = float(model.prediksi(riwayat))
            if not np.isfinite(prediksi) or prediksi <= 0:
                raise ValueError(f"Prediksi tidak valid: {prediksi!r}")
            hasil["prediksi"] = prediksi
        except Exception as galat:  # Kegagalan dicatat per langkah, tidak menghentikan run.
            hasil["gagal"] = True
            hasil["pesan"] = f"{type(galat).__name__}: {galat}"
        baris.append(hasil)

    tabel = pd.DataFrame(baris, columns=KOLOM_HASIL)
    if tabel["gagal"].all():
        raise SemuaLangkahGagal(
            f"{model.nama}: semua {len(tabel)} langkah gagal. Contoh: {tabel['pesan'].iat[0]}"
        )
    return tabel


# JISDOR terbit dalam rupiah bulat. Perubahan prediksi di bawah setengah rupiah tidak mengubah
# kurs yang terbit, jadi dihitung "tetap", bukan tebakan naik atau turun.
TOLERANSI_ARAH = 0.5


def arah(perubahan: pd.Series, toleransi: float = TOLERANSI_ARAH) -> pd.Series:
    """Tiga kategori: naik, turun, tetap."""
    return pd.Series(
        np.select([perubahan >= toleransi, perubahan <= -toleransi], ["naik", "turun"], "tetap"),
        index=perubahan.index,
    )


def hitung_metrik(hasil: pd.DataFrame) -> pd.DataFrame:
    """Metrik per model pada tanggal target yang berhasil diprediksi semua model."""
    tanggal_per_model = hasil.groupby("model")["tanggal"].apply(frozenset)
    if tanggal_per_model.nunique() != 1:
        raise ValueError("Semua model harus dinilai pada tanggal target yang sama.")

    gagal_di = set(hasil.loc[hasil["gagal"], "tanggal"])
    bersama = hasil.loc[~hasil["tanggal"].isin(gagal_di)]

    baris = []
    for nama, semua in hasil.groupby("model", sort=False):
        dinilai = bersama.loc[bersama["model"] == nama]
        galat = dinilai["prediksi"] - dinilai["aktual"]
        arah_aktual = arah(dinilai["aktual"] - dinilai["kurs_asal"])
        arah_prediksi = arah(dinilai["prediksi"] - dinilai["kurs_asal"])
        baris.append(
            {
                "model": nama,
                "n_langkah": len(semua),
                "n_gagal": int(semua["gagal"].sum()),
                "n_dinilai": len(dinilai),
                "MAE": float(galat.abs().mean()),
                "RMSE": float(np.sqrt(galat.pow(2).mean())),
                "MAPE_persen": float((galat.abs() / dinilai["aktual"]).mean() * 100),
                "akurasi_arah": float((arah_aktual == arah_prediksi).mean()),
                "n_latih": int(semua["dilatih"].sum()),
                "durasi_latih_detik": float(semua["durasi_latih_detik"].sum()),
            }
        )
    return pd.DataFrame(baris)
