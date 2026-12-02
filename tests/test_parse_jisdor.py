import pandas as pd
import pytest

from src.ingestion.parse_jisdor import DataTidakValid, parse_jisdor_xml, validasi


def bungkus(baris_baris: str) -> str:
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
    xml = bungkus(baris(SELASA, "18204.00") + baris(SENIN, "18223.00"))
    df = parse_jisdor_xml(xml.encode("utf-8"))

    assert list(df["tanggal"].dt.strftime("%Y-%m-%d")) == [SENIN, SELASA]


def test_spasi_di_belakang_mata_uang_dibuang():
    df = parse_jisdor_xml(bungkus(baris(SENIN, "18223.00")))

    assert df["mata_uang"].iloc[0] == "USD"


@pytest.mark.parametrize(
    "xml", [bungkus(""), bungkus("").replace('<NewDataSet xmlns=""></NewDataSet>', "")]
)
def test_rentang_kosong_bukan_error(xml):
    df = parse_jisdor_xml(xml)

    assert df.empty
    assert list(df.columns) == ["tanggal", "kurs"]


@pytest.mark.parametrize("xml", ["<html>Request rejected</html>", "<DataSet />", "<DataSet>"])
def test_respons_keliru_ditolak(xml):
    with pytest.raises(DataTidakValid):
        parse_jisdor_xml(xml)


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
        ("mata uang kosong", baris(SENIN, "18223.00", mata_uang=""), "mata uang"),
        ("beli beda dari jual", baris(SENIN, "18223.00", jual="18999.00"), "beli != jual"),
        ("kurs nol", baris(SENIN, "0.00"), "tidak positif"),
        ("kurs negatif", baris(SENIN, "-18223.00"), "tidak positif"),
        ("kurs tak hingga", baris(SENIN, "Infinity"), "tak hingga"),
        ("tanggal invalid", baris("", "18223.00"), "tanpa tanggal"),
        ("tanggal ganda", baris(SENIN, "18223.00") + baris(SENIN, "18224.00"), "duplikat"),
        ("akhir pekan", baris(SABTU, "18223.00"), "akhir pekan"),
        ("belum waktunya terbit", baris("2026-12-01", "18223.00"), "setelah"),
        ("sebelum JISDOR ada", baris("2013-05-17", "9760.00"), "sebelum JISDOR"),
    ],
)
def test_validasi_menolak_data_mencurigakan(nama, isi, pesan):
    with pytest.raises(DataTidakValid, match=pesan):
        validasi(parse_jisdor_xml(bungkus(isi)), batas_atas=BATAS)
