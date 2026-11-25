"""Uji parser JISDOR.

XML contoh ditulis inline, bukan di file terpisah, supaya saat membaca test ini terlihat
jelas bentuk data yang sedang diuji — termasuk keanehannya, seperti spasi di belakang
nilai mata uang.
"""

import pandas as pd
import pytest

from src.ingestion.parse_jisdor import DataTidakValid, parse_jisdor_xml, validasi


def bungkus(baris_baris: str) -> str:
    """Bungkus baris <Table> dengan amplop diffgram seperti yang dikirim wsKursBI."""
    return f"""<?xml version="1.0" encoding="utf-8"?>
<DataSet xmlns="http://tempuri.org/">
  <diffgr:diffgram xmlns:msdata="urn:schemas-microsoft-com:xml-msdata"
                   xmlns:diffgr="urn:schemas-microsoft-com:xml-diffgram-v1">
    <NewDataSet xmlns="">{baris_baris}</NewDataSet>
  </diffgr:diffgram>
</DataSet>"""


def baris(tanggal: str, kurs: str, mata_uang: str = "USD ", jual: str | None = None) -> str:
    return f"""
      <Table>
        <id_subkursasing>1</id_subkursasing>
        <lnk_subkursasing>23</lnk_subkursasing>
        <nil_subkursasing>1.00</nil_subkursasing>
        <beli_subkursasing>{kurs}</beli_subkursasing>
        <jual_subkursasing>{jual or kurs}</jual_subkursasing>
        <tgl_subkursasing>{tanggal}T00:00:00+07:00</tgl_subkursasing>
        <mts_subkursasing>{mata_uang}</mts_subkursasing>
      </Table>"""


SENIN, SELASA = "2026-11-23", "2026-11-24"
SABTU = "2026-11-21"
BATAS = pd.Timestamp("2026-11-25")


def test_parse_mengurutkan_menaik():
    """Response datang terbaru-dulu; kita butuh terlama-dulu untuk deret waktu."""
    df = parse_jisdor_xml(bungkus(baris(SELASA, "18204.00") + baris(SENIN, "18223.00")))

    assert list(df["tanggal"].dt.strftime("%Y-%m-%d")) == [SENIN, SELASA]


def test_spasi_di_belakang_mata_uang_dibuang():
    """Nilai aslinya "USD " — tanpa strip, validasi gagal diam-diam."""
    df = parse_jisdor_xml(bungkus(baris(SENIN, "18223.00")))

    assert df["mata_uang"].iloc[0] == "USD"


def test_rentang_kosong_bukan_error():
    """Rentang yang hanya berisi akhir pekan atau hari libur itu sah, bukan kegagalan."""
    df = parse_jisdor_xml(bungkus(""))

    assert df.empty
    assert list(df.columns) == ["tanggal", "kurs"]


def test_validasi_meloloskan_data_wajar():
    df = validasi(
        parse_jisdor_xml(bungkus(baris(SENIN, "18223.00") + baris(SELASA, "18204.00"))),
        batas_atas=BATAS,
    )

    assert len(df) == 2
    assert list(df.columns) == ["tanggal", "kurs"]
    assert df["kurs"].tolist() == [18223.0, 18204.0]


@pytest.mark.parametrize(
    ("nama", "isi", "pesan"),
    [
        ("mata uang salah", baris(SENIN, "18223.00", mata_uang="EUR "), "mata uang"),
        ("beli beda dari jual", baris(SENIN, "18223.00", jual="18999.00"), "beli != jual"),
        ("kurs nol", baris(SENIN, "0.00"), "tidak positif"),
        ("kurs negatif", baris(SENIN, "-18223.00"), "tidak positif"),
        ("tanggal ganda", baris(SENIN, "18223.00") + baris(SENIN, "18224.00"), "duplikat"),
        ("akhir pekan", baris(SABTU, "18223.00"), "akhir pekan"),
        ("belum waktunya terbit", baris("2026-12-01", "18223.00"), "setelah"),
        ("sebelum JISDOR ada", baris("2013-05-17", "9760.00"), "sebelum JISDOR"),
    ],
)
def test_validasi_menolak_data_mencurigakan(nama, isi, pesan):
    """Setiap pemeriksaan di proposal bagian 3.2 harus benar-benar menolak, bukan memperbaiki."""
    with pytest.raises(DataTidakValid, match=pesan):
        validasi(parse_jisdor_xml(bungkus(isi)), batas_atas=BATAS)
