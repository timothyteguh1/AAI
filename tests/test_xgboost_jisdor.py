import numpy as np
import pandas as pd
import pytest

from src.evaluation.walk_forward import jalankan
from src.features.jisdor import RIWAYAT_MINIMUM
from src.models.xgboost_jisdor import (
    XGBoostJisdor,
    kandidat_grid,
    kesederhanaan,
    pilih_hiperparameter,
)

KECIL = {"max_depth": 2, "n_estimators": 20, "learning_rate": 0.1}


@pytest.fixture
def data():
    rng = np.random.default_rng(3)
    tanggal = pd.bdate_range("2023-06-01", "2024-02-29")
    kurs = 15_000 * np.exp(np.cumsum(rng.normal(0, 0.004, len(tanggal))))
    return pd.DataFrame({"tanggal": tanggal, "kurs": kurs})


def test_latih_tidak_memakai_target_yang_belum_terbit(data):
    model = XGBoostJisdor("lengkap", KECIL)
    riwayat = data.iloc[:120]
    model.latih(riwayat)

    # Baris berfitur lengkap mulai indeks RIWAYAT_MINIMUM - 1; baris terakhir tanpa target.
    assert model.n_baris_latih == len(riwayat) - RIWAYAT_MINIMUM


def test_prediksi_dari_kurs_terakhir_dan_retur(data):
    model = XGBoostJisdor("demo", KECIL)
    riwayat = data.iloc[:120]
    model.latih(riwayat)
    prediksi = model.prediksi(riwayat)

    assert np.isfinite(prediksi)
    # Retur harian yang dipelajari kecil, jadi prediksi dekat kurs terakhir.
    assert prediksi == pytest.approx(riwayat["kurs"].iat[-1], rel=0.02)


def test_walk_forward_deterministik_dan_tanpa_gagal(data):
    pertama = jalankan(data, XGBoostJisdor("lengkap", KECIL), refit_tiap=20)
    kedua = jalankan(data, XGBoostJisdor("lengkap", KECIL), refit_tiap=20)

    assert not pertama["gagal"].any()
    assert pertama["prediksi"].equals(kedua["prediksi"])
    assert pertama["dilatih"].sum() == -(-len(pertama) // 20)


def test_prediksi_sebelum_latih_ditolak(data):
    with pytest.raises(RuntimeError, match="belum dilatih"):
        XGBoostJisdor("demo", KECIL).prediksi(data)


def test_grid_dan_urutan_kesederhanaan():
    grid = kandidat_grid()

    assert len(grid) == 16
    assert kesederhanaan("demo", {"max_depth": 3, "n_estimators": 300}) < kesederhanaan(
        "lengkap", {"max_depth": 2, "n_estimators": 100}
    )


def test_pilih_hiperparameter_memilih_mae_terendah(data):
    kandidat = [("demo", KECIL), ("lengkap", KECIL)]
    hasil = pilih_hiperparameter(data, kandidat)

    assert len(hasil["validasi"]) == 2
    terbaik = min(hasil["validasi"], key=lambda v: v["MAE"])
    assert hasil["terpilih"]["nama"] == terbaik["nama"]
    n_validasi = int(data["tanggal"].between("2024-01-01", "2025-12-31").sum())
    assert all(v["n_langkah"] == n_validasi for v in hasil["validasi"])
