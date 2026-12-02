"""Perbandingan resmi tiga model dan catatan run yang bisa direproduksi (langkah 1.7).

Random walk, ARIMA, dan XGBoost memakai konfigurasi yang sudah dikunci di modulnya
masing-masing, lalu dinilai walk-forward pada tanggal target yang sama. Setiap run menyimpan
parameter, versi data (hash SHA-256 snapshot), commit kode, dan versi pustaka bersama metrik
dan prediksi per langkah.

Prediksi hari kerja berikutnya untuk dashboard memakai model yang dilatih pada seluruh data
yang tersedia, atau hanya sampai `batas_latih_prediksi` bila diberikan. Riwayat terbaru tetap
dipakai sebagai masukan prediksi. Langkah ini tidak memilih parameter apa pun, jadi tidak
menyentuh aturan pemilihan pada proposal bagian 5. Boleh tidaknya data periode uji dipakai
melatih model prediksi harian masih menunggu keputusan tim.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from src.evaluation import periode
from src.evaluation.walk_forward import Peramal, hitung_metrik, jalankan, siapkan
from src.models.arima import REFIT_TIAP as REFIT_ARIMA
from src.models.arima import Arima
from src.models.baseline import RandomWalk
from src.models.xgboost_jisdor import REFIT_TIAP as REFIT_XGBOOST
from src.models.xgboost_jisdor import XGBoostJisdor

FOLDER_RUN = Path("artifacts/runs")
HASIL_DASHBOARD = Path("artifacts/jisdor-demo.json")
PUSTAKA = ("pandas", "numpy", "statsmodels", "xgboost")

# Label pendek dipakai di dashboard. Irama latih ulang mengikuti modul tiap model.
MODEL_RESMI: dict[str, tuple[Callable[[], Peramal], int]] = {
    "Random walk": (RandomWalk, 1),
    "ARIMA": (Arima, REFIT_ARIMA),
    "XGBoost": (XGBoostJisdor, REFIT_XGBOOST),
}


def parameter_model(model: Peramal, refit_tiap: int) -> dict:
    hasil = {"kelas": type(model).__name__, "nama": model.nama, "refit_tiap": refit_tiap}
    if isinstance(model, Arima):
        hasil |= {"orde": list(model.orde), "drift": model.drift}
    if isinstance(model, XGBoostJisdor):
        hasil |= {"set_fitur": model.set_fitur, "fitur": model.fitur, "parameter": model.parameter}
    return hasil


def versi_kode() -> dict:
    # Di runner tanpa git (misalnya Lambda), commit bisa diberikan lewat variabel lingkungan.
    commit = os.environ.get("KODE_COMMIT")
    belum_commit = None
    if commit is None:
        try:
            commit = subprocess.run(
                ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
            ).stdout.strip()
            status = subprocess.run(
                ["git", "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            belum_commit = bool(status.strip())
        except (OSError, subprocess.CalledProcessError):
            commit = "tidak diketahui"
    return {"commit": commit, "ada_perubahan_belum_commit": belum_commit}


def versi_data(data: pd.DataFrame, berkas: Path | None, sumber: str) -> dict:
    hasil = {
        "sumber": sumber,
        "berkas": str(berkas) if berkas else None,
        "sha256": hashlib.sha256(berkas.read_bytes()).hexdigest() if berkas else None,
        # Byte Parquet bisa berbeda antar laptop untuk isi yang sama; hash ini tidak.
        "sha256_isi": hashlib.sha256(
            data[["tanggal", "kurs"]].to_csv(index=False, date_format="%Y-%m-%d").encode()
        ).hexdigest(),
        "n_observasi": int(len(data)),
        "tanggal_awal": data["tanggal"].iat[0].strftime("%Y-%m-%d"),
        "tanggal_akhir": data["tanggal"].iat[-1].strftime("%Y-%m-%d"),
    }
    return hasil


def ke_records(tabel: pd.DataFrame) -> list[dict]:
    # JSON tidak mengenal NaN: prediksi langkah gagal dan durasi tanpa latih menjadi null.
    return tabel.astype(object).where(tabel.notna(), None).to_dict(orient="records")


def bandingkan(
    data: pd.DataFrame,
    bagian: str = "validasi",
    sumber: str = "Bank Indonesia",
    berkas: Path | None = None,
    model_resmi: dict | None = None,
    batas_latih_prediksi: pd.Timestamp | None = None,
) -> dict:
    periode.periksa_izin(bagian)
    data = siapkan(data)
    model_resmi = model_resmi or MODEL_RESMI
    data_latih_prediksi = (
        data if batas_latih_prediksi is None else data.loc[data["tanggal"] <= batas_latih_prediksi]
    )

    langkah, parameter, prediksi_berikutnya = [], {}, {}
    for label, (buat_model, refit_tiap) in model_resmi.items():
        model = buat_model()
        hasil = jalankan(data, model, bagian, refit_tiap=refit_tiap)
        hasil["model"] = label
        langkah.append(hasil)
        parameter[label] = parameter_model(model, refit_tiap)

        # Model terpisah untuk ramalan langsung. Masukan prediksinya selalu riwayat lengkap.
        terkini = buat_model()
        terkini.latih(data_latih_prediksi)
        prediksi_berikutnya[label] = float(terkini.prediksi(data))

    langkah = pd.concat(langkah, ignore_index=True)
    metrik = hitung_metrik(langkah)
    kode = versi_kode()
    waktu = datetime.now(UTC)
    return {
        "run_id": f"{waktu:%Y%m%dT%H%M%SZ}-{kode['commit'][:7]}",
        "waktu_utc": waktu.isoformat(timespec="seconds"),
        "bagian": bagian,
        "kode": kode,
        "data": versi_data(data, berkas, sumber),
        "lingkungan": {"python": platform.python_version()}
        | {nama: version(nama) for nama in PUSTAKA},
        "model": parameter,
        "metrik": ke_records(metrik),
        "prediksi_berikutnya": {
            "tanggal_asal": data["tanggal"].iat[-1].strftime("%Y-%m-%d"),
            "kurs_asal": float(data["kurs"].iat[-1]),
            "dilatih_sampai": data_latih_prediksi["tanggal"].iat[-1].strftime("%Y-%m-%d"),
            "prediksi": prediksi_berikutnya,
        },
        "langkah": ke_records(
            langkah.assign(
                tanggal=langkah["tanggal"].dt.strftime("%Y-%m-%d"),
                tanggal_asal=langkah["tanggal_asal"].dt.strftime("%Y-%m-%d"),
            )
        ),
    }


def untuk_dashboard(run: dict) -> dict:
    """Bentuk JSON yang dibaca dashboard/app.py, ditambah run_id untuk penelusuran."""
    langkah = pd.DataFrame(run["langkah"])
    # Grafik dan metrik memakai tanggal yang sama: tanggal dengan model gagal dikeluarkan.
    gagal = langkah.groupby("tanggal")["gagal"].transform("any")
    langkah = langkah.loc[~gagal]
    riwayat = langkah.pivot(index="tanggal", columns="model", values="prediksi")
    aktual = langkah.drop_duplicates("tanggal").set_index("tanggal")["aktual"]
    riwayat.insert(0, "Aktual", aktual)
    urutan = list(run["model"])
    riwayat = riwayat[["Aktual", *urutan]].reset_index()
    metrik = {m["model"]: {"MAE": m["MAE"], "RMSE": m["RMSE"]} for m in run["metrik"]}
    terkini = run["prediksi_berikutnya"]
    return {
        "run_id": run["run_id"],
        "sumber": run["data"]["sumber"],
        "tanggal_terakhir": terkini["tanggal_asal"],
        "kurs_terakhir": terkini["kurs_asal"],
        "prediksi": terkini["prediksi"],
        "metrik": {label: metrik[label] for label in urutan},
        "validasi": riwayat.to_dict(orient="records"),
    }


def tulis_json(isi: dict, tujuan: Path) -> None:
    # Serialisasi dulu supaya file lama tetap utuh kalau isinya tidak valid (misalnya NaN).
    teks = json.dumps(isi, ensure_ascii=False, allow_nan=False, indent=2)
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=tujuan.parent, delete=False) as tmp:
        sementara = Path(tmp.name)
    try:
        sementara.write_text(teks, encoding="utf-8")
        sementara.replace(tujuan)
    finally:
        sementara.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Bandingkan random walk, ARIMA, dan XGBoost.")
    parser.add_argument("--data", type=Path, default=periode.BERKAS_TERKURASI)
    parser.add_argument("--sumber", default="Bank Indonesia", help="label sumber snapshot")
    parser.add_argument("--bagian", default="validasi", choices=periode.BAGIAN)
    parser.add_argument(
        "--alasan-uji", default="", help="wajib untuk --bagian uji (evaluasi akhir, langkah 1.9)"
    )
    parser.add_argument("--folder-run", type=Path, default=FOLDER_RUN)
    parser.add_argument(
        "--dashboard", type=Path, default=None, help="tulis juga JSON dashboard (hanya validasi)"
    )
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f"Snapshot belum ada di {args.data}. Lihat bagian Demo lokal di README.")
    if args.dashboard and args.bagian != "validasi":
        parser.error("JSON dashboard hanya dibuat dari periode validasi.")

    data = pd.read_parquet(args.data)
    if args.bagian == "uji":
        with periode.buka_data_uji(args.alasan_uji):
            run = bandingkan(data, "uji", args.sumber, args.data)
    else:
        run = bandingkan(data, args.bagian, args.sumber, args.data)

    berkas_run = args.folder_run / f"{run['run_id']}.json"
    tulis_json(run, berkas_run)
    if args.dashboard:
        tulis_json(untuk_dashboard(run), args.dashboard)

    print(pd.DataFrame(run["metrik"]).to_string(index=False))
    print(f"\nRun {run['run_id']} tersimpan di {berkas_run}.")


if __name__ == "__main__":
    main()
