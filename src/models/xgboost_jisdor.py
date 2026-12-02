"""XGBoost walk-forward untuk JISDOR (proposal bagian 4.3) dan pencarian hiperparameternya.

Model memprediksi log return observasi berikutnya dari fitur `src/features/jisdor.py`, lalu
mengubahnya menjadi kurs dengan kurs terakhir. Setiap latih ulang memakai seluruh riwayat
yang sudah terbit (jendela membesar).

Aturan pemilihan ditetapkan sebelum melihat angka validasi:

1. Grid terbatas (proposal bagian 5): set fitur {demo 5, lengkap 9} x max_depth {2, 3}
   x n_estimators {100, 300} x learning_rate {0.03, 0.1}. Jumlah pohon dipilih lewat
   validasi, bukan early stopping pada data uji.
2. Semua kandidat dinilai walk-forward pada validasi 2024–2025 dengan `REFIT_TIAP` yang
   sama dengan ARIMA dan run yang dilaporkan.
3. Kandidat dengan langkah gagal didiskualifikasi. Pemenang: MAE validasi terendah, seri
   dimenangkan model yang lebih sederhana (fitur lebih sedikit, lalu pohon lebih dangkal,
   lalu pohon lebih sedikit).

MAE validasi kandidat terpilih bias ke bawah karena 16 kandidat dibandingkan pada data yang
sama; angka yang tidak bias baru didapat di evaluasi akhir (langkah 1.9).
"""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from xgboost import XGBRegressor

from src.evaluation.periode import BERKAS_TERKURASI
from src.evaluation.walk_forward import hitung_metrik, jalankan, siapkan
from src.features.jisdor import FITUR_DEMO, KOLOM_FITUR, buat_fitur

REFIT_TIAP = 20
SET_FITUR = {"demo": FITUR_DEMO, "lengkap": KOLOM_FITUR}
GRID = {
    "max_depth": (2, 3),
    "n_estimators": (100, 300),
    "learning_rate": (0.03, 0.1),
}
PARAMETER_TETAP = {"random_state": 42, "n_jobs": 2}

# Hasil pemilihan pada snapshot demo, 2 Des 2026 (docs/hasil-xgboost.md). Dikunci untuk
# evaluasi akhir; ubah hanya dengan menjalankan ulang prosedur di atas.
SET_FITUR_TERPILIH = "lengkap"
PARAMETER_TERPILIH = {"max_depth": 2, "n_estimators": 100, "learning_rate": 0.03}


class XGBoostJisdor:
    def __init__(
        self,
        set_fitur: str = SET_FITUR_TERPILIH,
        parameter: dict | None = None,
    ):
        self.set_fitur = set_fitur
        self.fitur = SET_FITUR[set_fitur]
        self.parameter = dict(PARAMETER_TERPILIH if parameter is None else parameter)
        p = self.parameter
        self.nama = (
            f"XGBoost {set_fitur} d{p['max_depth']} n{p['n_estimators']} lr{p['learning_rate']}"
        )
        self.model: XGBRegressor | None = None
        self.n_baris_latih = 0

    def latih(self, riwayat: pd.DataFrame) -> None:
        fitur = buat_fitur(riwayat)[self.fitur]
        # Target baris t adalah log return t+1; baris terakhir belum punya target.
        target = np.log(riwayat["kurs"].astype(float)).diff().shift(-1)
        terpakai = fitur.notna().all(axis=1) & target.notna()
        if terpakai.sum() < 2:
            raise ValueError("Riwayat terlalu pendek untuk melatih XGBoost.")
        model = XGBRegressor(**self.parameter, **PARAMETER_TETAP)
        model.fit(fitur.loc[terpakai], target.loc[terpakai])
        self.model = model
        self.n_baris_latih = int(terpakai.sum())

    def prediksi(self, riwayat: pd.DataFrame) -> float:
        if self.model is None:
            raise RuntimeError("Model belum dilatih.")
        terakhir = buat_fitur(riwayat)[self.fitur].tail(1)
        if terakhir.isna().any(axis=None):
            raise ValueError("Fitur baris terakhir belum lengkap.")
        retur = float(self.model.predict(terakhir)[0])
        return float(riwayat["kurs"].iat[-1]) * float(np.exp(retur))


def kandidat_grid() -> list[tuple[str, dict]]:
    kunci = list(GRID)
    return [
        (set_fitur, dict(zip(kunci, nilai, strict=True)))
        for set_fitur in SET_FITUR
        for nilai in itertools.product(*(GRID[k] for k in kunci))
    ]


def kesederhanaan(set_fitur: str, parameter: dict) -> tuple:
    return (len(SET_FITUR[set_fitur]), parameter["max_depth"], parameter["n_estimators"])


def pilih_hiperparameter(data: pd.DataFrame, kandidat: list | None = None) -> dict:
    data = siapkan(data)
    validasi = []
    for set_fitur, parameter in kandidat or kandidat_grid():
        model = XGBoostJisdor(set_fitur, parameter)
        hasil = jalankan(data, model, "validasi", refit_tiap=REFIT_TIAP)
        metrik = hitung_metrik(hasil).iloc[0]
        validasi.append(
            {
                "nama": model.nama,
                "set_fitur": set_fitur,
                "parameter": parameter,
                "n_langkah": int(metrik["n_langkah"]),
                "n_gagal": int(metrik["n_gagal"]),
                "MAE": float(metrik["MAE"]),
                "RMSE": float(metrik["RMSE"]),
                "MAPE_persen": float(metrik["MAPE_persen"]),
                "akurasi_arah": float(metrik["akurasi_arah"]),
                "n_latih": int(metrik["n_latih"]),
                "durasi_latih_detik": float(metrik["durasi_latih_detik"]),
            }
        )

    layak = [v for v in validasi if v["n_gagal"] == 0]
    if not layak:
        raise RuntimeError("Semua kandidat XGBoost punya langkah gagal di validasi.")
    terpilih = min(layak, key=lambda v: (v["MAE"], kesederhanaan(v["set_fitur"], v["parameter"])))
    validasi.sort(key=lambda v: v["MAE"])
    return {
        "refit_tiap": REFIT_TIAP,
        "validasi": validasi,
        "terpilih": {
            "nama": terpilih["nama"],
            "set_fitur": terpilih["set_fitur"],
            "parameter": terpilih["parameter"],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Pilih hiperparameter XGBoost dari validasi.")
    parser.add_argument("--data", type=Path, default=BERKAS_TERKURASI, help="snapshot Parquet")
    parser.add_argument("--output", type=Path, default=Path("artifacts/xgboost-pemilihan.json"))
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f"Snapshot belum ada di {args.data}. Lihat bagian Demo lokal di README.")

    hasil = pilih_hiperparameter(pd.read_parquet(args.data))
    hasil["data"] = str(args.data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(hasil, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(hasil, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
