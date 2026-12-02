import json

import numpy as np
import pandas as pd
import pytest

from src.evaluation.bandingkan import bandingkan
from src.models.baseline import RandomWalk
from src.pipeline.registry import (
    BATAS_LONCATAN,
    TOLERANSI_MAE,
    baca_aktif,
    nilai,
    promosikan,
    sudah_dinilai,
)


def kandidat(mae=42.0, n_gagal=0, prediksi=15_010.0, n_observasi=100):
    return {
        "metrik": [{"model": "ARIMA", "MAE": mae, "n_gagal": n_gagal}],
        "prediksi_berikutnya": {"kurs_asal": 15_000.0, "prediksi": {"ARIMA": prediksi}},
        "data": {"n_observasi": n_observasi},
    }


AKTIF = {"run_id": "lama", "n_observasi": 100, "mae": {"ARIMA": 42.0}}


def test_kandidat_pertama_cukup_lolos_aturan_dasar():
    assert nilai(kandidat(mae=99.0), None) == []


@pytest.mark.parametrize(
    ("ubah", "kata"),
    [
        ({"n_gagal": 2}, "langkah validasi gagal"),
        ({"prediksi": float("nan")}, "tidak terhingga"),
        ({"prediksi": 15_000 * (1 + BATAS_LONCATAN)}, "bergeser"),
        ({"prediksi": 15_000 * (1 - BATAS_LONCATAN)}, "bergeser"),
        ({"mae": 42.0 + TOLERANSI_MAE + 0.01}, "MAE validasi"),
        ({"n_observasi": 99}, "data menyusut"),
    ],
)
def test_kandidat_ditolak_dengan_alasan(ubah, kata):
    alasan = nilai(kandidat(**ubah), AKTIF)

    assert len(alasan) == 1
    assert kata in alasan[0]


def test_mae_sedikit_lebih_buruk_masih_lolos():
    assert nilai(kandidat(mae=42.0 + TOLERANSI_MAE), AKTIF) == []


def test_model_aktif_yang_hilang_dari_kandidat_ditolak():
    aktif = AKTIF | {"mae": {"ARIMA": 42.0, "XGBoost": 42.5}}

    assert nilai(kandidat(), aktif) == ["XGBoost: tidak ada di kandidat"]


@pytest.fixture
def run_nyata():
    rng = np.random.default_rng(3)
    tanggal = pd.bdate_range("2023-06-01", "2024-03-29")
    kurs = np.round(15_000 * np.exp(np.cumsum(rng.normal(0, 0.004, len(tanggal)))))
    data = pd.DataFrame({"tanggal": tanggal, "kurs": kurs})
    hasil = bandingkan(data, model_resmi={"Random walk": (RandomWalk, 1)})
    hasil["latih_prediksi"] = "semua"
    return hasil


def test_promosi_menulis_dashboard_lalu_penunjuk_aktif(run_nyata, tmp_path):
    dashboard = tmp_path / "dashboard.json"
    catatan = promosikan(run_nyata, tmp_path / "registry", dashboard)

    assert catatan["dipromosikan"]
    assert baca_aktif(tmp_path / "registry")["run_id"] == run_nyata["run_id"]
    assert json.loads(dashboard.read_text())["run_id"] == run_nyata["run_id"]
    assert sudah_dinilai(
        tmp_path / "registry",
        run_nyata["data"]["tanggal_akhir"],
        run_nyata["kode"]["commit"],
        "semua",
    )
    assert not sudah_dinilai(
        tmp_path / "registry",
        run_nyata["data"]["tanggal_akhir"],
        run_nyata["kode"]["commit"],
        "tanpa-uji",
    )


def test_penolakan_mempertahankan_model_aktif(run_nyata, tmp_path):
    folder, dashboard = tmp_path / "registry", tmp_path / "dashboard.json"
    promosikan(run_nyata, folder, dashboard)
    isi_lama = dashboard.read_bytes()

    buruk = json.loads(json.dumps(run_nyata))
    buruk["run_id"] = "kandidat-buruk"
    buruk["metrik"][0]["MAE"] += TOLERANSI_MAE + 5
    catatan = promosikan(buruk, folder, dashboard)

    assert not catatan["dipromosikan"]
    assert catatan["aktif_sebelumnya"] == run_nyata["run_id"]
    assert baca_aktif(folder)["run_id"] == run_nyata["run_id"]
    assert dashboard.read_bytes() == isi_lama
    assert (folder / "kandidat" / "kandidat-buruk.json").is_file()
