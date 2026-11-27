import pandas as pd
import pytest

from src.evaluation import periode
from src.evaluation.periode import DataUjiTerkunci, buka_data_uji


@pytest.fixture
def berkas(tmp_path):
    df = pd.DataFrame(
        {
            "tanggal": pd.to_datetime(
                [
                    "2013-05-20",  # latih, paling awal
                    "2023-12-29",  # latih, paling akhir
                    "2024-01-02",  # validasi
                    "2025-12-31",  # validasi, paling akhir
                    "2026-01-02",  # uji
                    "2026-09-30",  # uji, paling akhir
                    "2026-11-25",  # cadangan
                ]
            ),
            "kurs": [9760.0, 15400.0, 15500.0, 16200.0, 16300.0, 17000.0, 18303.0],
        }
    )
    jalur = tmp_path / "jisdor.parquet"
    df.to_parquet(jalur, index=False)
    return jalur


def test_latih_dan_validasi_terbuka(berkas):
    assert len(periode.muat("latih", berkas)) == 2
    assert len(periode.muat("validasi", berkas)) == 2


def test_periode_tidak_tumpang_tindih(berkas):
    latih = set(periode.muat("latih", berkas)["tanggal"])
    validasi = set(periode.muat("validasi", berkas)["tanggal"])
    with buka_data_uji("memeriksa tumpang tindih"):
        uji = set(periode.muat("uji", berkas)["tanggal"])

    assert latih & validasi == set()
    assert validasi & uji == set()
    assert latih & uji == set()


def test_urutan_kronologis_terjaga(berkas):
    latih = periode.muat("latih", berkas)
    validasi = periode.muat("validasi", berkas)
    with buka_data_uji("memeriksa urutan"):
        uji = periode.muat("uji", berkas)

    assert latih["tanggal"].max() < validasi["tanggal"].min()
    assert validasi["tanggal"].max() < uji["tanggal"].min()


# Inti modul periode: jaminan proposal bagian 5.
def test_data_uji_ditolak_tanpa_izin(berkas):
    with pytest.raises(DataUjiTerkunci, match="bagian 5"):
        periode.muat("uji", berkas)


def test_data_uji_boleh_dengan_izin(berkas):
    with buka_data_uji("evaluasi akhir"):
        assert len(periode.muat("uji", berkas)) == 2


def test_kunci_tertutup_lagi_setelah_blok(berkas):
    with buka_data_uji("evaluasi akhir"):
        periode.muat("uji", berkas)

    with pytest.raises(DataUjiTerkunci):
        periode.muat("uji", berkas)


def test_kunci_tertutup_lagi_walau_terjadi_error(berkas):
    with pytest.raises(ZeroDivisionError), buka_data_uji("sengaja gagal"):
        1 / 0  # noqa: B018

    with pytest.raises(DataUjiTerkunci):
        periode.muat("uji", berkas)


def test_alasan_kosong_ditolak():
    with pytest.raises(ValueError, match="wajib diisi"):
        with buka_data_uji("   "):
            pass


def test_cadangan_terpisah_dari_uji(berkas):
    sisa = periode.cadangan(berkas)

    assert len(sisa) == 1
    assert sisa["tanggal"].iloc[0] == pd.Timestamp("2026-11-25")


def test_ringkasan_tidak_butuh_izin(berkas):
    r = periode.ringkasan(berkas).set_index("bagian")

    assert r.loc["latih", "hari"] == 2
    assert r.loc["uji", "hari"] == 2
    assert r.loc["cadangan", "hari"] == 1


def test_bagian_tidak_dikenal_ditolak(berkas):
    with pytest.raises(ValueError, match="tidak dikenal"):
        periode.muat("besok", berkas)
