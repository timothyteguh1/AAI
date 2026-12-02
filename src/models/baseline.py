from __future__ import annotations

import pandas as pd


class RandomWalk:
    """Baseline proposal bagian 4.1: kurs berikutnya sama dengan kurs terakhir yang terbit."""

    nama = "Random walk"

    def latih(self, riwayat: pd.DataFrame) -> None:
        pass

    def prediksi(self, riwayat: pd.DataFrame) -> float:
        return float(riwayat["kurs"].iloc[-1])
