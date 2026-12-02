from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd
from xgboost import XGBRegressor

from src.evaluation.periode import BERKAS_TERKURASI, LATIH_AKHIR, VALIDASI_AKHIR, VALIDASI_AWAL

HASIL_DEMO = Path("artifacts/jisdor-demo.json")
RANDOM_WALK = "Random walk"
XGBOOST = "XGBoost"


def buat_hasil(data: pd.DataFrame, sumber: str) -> dict:
    data = data[["tanggal", "kurs"]].copy()
    data["tanggal"] = pd.to_datetime(data["tanggal"])
    data = data.sort_values("tanggal").reset_index(drop=True)
    tanggal = data["tanggal"]
    kurs = pd.to_numeric(data["kurs"])
    if tanggal.isna().any() or tanggal.duplicated().any():
        raise ValueError("Tanggal JISDOR harus terisi dan unik.")
    if kurs.isna().any() or not np.isfinite(kurs).all() or kurs.le(0).any():
        raise ValueError("Kurs JISDOR harus terisi, positif, dan terbatas.")

    retur = np.log(kurs).diff()
    fitur = pd.DataFrame(
        {
            "retur_terakhir": retur,
            "retur_lag_1": retur.shift(1),
            "retur_lag_2": retur.shift(2),
            "rata_rata_5": retur.rolling(5).mean(),
            "volatilitas_5": retur.rolling(5).std(),
        }
    )
    # Baris fitur berakhir di t. Periode ditentukan oleh tanggal target t+1.
    tanggal_target = tanggal.shift(-1)
    retur_target = retur.shift(-1)
    fitur_lengkap = fitur.notna().all(axis=1)
    latih = fitur_lengkap & tanggal_target.le(LATIH_AKHIR)
    validasi = fitur_lengkap & tanggal_target.between(VALIDASI_AWAL, VALIDASI_AKHIR)
    if latih.sum() < 2 or not validasi.any():
        raise ValueError("Snapshot perlu riwayat hingga 2023 dan observasi validasi 2024–2025.")

    # shortcut: fit sekali untuk demo validasi, ukur biaya sebelum mencoba refit tiap observasi.
    model = XGBRegressor(
        n_estimators=100, max_depth=2, learning_rate=0.05, random_state=42, n_jobs=2
    )
    model.fit(fitur.loc[latih], retur_target.loc[latih])

    aktual = kurs.shift(-1).loc[validasi]
    kurs_asal = kurs.loc[validasi]
    prediksi = {
        RANDOM_WALK: kurs_asal,
        XGBOOST: kurs_asal * np.exp(model.predict(fitur.loc[validasi]).astype(float)),
    }
    riwayat = pd.DataFrame(
        {"tanggal": tanggal_target.loc[validasi].dt.strftime("%Y-%m-%d"), "Aktual": aktual}
    )
    metrik = {}
    for nama, nilai in prediksi.items():
        riwayat[nama] = nilai
        galat = nilai - aktual
        metrik[nama] = {
            "MAE": float(galat.abs().mean()),
            "RMSE": float(np.sqrt(galat.pow(2).mean())),
        }

    kurs_terakhir = float(kurs.iloc[-1])
    retur_berikutnya = float(model.predict(fitur.tail(1))[0])
    return {
        "sumber": sumber,
        "tanggal_terakhir": tanggal.iloc[-1].strftime("%Y-%m-%d"),
        "kurs_terakhir": kurs_terakhir,
        "prediksi": {RANDOM_WALK: kurs_terakhir, XGBOOST: kurs_terakhir * np.exp(retur_berikutnya)},
        "metrik": metrik,
        "validasi": riwayat.to_dict(orient="records"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Jalankan baseline dan XGBoost untuk demo JISDOR.")
    parser.add_argument("--data", type=Path, default=BERKAS_TERKURASI, help="snapshot Parquet")
    parser.add_argument("--output", type=Path, default=HASIL_DEMO, help="hasil JSON dashboard")
    parser.add_argument("--sumber", default="Bank Indonesia", help="label sumber snapshot")
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f"Snapshot belum ada di {args.data}. Lihat bagian Demo lokal di README.")

    try:
        hasil = buat_hasil(pd.read_parquet(args.data), args.sumber)
        isi = json.dumps(hasil, ensure_ascii=False, allow_nan=False, indent=2)
    except (KeyError, ValueError) as error:
        parser.error(f"Snapshot tidak bisa dipakai: {error}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=args.output.parent, delete=False) as tmp:
        berkas_sementara = Path(tmp.name)
    try:
        berkas_sementara.write_text(isi, encoding="utf-8")
        berkas_sementara.replace(args.output)
    finally:
        berkas_sementara.unlink(missing_ok=True)

    print(f"Hasil untuk {len(hasil['validasi'])} observasi validasi tersimpan di {args.output}.")


if __name__ == "__main__":
    main()
