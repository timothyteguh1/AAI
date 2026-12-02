import numpy as np
import pandas as pd
import pytest

from src.features.jisdor import KOLOM_FITUR, RIWAYAT_MINIMUM, buat_fitur


@pytest.fixture
def data():
    tanggal = pd.bdate_range("2024-01-02", "2024-06-28").difference(
        pd.to_datetime(["2024-03-29", "2024-05-01"])
    )
    kurs = 15_600 + 80 * np.sin(np.arange(len(tanggal)) / 4) + np.arange(len(tanggal))
    return pd.DataFrame({"tanggal": tanggal, "kurs": kurs})


def test_kolom_dan_baris_awal(data):
    fitur = buat_fitur(data)

    assert list(fitur.columns) == KOLOM_FITUR
    assert fitur.index.equals(data.index)
    assert fitur.iloc[: RIWAYAT_MINIMUM - 1].drop(columns="hari_target").isna().any(axis=1).all()
    assert fitur.iloc[RIWAYAT_MINIMUM - 1 :].notna().all().all()


def test_fitur_tidak_memakai_observasi_masa_depan(data):
    penuh = buat_fitur(data)
    for k in (25, 60, len(data) - 1):
        sebagian = buat_fitur(data.iloc[:k])
        pd.testing.assert_frame_equal(sebagian, penuh.iloc[:k])


def test_fitur_demo_sama_dengan_rumus_jisdor_py(data):
    fitur = buat_fitur(data)
    retur = np.log(data["kurs"]).diff()

    pd.testing.assert_series_equal(fitur["retur_terakhir"], retur, check_names=False)
    pd.testing.assert_series_equal(fitur["retur_lag_2"], retur.shift(2), check_names=False)
    pd.testing.assert_series_equal(
        fitur["volatilitas_5"], retur.rolling(5).std(), check_names=False
    )


def test_momentum_dan_jarak_rata_rata(data):
    fitur = buat_fitur(data)
    t = 40
    kurs = data["kurs"]

    assert fitur["momentum_20"].iat[t] == pytest.approx(np.log(kurs.iat[t] / kurs.iat[t - 20]))
    rata = kurs.iloc[t - 19 : t + 1].mean()
    assert fitur["jarak_rata_rata_20"].iat[t] == pytest.approx(np.log(kurs.iat[t] / rata))


def test_hari_target_melompati_akhir_pekan():
    data = pd.DataFrame(
        {
            "tanggal": pd.to_datetime(["2024-01-04", "2024-01-05", "2024-01-08"]),
            "kurs": [15_500.0, 15_510.0, 15_520.0],
        }
    )
    # Kamis -> Jumat (4), Jumat -> Senin (0), Senin -> Selasa (1)
    assert list(buat_fitur(data)["hari_target"]) == [4.0, 0.0, 1.0]


def test_data_tidak_terurut_ditolak(data):
    with pytest.raises(ValueError, match="terurut"):
        buat_fitur(data.iloc[::-1])
