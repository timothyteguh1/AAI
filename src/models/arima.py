"""ARIMA pada log JISDOR (proposal bagian 4.2) dan prosedur pemilihan ordenya.

Aturan pemilihan ditetapkan sebelum melihat angka validasi:

1. d dari uji stasioneritas (ADF dan KPSS) pada log kurs periode latih.
2. Grid p, q di {0, 1, 2} dengan dan tanpa drift, diestimasi pada periode latih saja.
   ARIMA(0, d, 0) tanpa drift tidak ikut karena setara random walk (baseline).
   Kandidat yang tidak konvergen di periode latih dibuang.
3. Tiga kandidat AIC terendah dinilai walk-forward pada validasi 2024–2025 dengan
   `REFIT_TIAP` yang sama dengan run yang dilaporkan.
4. Kandidat dengan langkah gagal didiskualifikasi. Pemenang: MAE validasi terendah,
   seri dimenangkan kandidat dengan parameter lebih sedikit.

Data uji tidak dipakai. MAE validasi kandidat terpilih bias ke bawah karena ikut dipakai
memilih; angka yang tidak bias baru didapat di evaluasi akhir (langkah 1.9).
"""

from __future__ import annotations

import argparse
import itertools
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.stattools import adfuller, kpss

from src.evaluation.periode import BERKAS_TERKURASI, LATIH_AKHIR
from src.evaluation.walk_forward import hitung_metrik, jalankan, siapkan

# Satu irama latih ulang untuk pemilihan dan run yang dilaporkan (sekitar sebulan hari kerja).
REFIT_TIAP = 20
P_Q = (0, 1, 2)
JUMLAH_SHORTLIST = 3

# Hasil pemilihan pada snapshot demo, 2 Des 2026 (docs/hasil-arima.md). Dikunci untuk
# evaluasi akhir; ubah hanya dengan menjalankan ulang prosedur di atas.
ORDE_TERPILIH: tuple[int, int, int] = (2, 1, 1)
DRIFT_TERPILIH = False


class Arima:
    """Peramal walk-forward. `latih` mengestimasi parameter, `prediksi` hanya memfilter
    ulang seluruh riwayat terbaru dengan parameter tetap lalu meramal satu langkah."""

    def __init__(self, orde: tuple[int, int, int] = ORDE_TERPILIH, drift: bool = DRIFT_TERPILIH):
        self.orde = tuple(orde)
        self.drift = drift
        self.nama = f"ARIMA{self.orde}" + (" + drift" if drift else "")
        self.hasil_latih = None
        self.n_latih = 0
        self.n_tidak_konvergen = 0

    @staticmethod
    def _log(riwayat: pd.DataFrame) -> np.ndarray:
        # Indeks posisi: urutan hari perdagangan, bukan tanggal kalender.
        return np.log(riwayat["kurs"].to_numpy(dtype=float))

    def latih(self, riwayat: pd.DataFrame) -> None:
        model = ARIMA(self._log(riwayat), order=self.orde, trend="t" if self.drift else "n")
        with warnings.catch_warnings(record=True) as peringatan:
            warnings.simplefilter("always")
            hasil = model.fit()
        self.n_latih += 1
        if not konvergen(hasil, peringatan):
            # Tidak dianggap langkah gagal: parameter tetap dipakai, tapi dihitung.
            self.n_tidak_konvergen += 1
        self.hasil_latih = hasil

    def prediksi(self, riwayat: pd.DataFrame) -> float:
        if self.hasil_latih is None:
            raise RuntimeError("Model belum dilatih.")
        terkini = self.hasil_latih.apply(self._log(riwayat))
        return float(np.exp(terkini.forecast(1)[0]))


def konvergen(hasil, peringatan) -> bool:
    if any(issubclass(p.category, ConvergenceWarning) for p in peringatan):
        return False
    retvals = getattr(hasil, "mle_retvals", None) or {}
    return bool(retvals.get("converged", True))


def jumlah_parameter(orde: tuple[int, int, int], drift: bool) -> int:
    return orde[0] + orde[2] + int(drift)


def uji_stasioneritas(log_kurs: np.ndarray) -> list[dict]:
    baris = []
    for nama, deret in (("level", log_kurs), ("selisih pertama", np.diff(log_kurs))):
        with warnings.catch_warnings():
            # KPSS memberi peringatan saat p-value di luar tabel (batas 0,01 atau 0,1).
            warnings.simplefilter("ignore")
            p_kpss = kpss(deret, regression="c", nlags="auto")[1]
        baris.append(
            {
                "deret": nama,
                "adf_c_p": float(adfuller(deret, regression="c", result_object=False)[1]),
                "adf_ct_p": float(adfuller(deret, regression="ct", result_object=False)[1]),
                "kpss_c_p": float(p_kpss),
            }
        )
    return baris


def tentukan_d(stasioneritas: list[dict], alpha: float = 0.05) -> int:
    # d=0 hanya kalau level lolos kedua uji: ADF menolak akar unit DAN KPSS tidak menolak
    # stasioneritas. Hasil yang bertentangan dianggap belum stasioner.
    level = stasioneritas[0]
    return 0 if level["adf_c_p"] < alpha and level["kpss_c_p"] >= alpha else 1


def kandidat_grid(d: int) -> list[tuple[tuple[int, int, int], bool]]:
    hasil = []
    for p, q, drift in itertools.product(P_Q, P_Q, (False, True)):
        if p == 0 and q == 0 and not drift:
            continue  # setara random walk
        hasil.append(((p, d, q), drift))
    return hasil


def residu_diagnostik(model: Arima, riwayat: pd.DataFrame) -> dict:
    d = model.orde[1]
    # Residu d pertama adalah level itu sendiri dan merusak statistik.
    residu = np.asarray(model.hasil_latih.resid)[d:]
    p_q = model.orde[0] + model.orde[2]
    lags = [10, 20]
    lb = acorr_ljungbox(residu, lags=lags, model_df=p_q)
    lb_kuadrat = acorr_ljungbox(residu**2, lags=lags)
    return {
        "ljung_box_p": {str(lag): float(lb.loc[lag, "lb_pvalue"]) for lag in lags},
        "ljung_box_kuadrat_p": {str(lag): float(lb_kuadrat.loc[lag, "lb_pvalue"]) for lag in lags},
        "n_residu": int(len(residu)),
    }


def pilih_orde(data: pd.DataFrame, jumlah_shortlist: int = JUMLAH_SHORTLIST) -> dict:
    data = siapkan(data)
    latih = data.loc[data["tanggal"] <= LATIH_AKHIR]
    log_latih = np.log(latih["kurs"].to_numpy(dtype=float))

    stasioneritas = uji_stasioneritas(log_latih)
    d = tentukan_d(stasioneritas)

    grid = []
    for orde, drift in kandidat_grid(d):
        model = Arima(orde, drift)
        model.latih(latih)
        grid.append(
            {
                "nama": model.nama,
                "orde": list(orde),
                "drift": drift,
                "k": jumlah_parameter(orde, drift),
                "aic": float(model.hasil_latih.aic),
                "bic": float(model.hasil_latih.bic),
                "konvergen": model.n_tidak_konvergen == 0,
            }
        )
    grid.sort(key=lambda b: b["aic"])
    shortlist = [b for b in grid if b["konvergen"]][:jumlah_shortlist]

    validasi = []
    for kandidat in shortlist:
        model = Arima(tuple(kandidat["orde"]), kandidat["drift"])
        hasil = jalankan(data, model, "validasi", refit_tiap=REFIT_TIAP)
        metrik = hitung_metrik(hasil).iloc[0]
        validasi.append(
            {
                **kandidat,
                "n_langkah": int(metrik["n_langkah"]),
                "n_gagal": int(metrik["n_gagal"]),
                "MAE": float(metrik["MAE"]),
                "RMSE": float(metrik["RMSE"]),
                "MAPE_persen": float(metrik["MAPE_persen"]),
                "akurasi_arah": float(metrik["akurasi_arah"]),
                "n_latih": model.n_latih,
                "n_tidak_konvergen": model.n_tidak_konvergen,
            }
        )

    layak = [v for v in validasi if v["n_gagal"] == 0]
    if not layak:
        raise RuntimeError("Semua kandidat ARIMA punya langkah gagal di validasi.")
    terpilih = min(layak, key=lambda v: (v["MAE"], v["k"]))

    model = Arima(tuple(terpilih["orde"]), terpilih["drift"])
    model.latih(latih)
    return {
        "n_latih": int(len(latih)),
        "stasioneritas": stasioneritas,
        "d": d,
        "refit_tiap": REFIT_TIAP,
        "grid": grid,
        "validasi": validasi,
        "terpilih": {
            "nama": terpilih["nama"],
            "orde": terpilih["orde"],
            "drift": terpilih["drift"],
        },
        "residu_latih": residu_diagnostik(model, latih),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Pilih orde ARIMA dari data latih dan validasi.")
    parser.add_argument("--data", type=Path, default=BERKAS_TERKURASI, help="snapshot Parquet")
    parser.add_argument("--output", type=Path, default=Path("artifacts/arima-pemilihan.json"))
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f"Snapshot belum ada di {args.data}. Lihat bagian Demo lokal di README.")

    hasil = pilih_orde(pd.read_parquet(args.data))
    hasil["data"] = str(args.data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(hasil, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(hasil, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
