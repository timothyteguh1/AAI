import numpy as np
import pandas as pd
import pytest

from src.models.jisdor import RANDOM_WALK, XGBOOST, buat_hasil


def test_backtest_memakai_kurs_yang_sudah_terbit():
    tanggal = pd.bdate_range("2023-11-01", "2024-01-12").difference([pd.Timestamp("2024-01-01")])
    kurs = 15_000 + 40 * np.sin(np.arange(len(tanggal)))
    data = pd.DataFrame({"tanggal": tanggal, "kurs": kurs})
    data.loc[len(data)] = [pd.Timestamp("2026-01-02"), 16_234]

    hasil = buat_hasil(data, "Fixture")
    riwayat = pd.DataFrame(hasil["validasi"])
    assert list(riwayat["tanggal"]) == [d.strftime("%Y-%m-%d") for d in tanggal if d.year == 2024]
    assert riwayat.loc[0, RANDOM_WALK] == data.loc[data["tanggal"] < "2024", "kurs"].iloc[-1]
    assert hasil["prediksi"][RANDOM_WALK] == 16_234
    assert np.isfinite(hasil["prediksi"][XGBOOST])
    galat = riwayat[RANDOM_WALK] - riwayat["Aktual"]
    assert hasil["metrik"][RANDOM_WALK]["MAE"] == pytest.approx(galat.abs().mean())
    assert hasil["metrik"][RANDOM_WALK]["RMSE"] == pytest.approx(np.sqrt(galat.pow(2).mean()))

    data.loc[data["tanggal"] == "2024-01-02", "kurs"] += 1_000
    prediksi_pertama = buat_hasil(data, "Fixture")["validasi"][0]
    assert prediksi_pertama[XGBOOST] == riwayat.loc[0, XGBOOST]
