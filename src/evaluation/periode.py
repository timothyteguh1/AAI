from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

BERKAS_TERKURASI = Path("data/curated/jisdor.parquet")

# Batas periode mengikuti proposal bagian 5.
# Keputusan tim 26 Nov 2026: periode uji TIDAK diperpanjang ke Nov 2026 walaupun
# datanya ada, demi kesetiaan pada rancangan yang sudah disetujui.
LATIH_AKHIR = pd.Timestamp("2023-12-31")
VALIDASI_AWAL = pd.Timestamp("2024-01-01")
VALIDASI_AKHIR = pd.Timestamp("2025-12-31")
UJI_AWAL = pd.Timestamp("2026-01-01")
UJI_AKHIR = pd.Timestamp("2026-09-30")

BAGIAN = ("latih", "validasi", "uji")


class DataUjiTerkunci(RuntimeError):
    pass


_izin_uji: str | None = None


@contextmanager
def buka_data_uji(alasan: str) -> Iterator[None]:
    if not alasan.strip():
        raise ValueError("Alasan membuka data uji wajib diisi.")

    global _izin_uji
    sebelumnya = _izin_uji
    _izin_uji = alasan
    try:
        yield
    finally:
        # Dikembalikan di finally supaya kunci tidak menggantung terbuka saat error.
        _izin_uji = sebelumnya


@dataclass(frozen=True)
class Rentang:
    nama: str
    awal: pd.Timestamp | None
    akhir: pd.Timestamp

    def saring(self, df: pd.DataFrame) -> pd.DataFrame:
        terpilih = df["tanggal"] <= self.akhir
        if self.awal is not None:
            terpilih &= df["tanggal"] >= self.awal
        return df.loc[terpilih].reset_index(drop=True)


RENTANG = {
    "latih": Rentang("latih", None, LATIH_AKHIR),
    "validasi": Rentang("validasi", VALIDASI_AWAL, VALIDASI_AKHIR),
    "uji": Rentang("uji", UJI_AWAL, UJI_AKHIR),
}


def muat_semua(berkas: Path | None = None) -> pd.DataFrame:
    df = pd.read_parquet(berkas or BERKAS_TERKURASI)
    return df.sort_values("tanggal").reset_index(drop=True)


def periksa_izin(bagian: str) -> None:
    # Dipakai juga oleh walk-forward, yang menerima DataFrame dan tidak lewat muat().
    if bagian not in RENTANG:
        raise ValueError(f"Bagian tidak dikenal: {bagian!r}. Pilihan: {BAGIAN}")

    if bagian == "uji" and _izin_uji is None:
        raise DataUjiTerkunci(
            "Data uji tidak boleh dipakai untuk melatih atau memilih parameter "
            "(proposal bagian 5). Kalau ini memang evaluasi akhir, bungkus dengan "
            'buka_data_uji("alasannya").'
        )


def muat(bagian: str, berkas: Path | None = None) -> pd.DataFrame:
    periksa_izin(bagian)
    return RENTANG[bagian].saring(muat_semua(berkas))


def cadangan(berkas: Path | None = None) -> pd.DataFrame:
    # Hari kerja setelah UJI_AKHIR: ada datanya, sengaja tidak masuk periode mana pun.
    df = muat_semua(berkas)
    return df.loc[df["tanggal"] > UJI_AKHIR].reset_index(drop=True)


def ringkasan(berkas: Path | None = None) -> pd.DataFrame:
    semua = muat_semua(berkas)
    baris = []
    for nama, rentang in RENTANG.items():
        bagian = rentang.saring(semua)
        baris.append(
            {
                "bagian": nama,
                "hari": len(bagian),
                "awal": bagian["tanggal"].min() if len(bagian) else pd.NaT,
                "akhir": bagian["tanggal"].max() if len(bagian) else pd.NaT,
            }
        )
    sisa = semua.loc[semua["tanggal"] > UJI_AKHIR]
    baris.append(
        {
            "bagian": "cadangan",
            "hari": len(sisa),
            "awal": sisa["tanggal"].min() if len(sisa) else pd.NaT,
            "akhir": sisa["tanggal"].max() if len(sisa) else pd.NaT,
        }
    )
    return pd.DataFrame(baris)
