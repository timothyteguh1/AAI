import inspect
import io
import json
import ssl
import subprocess
import sys
import urllib.error
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.ingestion.parse_jisdor import DataTidakValid
from src.models.baseline import RandomWalk
from src.pipeline import harian
from src.pipeline.harian import (
    AksesDitolak,
    GagalSementara,
    ambil_bi,
    dengan_coba_ulang,
    gabungkan,
    jalankan_harian,
)

RINGAN = {"Random walk": (RandomWalk, 1)}
HARI_INI = date(2026, 12, 2)


def xml_jisdor(data: pd.DataFrame) -> bytes:
    baris = "".join(
        f"""<Table><beli_subkursasing>{k:.2f}</beli_subkursasing>
        <jual_subkursasing>{k:.2f}</jual_subkursasing>
        <tgl_subkursasing>{t:%Y-%m-%d}T00:00:00+07:00</tgl_subkursasing>
        <mts_subkursasing>USD </mts_subkursasing></Table>"""
        for t, k in zip(data["tanggal"], data["kurs"], strict=True)
    )
    return f"""<?xml version="1.0" encoding="utf-8"?>
<DataSet xmlns="http://tempuri.org/">
  <diffgr:diffgram xmlns:diffgr="urn:schemas-microsoft-com:xml-diffgram-v1">
    <NewDataSet xmlns="">{baris}</NewDataSet>
  </diffgr:diffgram>
</DataSet>""".encode()


@pytest.fixture
def penuh():
    rng = np.random.default_rng(5)
    tanggal = pd.bdate_range("2023-10-02", "2026-12-02")
    kurs = np.round(15_000 * np.exp(np.cumsum(rng.normal(0, 0.004, len(tanggal)))))
    return pd.DataFrame({"tanggal": tanggal, "kurs": kurs})


@pytest.fixture
def folder(tmp_path, penuh):
    snapshot = tmp_path / "snapshot.parquet"
    penuh.iloc[:-1].to_parquet(snapshot, index=False)
    return tmp_path, snapshot


def sumber_bi(data):
    """Pengganti API BI yang menghormati rentang tanggal permintaan."""
    panggilan = []

    def ambil(mulai, akhir):
        panggilan.append((mulai, akhir))
        pilih = data["tanggal"].between(pd.Timestamp(mulai), pd.Timestamp(akhir))
        return xml_jisdor(data.loc[pilih])

    ambil.panggilan = panggilan
    return ambil


def run(folder, ambil, **opsi):
    tmp, snapshot = folder
    opsi = {"latih_prediksi": "semua", "model_resmi": RINGAN, "hari_ini": HARI_INI} | opsi
    return jalankan_harian(
        snapshot=snapshot,
        dashboard=tmp / "dashboard.json",
        folder_run=tmp / "runs",
        folder_mentah=tmp / "mentah",
        folder_status=tmp / "status",
        folder_registry=tmp / "registry",
        ambil=ambil,
        tidur=lambda _: None,
        **opsi,
    )


def test_observasi_baru_ditambahkan_dan_dashboard_diperbarui(folder, penuh):
    tmp, snapshot = folder
    ambil = sumber_bi(penuh)
    status = run(folder, ambil)

    assert status["status"] == "berhasil", status["pesan"]
    assert status["n_observasi_baru"] == 1
    assert ambil.panggilan == [(date(2026, 11, 21), HARI_INI)]
    pd.testing.assert_frame_equal(pd.read_parquet(snapshot), penuh.astype({"kurs": "float64"}))
    dashboard = json.loads((tmp / "dashboard.json").read_text())
    assert dashboard["tanggal_terakhir"] == "2026-12-02"
    assert dashboard["run_id"] == status["run_id"]
    assert (tmp / "runs" / f"{status['run_id']}.json").is_file()
    assert len(list((tmp / "status").iterdir())) == 1


def test_run_ulang_di_hari_yang_sama_tidak_melatih_lagi(folder, penuh):
    tmp, snapshot = folder
    run(folder, sumber_bi(penuh))
    isi = snapshot.read_bytes()
    status = run(folder, sumber_bi(penuh))

    assert status["status"] == "tidak ada data baru"
    assert snapshot.read_bytes() == isi
    assert len(list((tmp / "runs").iterdir())) == 1


def test_gangguan_sementara_dicoba_ulang(folder, penuh):
    asli = sumber_bi(penuh)
    gagal = iter([GagalSementara("HTTP 503"), GagalSementara("timeout")])

    def ambil(mulai, akhir):
        if (error := next(gagal, None)) is not None:
            raise error
        return asli(mulai, akhir)

    status = run(folder, ambil)

    assert status["status"] == "berhasil"
    assert status["percobaan_ambil"] == 3


def test_coba_ulang_berhenti_setelah_batas():
    jeda = []

    def selalu_gagal():
        raise GagalSementara("HTTP 503")

    with pytest.raises(GagalSementara):
        dengan_coba_ulang(selalu_gagal, percobaan=3, jeda_awal=2, tidur=jeda.append)
    assert jeda == [2, 4]


def test_gangguan_berkepanjangan_tidak_mengubah_apa_pun(folder):
    tmp, snapshot = folder
    isi = snapshot.read_bytes()

    def ambil(mulai, akhir):
        raise GagalSementara("HTTP 503")

    status = run(folder, ambil)

    assert status["status"] == "gagal"
    assert status["tahap"] == "ambil"
    assert status["percobaan_ambil"] == harian.PERCOBAAN
    assert snapshot.read_bytes() == isi
    assert not (tmp / "dashboard.json").exists()


def test_respons_invalid_ditolak_dan_disimpan(folder):
    tmp, snapshot = folder
    isi = snapshot.read_bytes()
    status = run(folder, lambda mulai, akhir: b"<html>Akses Ditolak</html>")

    assert status["status"] == "gagal"
    assert status["tahap"] == "validasi"
    assert snapshot.read_bytes() == isi
    (mentah,) = (tmp / "mentah").iterdir()
    assert mentah.read_bytes() == b"<html>Akses Ditolak</html>"


def test_revisi_kurs_lama_ditolak(folder, penuh):
    _, snapshot = folder
    isi = snapshot.read_bytes()
    revisi = penuh.copy()
    revisi.loc[revisi.index[-3], "kurs"] += 5
    status = run(folder, sumber_bi(revisi))

    assert status["status"] == "gagal"
    assert "kurs berbeda" in status["pesan"]
    assert snapshot.read_bytes() == isi


def test_respons_kosong_untuk_rentang_tersimpan_ditolak(folder, penuh):
    status = run(folder, sumber_bi(penuh.iloc[:0]))

    assert status["status"] == "gagal"
    assert "tidak ada di respons" in status["pesan"]


def test_kegagalan_model_tidak_menimpa_dashboard_dan_diulang_besok(folder, penuh):
    tmp, snapshot = folder
    run(folder, sumber_bi(penuh.iloc[:-1]))
    dashboard_lama = (tmp / "dashboard.json").read_bytes()

    class Rusak(RandomWalk):
        def prediksi(self, riwayat):
            raise RuntimeError("training gagal")

    status = run(folder, sumber_bi(penuh), model_resmi={"Random walk": (Rusak, 1)})

    assert status["status"] == "gagal"
    assert status["tahap"] == "model"
    assert (tmp / "dashboard.json").read_bytes() == dashboard_lama
    # Data valid tetap tersimpan; besok model dilatih ulang walaupun tidak ada data baru.
    assert pd.read_parquet(snapshot)["tanggal"].iat[-1] == pd.Timestamp("2026-12-02")
    status = run(folder, sumber_bi(penuh))
    assert status["status"] == "berhasil"
    assert status["n_observasi_baru"] == 0


def test_pilihan_latih_prediksi_tercatat(folder, penuh):
    tmp, _ = folder
    status = run(folder, sumber_bi(penuh), latih_prediksi="tanpa-uji")
    catatan = json.loads((tmp / "runs" / f"{status['run_id']}.json").read_text())

    assert catatan["latih_prediksi"] == "tanpa-uji"
    assert catatan["prediksi_berikutnya"]["dilatih_sampai"] <= "2025-12-31"
    with pytest.raises(ValueError):
        run(folder, sumber_bi(penuh), latih_prediksi="terserah")


def test_gabungkan_menolak_tanggal_lama_yang_belum_tersimpan(penuh):
    lama = penuh.drop(penuh.index[-4])
    mulai = penuh["tanggal"].iat[-10]

    with pytest.raises(DataTidakValid, match="belum tersimpan"):
        gabungkan(lama, penuh, mulai)


class Respons(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def test_ambil_bi_memakai_user_agent_proyek_dan_rentang():
    diminta = []

    def buka(permintaan, timeout):
        diminta.append(permintaan)
        return Respons(b"<DataSet/>")

    assert ambil_bi(date(2026, 11, 17), date(2026, 11, 21), buka=buka) == b"<DataSet/>"
    assert diminta[0].get_header("User-agent") == harian.USER_AGENT
    assert "startDate=2026-11-17&endDate=2026-11-21" in diminta[0].full_url


@pytest.mark.parametrize(
    ("galat", "jenis"),
    [
        (urllib.error.HTTPError("u", 503, "x", {}, None), GagalSementara),
        (urllib.error.HTTPError("u", 429, "x", {}, None), GagalSementara),
        (urllib.error.URLError("reset"), GagalSementara),
        (TimeoutError(), GagalSementara),
        (urllib.error.HTTPError("u", 403, "x", {}, None), AksesDitolak),
        (urllib.error.URLError(ssl.SSLCertVerificationError("self-signed")), AksesDitolak),
    ],
)
def test_ambil_bi_membedakan_gangguan_sementara_dan_penolakan(galat, jenis):
    def buka(permintaan, timeout):
        raise galat

    with pytest.raises(jenis):
        ambil_bi(date(2026, 11, 17), date(2026, 11, 21), buka=buka)


def test_latih_prediksi_baku_semua(tmp_path):
    assert inspect.signature(jalankan_harian).parameters["latih_prediksi"].default == "semua"
    hasil = subprocess.run(
        [sys.executable, "-m", "src.pipeline.harian", "--snapshot", str(tmp_path / "x.parquet")],
        capture_output=True,
        text=True,
    )

    # Tanpa --latih-prediksi, CLI hanya menolak karena snapshot belum ada.
    assert hasil.returncode == 2
    assert "--benih" in hasil.stderr


def test_kandidat_ditolak_tidak_menimpa_dashboard_dan_tidak_dilatih_ulang(folder, penuh):
    tmp, _ = folder
    run(folder, sumber_bi(penuh.iloc[:-1]))
    dashboard_lama = (tmp / "dashboard.json").read_bytes()

    class Meloncat(RandomWalk):
        def prediksi(self, riwayat):
            return super().prediksi(riwayat) * 1.2

    model = {"Random walk": (Meloncat, 1)}
    status = run(folder, sumber_bi(penuh), model_resmi=model)

    assert status["status"] == "kandidat ditolak"
    assert status["dipromosikan"] is False
    assert any("MAE" in a for a in status["alasan_tolak"])
    assert (tmp / "dashboard.json").read_bytes() == dashboard_lama
    assert run(folder, sumber_bi(penuh), model_resmi=model)["status"] == "tidak ada data baru"


def test_perubahan_kode_memicu_latih_ulang_tanpa_data_baru(folder, penuh, monkeypatch):
    run(folder, sumber_bi(penuh))
    monkeypatch.setenv("KODE_COMMIT", "kode-baru")
    status = run(folder, sumber_bi(penuh))

    assert status["status"] == "berhasil"
    assert status["n_observasi_baru"] == 0


def test_cek_sumber_tidak_menulis_dan_melaporkan_hasil(penuh):
    from src.pipeline.harian import cek_sumber

    hasil = cek_sumber(hari_ini=HARI_INI, ambil=sumber_bi(penuh), tidur=lambda _: None)

    assert hasil["berhasil"]
    assert hasil["tanggal_terakhir"] == "2026-12-02"
    assert hasil["n_baris"] == 8

    ditolak = cek_sumber(hari_ini=HARI_INI, ambil=lambda m, a: b"<html>Akses Ditolak</html>")
    assert not ditolak["berhasil"]
    assert "DataTidakValid" in ditolak["pesan"]
