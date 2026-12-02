import hashlib
import json
import warnings

import numpy as np
import pandas as pd
import pytest

from src.evaluation import periode
from src.evaluation.bandingkan import MODEL_RESMI, bandingkan, tulis_json, untuk_dashboard
from src.models.baseline import RandomWalk


@pytest.fixture(autouse=True)
def senyap():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        yield


@pytest.fixture
def data():
    rng = np.random.default_rng(11)
    tanggal = pd.bdate_range("2022-06-01", "2024-03-29")
    kurs = 15_000 * np.exp(np.cumsum(rng.normal(0, 0.004, len(tanggal))))
    return pd.DataFrame({"tanggal": tanggal, "kurs": kurs})


@pytest.fixture
def run(data, tmp_path):
    berkas = tmp_path / "snapshot.parquet"
    data.to_parquet(berkas, index=False)
    return bandingkan(data, sumber="Fixture", berkas=berkas), berkas


def test_tiga_model_dinilai_pada_tanggal_yang_sama(run, data):
    hasil, _ = run
    langkah = pd.DataFrame(hasil["langkah"])
    n_validasi = int(data["tanggal"].between("2024-01-01", "2025-12-31").sum())

    assert list(hasil["model"]) == list(MODEL_RESMI)
    assert langkah.groupby("model")["tanggal"].apply(tuple).nunique() == 1
    assert all(m["n_dinilai"] == n_validasi for m in hasil["metrik"])


def test_run_mencatat_parameter_versi_data_dan_kode(run):
    hasil, berkas = run

    assert hasil["data"]["sha256"] == hashlib.sha256(berkas.read_bytes()).hexdigest()
    assert hasil["data"]["n_observasi"] == len(pd.read_parquet(berkas))
    assert hasil["data"]["sumber"] == "Fixture"
    assert hasil["kode"]["commit"]
    assert hasil["run_id"].endswith(hasil["kode"]["commit"][:7])
    assert hasil["model"]["ARIMA"]["orde"] == [2, 1, 1]
    assert hasil["model"]["XGBoost"]["refit_tiap"] == 20
    assert set(hasil["lingkungan"]) >= {"python", "pandas", "statsmodels", "xgboost"}


def test_run_bisa_ditulis_sebagai_json(run, tmp_path):
    hasil, _ = run
    tujuan = tmp_path / "run.json"
    tulis_json(hasil, tujuan)

    assert json.loads(tujuan.read_text())["run_id"] == hasil["run_id"]


def test_prediksi_berikutnya_dari_observasi_terakhir(run, data):
    hasil, _ = run
    terkini = hasil["prediksi_berikutnya"]

    assert terkini["tanggal_asal"] == data["tanggal"].iat[-1].strftime("%Y-%m-%d")
    assert terkini["prediksi"]["Random walk"] == data["kurs"].iat[-1]
    assert all(np.isfinite(v) for v in terkini["prediksi"].values())


def test_json_dashboard_sesuai_yang_dibaca_app(run):
    hasil, _ = run
    dashboard = untuk_dashboard(hasil)

    assert {"sumber", "tanggal_terakhir", "kurs_terakhir", "prediksi", "metrik", "validasi"} <= set(
        dashboard
    )
    assert "XGBoost" in dashboard["prediksi"]
    baris = dashboard["validasi"][0]
    assert {"tanggal", "Aktual", "Random walk", "ARIMA", "XGBoost"} <= set(baris)
    json.dumps(dashboard, allow_nan=False)


def test_langkah_gagal_dikeluarkan_dari_dashboard(data):
    class GagalSekali(RandomWalk):
        nama = "Gagal sekali"

        def prediksi(self, riwayat):
            if riwayat["tanggal"].iat[-1] == pd.Timestamp("2024-01-31"):
                raise RuntimeError("sengaja")
            return super().prediksi(riwayat)

    hasil = bandingkan(data, model_resmi={"Random walk": (RandomWalk, 1), "Uji": (GagalSekali, 1)})
    dashboard = untuk_dashboard(hasil)

    tanggal = [b["tanggal"] for b in dashboard["validasi"]]
    assert "2024-02-01" not in tanggal
    assert len(tanggal) == len({b["tanggal"] for b in hasil["langkah"]}) - 1
    json.dumps(hasil, allow_nan=False)


def test_data_uji_tetap_terkunci(data):
    with pytest.raises(periode.DataUjiTerkunci):
        bandingkan(data, bagian="uji")


def test_tulis_json_tidak_menimpa_file_lama_saat_isi_tidak_valid(tmp_path):
    tujuan = tmp_path / "hasil.json"
    tulis_json({"a": 1}, tujuan)

    with pytest.raises(ValueError):
        tulis_json({"a": float("nan")}, tujuan)
    assert json.loads(tujuan.read_text()) == {"a": 1}
    assert list(tmp_path.iterdir()) == [tujuan]


def test_hash_isi_tidak_bergantung_pada_berkas(data, tmp_path):
    a = bandingkan(data, model_resmi={"Random walk": (RandomWalk, 1)})
    berkas = tmp_path / "lain.parquet"
    data.to_parquet(berkas, index=False, compression="gzip")
    b = bandingkan(data, berkas=berkas, model_resmi={"Random walk": (RandomWalk, 1)})

    assert a["data"]["sha256_isi"] == b["data"]["sha256_isi"]


def test_batas_latih_prediksi_tidak_melatih_dengan_data_sesudahnya(data):
    dilihat = []

    class Pengintai(RandomWalk):
        def latih(self, riwayat):
            dilihat.append(riwayat["tanggal"].max())

    batas = pd.Timestamp("2023-12-31")
    hasil = bandingkan(data, model_resmi={"Uji": (Pengintai, 1)}, batas_latih_prediksi=batas)
    terkini = hasil["prediksi_berikutnya"]

    # Panggilan latih terakhir milik model prediksi harian.
    assert dilihat[-1] <= batas
    assert terkini["dilatih_sampai"] == "2023-12-29"
    assert terkini["prediksi"]["Uji"] == data["kurs"].iat[-1]
