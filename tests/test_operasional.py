import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.models.baseline import RandomWalk
from src.pipeline import operasional as op
from src.pipeline.harian import GagalSementara, jalankan_harian

HALAMAN = str(Path(__file__).resolve().parents[1] / "dashboard" / "pages" / "operasional.py")


@pytest.fixture
def artefak(tmp_path):
    """Artefak nyata dari dua run alur harian: satu berhasil, satu gagal mengambil data."""
    rng = np.random.default_rng(8)
    tanggal = pd.bdate_range("2023-10-02", "2026-12-02")
    kurs = np.round(15_000 * np.exp(np.cumsum(rng.normal(0, 0.004, len(tanggal)))))
    penuh = pd.DataFrame({"tanggal": tanggal, "kurs": kurs})
    snapshot = tmp_path / "snapshot.parquet"
    penuh.iloc[:-1].to_parquet(snapshot, index=False)
    folder = tmp_path / "artifacts"

    def ambil(mulai, akhir):
        from tests.test_harian import xml_jisdor

        pilih = penuh["tanggal"].between(pd.Timestamp(mulai), pd.Timestamp(akhir))
        return xml_jisdor(penuh.loc[pilih])

    def gagal(mulai, akhir):
        raise GagalSementara("HTTP 503")

    umum = {
        "snapshot": snapshot,
        "dashboard": folder / "jisdor-harian.json",
        "folder_run": folder / "runs",
        "folder_mentah": tmp_path / "mentah",
        "folder_status": folder / "status",
        "folder_registry": folder / "registry",
        "hari_ini": date(2026, 12, 2),
        "tidur": lambda _: None,
        "model_resmi": {"Random walk": (RandomWalk, 1)},
    }
    assert jalankan_harian(ambil=ambil, **umum)["status"] == "berhasil"
    assert jalankan_harian(ambil=gagal, **umum)["status"] == "gagal"
    return folder


def test_baca_merangkum_status_registry_dan_evaluasi(artefak):
    data = op.baca(artefak)

    assert list(data.status["status"]) == ["gagal", "berhasil"]
    assert op.gagal_beruntun(data.status) == 1
    assert op.data_sampai(data.status) == "2026-12-02"
    assert op.pembaruan_data_terakhir(data.status)["n_observasi_baru"] == 1
    assert data.aktif["run_id"] == data.kandidat["run_id"].iat[0]
    assert list(data.evaluasi_aktif["model"]) == ["Random walk"]
    assert data.berkas_rusak == []


def test_tabel_menandai_model_aktif_dan_keterangan_galat(artefak):
    data = op.baca(artefak)
    status = op.tabel_status(data.status)
    kandidat = op.tabel_kandidat(data.kandidat, data.aktif)

    assert "HTTP 503" in status["Keterangan"].iat[0]
    assert status["Percobaan ambil"].iat[0] == 3
    assert list(kandidat["Keputusan"]) == ["Aktif"]
    assert kandidat["MAE Random walk"].iat[0].startswith("Rp")


def test_berkas_rusak_dilewati_dan_dihitung(artefak):
    (artefak / "status" / "rusak.json").write_text("{bukan json")
    data = op.baca(artefak)

    assert len(data.status) == 2
    assert len(data.berkas_rusak) == 1


def test_catatan_lama_tanpa_kolom_baru_tetap_terbaca(tmp_path):
    folder = tmp_path / "status"
    folder.mkdir(parents=True)
    lama = {
        "waktu_mulai_utc": "2026-12-02T12:48:37+00:00",
        "status": "gagal",
        "tahap": "ambil",
        "percobaan_ambil": 3,
        "n_observasi_baru": 0,
        "pesan": "URLError",
        "durasi_detik": 6.76,
    }
    (folder / "lama.json").write_text(json.dumps(lama))
    data = op.baca(tmp_path)

    assert op.data_sampai(data.status) is None
    assert op.tabel_status(data.status)["Data sampai"].iat[0] == "–"


def test_format_waktu_dan_rupiah():
    assert op.waktu_id("2026-12-02T13:03:14+00:00") == "2 Des 2026 20.03 WIB"
    assert op.rupiah(18403.5) == "Rp18.403,50"
    assert op.tanggal_id(float("nan")) == "–"


def test_halaman_menampilkan_kegagalan_dan_model_aktif(artefak, monkeypatch):
    monkeypatch.setenv("JISDOR_ARTEFAK", str(artefak))
    halaman = AppTest.from_file(HALAMAN, default_timeout=30).run()

    assert not halaman.exception
    metrik = {m.label: m.value for m in halaman.metric}
    assert metrik["Run terakhir"] == "Gagal"
    assert metrik["Data sampai"] == "2 Des 2026"
    assert "HTTP 503" in halaman.error[0].value
    assert [s.value for s in halaman.subheader] == [
        "Hasil evaluasi model aktif",
        "Riwayat training",
        "Riwayat run",
    ]


def test_halaman_kosong_memberi_petunjuk(tmp_path, monkeypatch):
    monkeypatch.setenv("JISDOR_ARTEFAK", str(tmp_path))
    halaman = AppTest.from_file(HALAMAN, default_timeout=30).run()

    assert not halaman.exception
    assert "Belum ada catatan run" in halaman.info[0].value
