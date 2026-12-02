"""Fitur XGBoost untuk JISDOR (proposal bagian 3.2).

Baris t memakai kurs sampai observasi t saja, yaitu kurs terakhir yang sudah terbit saat
memprediksi observasi berikutnya. Semua jendela dihitung di urutan hari perdagangan; hari
libur tidak diisi kurs buatan.

Lima fitur pertama sama dengan yang dipakai demo `src/models/jisdor.py`, sehingga hasil demo
tetap bisa dibandingkan. Fitur tambahan langkah 1.4:

- momentum_20: log(kurs_t / kurs_{t-20}), arah pergerakan sekitar sebulan.
- jarak_rata_rata_20: log kurs_t dikurangi log rata-rata 20 kurs terakhir.
- volatilitas_20: simpangan baku log return 20 observasi.
- hari_target: hari dalam minggu (0 = Senin) dari hari kerja berikutnya menurut kalender
  Senin–Jumat. Hari libur nasional tidak diketahui di sini, jadi nilainya perkiraan saat
  hari berikutnya libur. Akhir pekan sudah pasti diketahui saat prediksi, jadi bukan bocoran.

Momentum 5 hari tidak ditambahkan karena sama dengan 5 x rata_rata_5.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.tseries.offsets import BDay

FITUR_DEMO = [
    "retur_terakhir",
    "retur_lag_1",
    "retur_lag_2",
    "rata_rata_5",
    "volatilitas_5",
]
FITUR_TAMBAHAN = [
    "momentum_20",
    "jarak_rata_rata_20",
    "volatilitas_20",
    "hari_target",
]
KOLOM_FITUR = FITUR_DEMO + FITUR_TAMBAHAN

# Observasi yang dibutuhkan sebelum semua fitur terisi (momentum_20 butuh kurs_{t-20}).
RIWAYAT_MINIMUM = 21


def buat_fitur(data: pd.DataFrame) -> pd.DataFrame:
    """Fitur per baris, indeks sama dengan `data`. Baris awal bernilai NaN."""
    tanggal = pd.to_datetime(data["tanggal"])
    if not tanggal.is_monotonic_increasing:
        raise ValueError("Data harus terurut menurut tanggal.")
    kurs = pd.to_numeric(data["kurs"]).astype(float)
    log_kurs = np.log(kurs)
    retur = log_kurs.diff()

    fitur = pd.DataFrame(
        {
            "retur_terakhir": retur,
            "retur_lag_1": retur.shift(1),
            "retur_lag_2": retur.shift(2),
            "rata_rata_5": retur.rolling(5).mean(),
            "volatilitas_5": retur.rolling(5).std(),
            "momentum_20": log_kurs - log_kurs.shift(20),
            "jarak_rata_rata_20": log_kurs - np.log(kurs.rolling(20).mean()),
            "volatilitas_20": retur.rolling(20).std(),
            "hari_target": (tanggal + BDay(1)).dt.day_of_week.astype(float),
        },
        index=data.index,
    )
    return fitur[KOLOM_FITUR]
