"""Model registry sederhana dan aturan promosi (langkah 3.1 dan 3.2).

Setiap run perbandingan dicatat sebagai kandidat. Kandidat hanya menjadi model aktif bila lolos
semua aturan penerimaan; bila tidak, model aktif sebelumnya dipertahankan dan alasannya dicatat
(proposal bagian 6 dan skenario 6.1 c). Dashboard hanya membaca hasil model aktif.

Isi folder registry:
    kandidat/<run_id>.json   satu catatan per kandidat, termasuk keputusan dan alasannya
    aktif.json               penunjuk ke kandidat yang sedang aktif

Penyimpanannya berkas lokal supaya sama untuk Jalur A dan C. Setiap berkas ditulis atomik.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path

from src.evaluation.bandingkan import tulis_json, untuk_dashboard

FOLDER_REGISTRY = Path("artifacts/registry")

# Aturan promosi, ditetapkan 2 Des 2026 sebelum registry dipakai.
# MAE validasi kandidat boleh lebih buruk dari model aktif paling banyak sebesar ini (rupiah).
TOLERANSI_MAE = 1.0
# Prediksi hari berikutnya ditolak bila bergeser sejauh ini atau lebih dari kurs terakhir.
BATAS_LONCATAN = 0.05


def baca_aktif(folder: Path) -> dict | None:
    try:
        return json.loads((folder / "aktif.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def nilai(run: dict, aktif: dict | None) -> list[str]:
    """Daftar alasan penolakan. Daftar kosong berarti kandidat boleh dipromosikan."""
    alasan = []
    metrik = {m["model"]: m for m in run["metrik"]}

    for label, m in metrik.items():
        if m["n_gagal"]:
            alasan.append(f"{label}: {m['n_gagal']} langkah validasi gagal")

    asal = run["prediksi_berikutnya"]["kurs_asal"]
    for label, prediksi in run["prediksi_berikutnya"]["prediksi"].items():
        if prediksi is None or not math.isfinite(prediksi):
            alasan.append(f"{label}: prediksi hari berikutnya tidak terhingga atau kosong")
        elif abs(prediksi / asal - 1) >= BATAS_LONCATAN:
            alasan.append(
                f"{label}: prediksi {prediksi:,.2f} bergeser "
                f"{abs(prediksi / asal - 1):.1%} dari kurs terakhir {asal:,.2f}"
            )

    if aktif is None:
        return alasan

    if run["data"]["n_observasi"] < aktif["n_observasi"]:
        alasan.append(
            f"data menyusut dari {aktif['n_observasi']} ke {run['data']['n_observasi']} observasi"
        )
    for label, mae_aktif in aktif["mae"].items():
        if label not in metrik:
            alasan.append(f"{label}: tidak ada di kandidat")
        elif metrik[label]["MAE"] > mae_aktif + TOLERANSI_MAE:
            alasan.append(
                f"{label}: MAE validasi {metrik[label]['MAE']:.2f} lebih buruk dari "
                f"model aktif {mae_aktif:.2f} lebih dari Rp{TOLERANSI_MAE:g}"
            )
    return alasan


def sudah_dinilai(folder: Path, tanggal_akhir: str, commit: str, latih_prediksi: str) -> bool:
    """Kandidat dari data, kode, dan pilihan latih yang sama sudah dinilai, apa pun keputusannya."""
    kunci = (tanggal_akhir, commit, latih_prediksi)
    for berkas in (folder / "kandidat").glob("*.json"):
        catatan = json.loads(berkas.read_text(encoding="utf-8"))
        if (catatan["tanggal_akhir"], catatan["commit"], catatan["latih_prediksi"]) == kunci:
            return True
    return False


def promosikan(run: dict, folder: Path, dashboard: Path) -> dict:
    """Nilai kandidat, catat keputusannya, dan perbarui dashboard hanya bila lolos."""
    aktif = baca_aktif(folder)
    alasan = nilai(run, aktif)
    catatan = {
        "run_id": run["run_id"],
        "dinilai_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": run["kode"]["commit"],
        "latih_prediksi": run.get("latih_prediksi"),
        "tanggal_akhir": run["data"]["tanggal_akhir"],
        "n_observasi": run["data"]["n_observasi"],
        "sha256_isi": run["data"]["sha256_isi"],
        "mae": {m["model"]: m["MAE"] for m in run["metrik"]},
        "prediksi_berikutnya": run["prediksi_berikutnya"],
        "aktif_sebelumnya": aktif["run_id"] if aktif else None,
        "dipromosikan": not alasan,
        "alasan_tolak": alasan,
    }
    # Dashboard disiapkan sebelum apa pun ditulis, supaya galat di sini tidak meninggalkan
    # catatan setengah jadi.
    isi_dashboard = untuk_dashboard(run) if not alasan else None
    tulis_json(catatan, folder / "kandidat" / f"{run['run_id']}.json")
    if isi_dashboard is not None:
        tulis_json(isi_dashboard, dashboard)
        # Penunjuk ditulis terakhir: model aktif baru resmi setelah dashboard terbarui.
        tulis_json(
            {k: catatan[k] for k in ("run_id", "commit", "tanggal_akhir", "n_observasi", "mae")}
            | {"dipromosikan_utc": catatan["dinilai_utc"]},
            folder / "aktif.json",
        )
    return catatan
