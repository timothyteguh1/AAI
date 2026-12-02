import warnings

import numpy as np
import pandas as pd
import pytest

from src.evaluation.walk_forward import jalankan
from src.models.arima import Arima, kandidat_grid, pilih_orde, tentukan_d


@pytest.fixture(autouse=True)
def senyap():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        yield


@pytest.fixture
def data():
    # Log kurs dengan selisih AR(1), hari kerja 2022 sampai Maret 2024.
    rng = np.random.default_rng(7)
    tanggal = pd.bdate_range("2022-01-03", "2024-03-29")
    selisih = np.zeros(len(tanggal))
    for t in range(1, len(tanggal)):
        selisih[t] = 0.3 * selisih[t - 1] + rng.normal(0, 0.004)
    kurs = 15_000 * np.exp(np.cumsum(selisih))
    return pd.DataFrame({"tanggal": tanggal, "kurs": kurs})


def test_arima_010_tanpa_drift_setara_random_walk(data):
    model = Arima((0, 1, 0), drift=False)
    hasil = jalankan(data, model, refit_tiap=1_000)

    assert model.n_latih == 1
    assert hasil["prediksi"].to_numpy() == pytest.approx(hasil["kurs_asal"].to_numpy(), rel=1e-9)


def test_prediksi_memakai_riwayat_terbaru_tanpa_latih_ulang(data):
    model = Arima((1, 1, 0), drift=False)
    riwayat = data.iloc[:400]
    model.latih(riwayat)

    def tambah(faktor):
        baru = {"tanggal": [pd.Timestamp("2099-01-01")], "kurs": [riwayat["kurs"].iat[-1] * faktor]}
        return pd.concat([riwayat, pd.DataFrame(baru)], ignore_index=True)

    naik, turun = tambah(1.01), tambah(0.99)

    assert model.prediksi(naik) > model.prediksi(turun)
    assert model.n_latih == 1


def test_prediksi_sebelum_latih_ditolak(data):
    with pytest.raises(RuntimeError, match="belum dilatih"):
        Arima((1, 1, 0)).prediksi(data)


def test_tentukan_d_menganggap_hasil_bertentangan_belum_stasioner():
    stasioner = [{"adf_c_p": 0.01, "kpss_c_p": 0.10}]
    bertentangan = [{"adf_c_p": 0.01, "kpss_c_p": 0.01}]
    akar_unit = [{"adf_c_p": 0.40, "kpss_c_p": 0.01}]

    assert tentukan_d(stasioner) == 0
    assert tentukan_d(bertentangan) == 1
    assert tentukan_d(akar_unit) == 1


def test_grid_tidak_memuat_random_walk():
    grid = kandidat_grid(1)

    assert len(grid) == 17
    assert ((0, 1, 0), False) not in grid
    assert ((0, 1, 0), True) in grid


def test_pilih_orde_memakai_latih_dan_validasi_saja(data):
    hasil = pilih_orde(data, jumlah_shortlist=2)

    assert hasil["d"] == 1
    assert hasil["n_latih"] == int((data["tanggal"] <= "2023-12-31").sum())
    assert len(hasil["grid"]) == 17
    assert len(hasil["validasi"]) == 2
    n_validasi = int(data["tanggal"].between("2024-01-01", "2025-12-31").sum())
    assert all(v["n_langkah"] == n_validasi for v in hasil["validasi"])

    terbaik = min((v for v in hasil["validasi"] if v["n_gagal"] == 0), key=lambda v: v["MAE"])
    assert hasil["terpilih"]["nama"] == terbaik["nama"]
    # Residu pertama (level) dibuang sebelum uji Ljung-Box.
    assert hasil["residu_latih"]["n_residu"] == hasil["n_latih"] - hasil["d"]
