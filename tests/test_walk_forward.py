import numpy as np
import pandas as pd
import pytest

from src.evaluation import periode
from src.evaluation.walk_forward import SemuaLangkahGagal, arah, hitung_metrik, jalankan
from src.models.baseline import RandomWalk


@pytest.fixture
def data():
    # Hari kerja Okt 2023–Mar 2024 tanpa 1 Jan (libur), plus dua observasi uji 2026.
    tanggal = pd.bdate_range("2023-10-02", "2024-03-29").difference([pd.Timestamp("2024-01-01")])
    kurs = 15_500 + 60 * np.sin(np.arange(len(tanggal)) / 3)
    df = pd.DataFrame({"tanggal": tanggal, "kurs": kurs})
    uji = pd.DataFrame(
        {"tanggal": pd.to_datetime(["2026-01-02", "2026-01-05"]), "kurs": [16_200.0, 16_250.0]}
    )
    return pd.concat([df, uji], ignore_index=True)


def target_validasi(data):
    return data.loc[data["tanggal"].between("2024-01-01", "2025-12-31"), "tanggal"]


class RataRata:
    nama = "Rata-rata"

    def latih(self, riwayat):
        pass

    def prediksi(self, riwayat):
        return float(riwayat["kurs"].mean())


class Pengintai:
    nama = "Pengintai"

    def __init__(self):
        self.dilihat = []
        self.jumlah_latih = 0

    def latih(self, riwayat):
        self.jumlah_latih += 1

    def prediksi(self, riwayat):
        self.dilihat.append(riwayat["tanggal"].max())
        return float(riwayat["kurs"].iloc[-1])


class GagalSekali:
    nama = "Gagal sekali"

    def __init__(self, panjang_gagal):
        self.panjang_gagal = panjang_gagal

    def latih(self, riwayat):
        pass

    def prediksi(self, riwayat):
        if len(riwayat) == self.panjang_gagal:
            raise RuntimeError("sengaja")
        return float(riwayat["kurs"].iloc[-1]) + 1


def test_random_walk_memakai_kurs_terakhir_sebelum_target(data):
    hasil = jalankan(data, RandomWalk())
    target = target_validasi(data)

    assert list(hasil["tanggal"]) == list(target)
    assert hasil["tanggal_asal"].iat[0] == data.loc[data["tanggal"] < "2024", "tanggal"].iat[-1]
    assert (hasil["tanggal_asal"] < hasil["tanggal"]).all()
    assert (hasil["prediksi"] == hasil["kurs_asal"]).all()
    assert hasil["aktual"].iat[0] == data.loc[data["tanggal"] == target.iat[0], "kurs"].iat[0]
    assert not hasil["gagal"].any()


def test_model_tidak_pernah_melihat_tanggal_target(data):
    pengintai = Pengintai()
    hasil = jalankan(data, pengintai)

    dilihat = pd.Series(pengintai.dilihat)
    assert (dilihat.to_numpy() == hasil["tanggal_asal"].to_numpy()).all()
    assert (dilihat.to_numpy() < hasil["tanggal"].to_numpy()).all()


def test_mengubah_kurs_masa_depan_tidak_mengubah_prediksi_sebelumnya(data):
    awal = jalankan(data, RataRata())
    titik = pd.Timestamp("2024-02-15")
    diubah = data.copy()
    diubah.loc[diubah["tanggal"] == titik, "kurs"] += 5_000
    akhir = jalankan(diubah, RataRata())

    sebelum = awal["tanggal"] <= titik
    assert awal.loc[sebelum, "prediksi"].equals(akhir.loc[sebelum, "prediksi"])
    assert not awal.loc[~sebelum, "prediksi"].equals(akhir.loc[~sebelum, "prediksi"])


def test_jumlah_latih_mengikuti_refit_tiap(data):
    pengintai = Pengintai()
    hasil = jalankan(data, pengintai, refit_tiap=10)

    n = len(hasil)
    assert pengintai.jumlah_latih == -(-n // 10)
    assert list(np.flatnonzero(hasil["dilatih"])) == list(range(0, n, 10))
    assert hasil.loc[hasil["dilatih"], "durasi_latih_detik"].ge(0).all()
    assert hasil.loc[~hasil["dilatih"], "durasi_latih_detik"].isna().all()


def test_refit_tiap_kurang_dari_satu_ditolak(data):
    with pytest.raises(ValueError, match="refit_tiap"):
        jalankan(data, RandomWalk(), refit_tiap=0)


def test_data_uji_terkunci_tanpa_izin(data):
    with pytest.raises(periode.DataUjiTerkunci):
        jalankan(data, RandomWalk(), bagian="uji")

    with periode.buka_data_uji("tes kerangka walk-forward"):
        hasil = jalankan(data, RandomWalk(), bagian="uji")
    assert list(hasil["tanggal"]) == list(pd.to_datetime(["2026-01-02", "2026-01-05"]))
    assert hasil["tanggal_asal"].iat[0] == pd.Timestamp("2024-03-29")


def test_langkah_gagal_dicatat_dan_dikeluarkan_dari_metrik(data):
    panjang_gagal = int((data["tanggal"] < "2024-02-01").sum())
    gagal = jalankan(data, GagalSekali(panjang_gagal))
    rw = jalankan(data, RandomWalk())

    assert gagal["gagal"].sum() == 1
    assert "sengaja" in gagal.loc[gagal["gagal"], "pesan"].iat[0]
    assert gagal.loc[gagal["gagal"], "tanggal"].iat[0] == pd.Timestamp("2024-02-01")

    metrik = hitung_metrik(pd.concat([rw, gagal])).set_index("model")
    n = len(rw)
    assert metrik.loc["Random walk", "n_langkah"] == n
    assert metrik.loc["Gagal sekali", "n_gagal"] == 1
    assert metrik.loc["Random walk", "n_dinilai"] == n - 1
    assert metrik.loc["Gagal sekali", "n_dinilai"] == n - 1

    bersama = rw.loc[rw["tanggal"] != pd.Timestamp("2024-02-01")]
    galat = bersama["prediksi"] - bersama["aktual"]
    assert metrik.loc["Random walk", "MAE"] == pytest.approx(galat.abs().mean())
    assert metrik.loc["Random walk", "RMSE"] == pytest.approx(np.sqrt(galat.pow(2).mean()))


def test_prediksi_tidak_valid_dicatat_sebagai_gagal(data):
    class Nol(RandomWalk):
        nama = "Nol"

        def prediksi(self, riwayat):
            return 0.0 if len(riwayat) % 2 else float(riwayat["kurs"].iloc[-1])

    hasil = jalankan(data, Nol())
    assert hasil["gagal"].any() and not hasil["gagal"].all()
    assert hasil.loc[hasil["gagal"], "pesan"].str.contains("tidak valid").all()


def test_semua_langkah_gagal_menghentikan_run(data):
    class Rusak(RandomWalk):
        nama = "Rusak"

        def latih(self, riwayat):
            raise RuntimeError("bug model")

    with pytest.raises(SemuaLangkahGagal, match="bug model"):
        jalankan(data, Rusak())


def test_latih_gagal_dicoba_lagi_di_langkah_berikutnya(data):
    class LatihGagalSekali(RandomWalk):
        nama = "Latih gagal sekali"

        def __init__(self):
            self.percobaan = 0

        def latih(self, riwayat):
            self.percobaan += 1
            if self.percobaan == 1:
                raise RuntimeError("latih gagal")

    model = LatihGagalSekali()
    hasil = jalankan(data, model, refit_tiap=100)
    assert hasil["gagal"].iat[0] and not hasil["gagal"].iat[1]
    assert hasil["dilatih"].iat[1]
    assert model.percobaan == 2


def test_metrik_menolak_tanggal_yang_berbeda(data):
    rw = jalankan(data, RandomWalk())
    lain = jalankan(data, RataRata()).iloc[1:]
    with pytest.raises(ValueError, match="tanggal target yang sama"):
        hitung_metrik(pd.concat([rw, lain]))


def test_akurasi_arah_tiga_kategori():
    assert list(arah(pd.Series([5.0, -2.0, 0.0]))) == ["naik", "turun", "tetap"]

    hasil = pd.DataFrame(
        {
            "model": "M",
            "tanggal": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]),
            "kurs_asal": [100.0, 100.0, 100.0, 100.0],
            "aktual": [101.0, 99.0, 100.0, 102.0],
            "prediksi": [102.0, 98.0, 100.0, 99.0],
            "gagal": False,
            "dilatih": False,
            "durasi_latih_detik": np.nan,
        }
    )
    metrik = hitung_metrik(hasil).iloc[0]
    assert metrik["akurasi_arah"] == pytest.approx(0.75)
    assert metrik["MAPE_persen"] == pytest.approx(np.mean([1 / 101, 1 / 99, 0, 3 / 102]) * 100)


def test_random_walk_akurasi_arah_sama_dengan_proporsi_tetap(data):
    hasil = jalankan(data, RandomWalk())
    # Kurs dibulatkan ke rupiah seperti JISDOR, lalu tiga hari dibuat tidak berubah.
    hasil[["aktual", "kurs_asal", "prediksi"]] = hasil[["aktual", "kurs_asal", "prediksi"]].round()
    hasil.loc[hasil.index[:3], "aktual"] = hasil.loc[hasil.index[:3], "kurs_asal"]
    tetap = (hasil["aktual"] == hasil["kurs_asal"]).mean()
    metrik = hitung_metrik(hasil).iloc[0]
    assert tetap >= 3 / len(hasil)
    assert metrik["akurasi_arah"] == pytest.approx(tetap)


def test_periksa_izin_menolak_bagian_tidak_dikenal():
    with pytest.raises(ValueError, match="tidak dikenal"):
        periode.periksa_izin("besok")
    periode.periksa_izin("validasi")


def test_perubahan_di_bawah_setengah_rupiah_dihitung_tetap():
    # Prediksi 16782,00001 dari asal 16782 tidak mengubah kurs yang terbit (rupiah bulat).
    assert list(arah(pd.Series([0.00001, -0.3, 0.5, -0.5, 0.49]))) == [
        "tetap",
        "tetap",
        "naik",
        "turun",
        "tetap",
    ]
    assert list(arah(pd.Series([0.00001]), toleransi=0.0)) == ["naik"]
