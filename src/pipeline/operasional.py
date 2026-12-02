"""Data untuk halaman operasional dashboard (langkah 3.5, proposal bagian 7).

Membaca catatan yang ditulis alur harian dan registry: status tiap run di artifacts/status/,
kandidat di artifacts/registry/kandidat/, penunjuk model aktif, dan catatan run lengkap di
artifacts/runs/. Berkas yang rusak dilewati dan dihitung, supaya satu berkas buruk tidak
menjatuhkan seluruh halaman.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ZONA = "Asia/Jakarta"
BULAN = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()


@dataclass
class Operasional:
    status: pd.DataFrame
    kandidat: pd.DataFrame
    aktif: dict | None
    evaluasi_aktif: pd.DataFrame | None
    berkas_rusak: list[str] = field(default_factory=list)


def _baca_folder(folder: Path, rusak: list[str]) -> list[dict]:
    isi = []
    for berkas in sorted(folder.glob("*.json")):
        try:
            # Nama berkas status memuat mikrodetik, jadi ikut dipakai mengurutkan run
            # yang dimulai pada detik yang sama.
            isi.append(json.loads(berkas.read_text(encoding="utf-8")) | {"_berkas": berkas.name})
        except (OSError, ValueError):
            rusak.append(str(berkas))
    return isi


def _waktu(kolom: pd.Series) -> pd.Series:
    return pd.to_datetime(kolom, utc=True, errors="coerce").dt.tz_convert(ZONA)


def baca(artefak: Path) -> Operasional:
    rusak: list[str] = []

    status = pd.DataFrame(_baca_folder(artefak / "status", rusak))
    if not status.empty:
        status["waktu"] = _waktu(status["waktu_mulai_utc"])
        status = status.sort_values(["waktu", "_berkas"], ascending=False, ignore_index=True)

    kandidat = pd.DataFrame(_baca_folder(artefak / "registry" / "kandidat", rusak))
    if not kandidat.empty:
        kandidat["waktu"] = _waktu(kandidat["dinilai_utc"])
        kandidat = kandidat.sort_values(["waktu", "_berkas"], ascending=False, ignore_index=True)

    aktif = None
    berkas_aktif = artefak / "registry" / "aktif.json"
    if berkas_aktif.is_file():
        try:
            aktif = json.loads(berkas_aktif.read_text(encoding="utf-8"))
        except ValueError:
            rusak.append(str(berkas_aktif))

    evaluasi = None
    if aktif is not None:
        berkas_run = artefak / "runs" / f"{aktif['run_id']}.json"
        try:
            evaluasi = pd.DataFrame(json.loads(berkas_run.read_text(encoding="utf-8"))["metrik"])
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError):
            rusak.append(str(berkas_run))

    return Operasional(status, kandidat, aktif, evaluasi, rusak)


def pembaruan_data_terakhir(status: pd.DataFrame) -> pd.Series | None:
    """Run terakhir yang benar-benar menambah observasi baru."""
    if status.empty or "n_observasi_baru" not in status:
        return None
    baru = status.loc[status["n_observasi_baru"].fillna(0) > 0]
    return None if baru.empty else baru.iloc[0]


def gagal_beruntun(status: pd.DataFrame) -> int:
    """Jumlah run gagal berturut-turut sampai run terakhir."""
    jumlah = 0
    for hasil in status.get("status", []):
        if hasil != "gagal":
            break
        jumlah += 1
    return jumlah


def waktu_id(nilai: pd.Timestamp | str | None) -> str:
    if nilai is None or pd.isna(nilai):
        return "–"
    waktu = pd.Timestamp(nilai)
    waktu = waktu.tz_localize(ZONA) if waktu.tzinfo is None else waktu.tz_convert(ZONA)
    return f"{waktu.day} {BULAN[waktu.month - 1]} {waktu.year} {waktu:%H.%M} WIB"


LABEL_STATUS = {
    "berhasil": "Berhasil",
    "gagal": "Gagal",
    "tidak ada data baru": "Tanpa data baru",
    "kandidat ditolak": "Ditolak",
}


def label_status(status: str) -> str:
    return LABEL_STATUS.get(status, str(status).capitalize())


def kosong(nilai) -> bool:
    return nilai is None or (not isinstance(nilai, list | str) and pd.isna(nilai)) or nilai == ""


def teks(nilai) -> str:
    return "" if kosong(nilai) else str(nilai)


def daftar(nilai) -> list:
    return nilai if isinstance(nilai, list) else []


def data_sampai(status: pd.DataFrame) -> str | None:
    """Tanggal observasi terakhir dari run terbaru yang sempat memvalidasi data."""
    if status.empty or "tanggal_terakhir" not in status:
        return None
    ada = status["tanggal_terakhir"].dropna()
    return None if ada.empty else ada.iloc[0]


def tanggal_id(nilai: str | None) -> str:
    if kosong(nilai):
        return "–"
    tanggal = pd.Timestamp(nilai)
    return f"{tanggal.day} {BULAN[tanggal.month - 1]} {tanggal.year}"


def rupiah(nilai: float | None) -> str:
    if nilai is None or pd.isna(nilai):
        return "–"
    return f"Rp{nilai:,.2f}".translate(str.maketrans(".,", ",."))


def tabel_status(status: pd.DataFrame, batas: int = 30) -> pd.DataFrame:
    if status.empty:
        return pd.DataFrame()
    pilih = status.head(batas)
    kosong_ = pd.Series(index=pilih.index, dtype=object)
    pesan = pilih.get("pesan", kosong_)
    tolak = pilih.get("alasan_tolak", kosong_)
    keterangan = [teks(p) or "; ".join(daftar(t)) for p, t in zip(pesan, tolak, strict=True)]
    return pd.DataFrame(
        {
            "Waktu": pilih["waktu"].map(waktu_id),
            "Status": pilih["status"].map(label_status),
            "Tahap": pilih["tahap"],
            "Data sampai": pilih.get("tanggal_terakhir", kosong_).map(tanggal_id),
            "Observasi baru": pilih["n_observasi_baru"].fillna(0).astype(int),
            "Percobaan ambil": pilih["percobaan_ambil"].fillna(0).astype(int),
            "Durasi (detik)": pilih["durasi_detik"].map(
                lambda d: "–" if kosong(d) else f"{d:.1f}".replace(".", ",")
            ),
            "Keterangan": keterangan,
        }
    )


def tabel_kandidat(kandidat: pd.DataFrame, aktif: dict | None, batas: int = 30) -> pd.DataFrame:
    if kandidat.empty:
        return pd.DataFrame()
    pilih = kandidat.head(batas)
    id_aktif = aktif["run_id"] if aktif else None
    tabel = pd.DataFrame(
        {
            "Waktu": pilih["waktu"].map(waktu_id),
            "Run": pilih["run_id"],
            "Data sampai": pilih["tanggal_akhir"].map(tanggal_id),
            "Commit": pilih["commit"].str[:7],
            "Keputusan": [
                "Aktif" if r == id_aktif else "Dipromosikan" if d else "Ditolak"
                for r, d in zip(pilih["run_id"], pilih["dipromosikan"], strict=True)
            ],
            "Alasan ditolak": pilih["alasan_tolak"].map(lambda a: "; ".join(daftar(a))),
        }
    )
    mae = pd.DataFrame(list(pilih["mae"]), index=pilih.index)
    for model in mae:
        tabel[f"MAE {model}"] = mae[model].map(rupiah)
    return tabel


def tabel_evaluasi(evaluasi: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Model": evaluasi["model"],
            "MAE": evaluasi["MAE"].map(rupiah),
            "RMSE": evaluasi["RMSE"].map(rupiah),
            "MAPE": evaluasi["MAPE_persen"].map(lambda v: f"{v:.3f}%".replace(".", ",")),
            "Akurasi arah": evaluasi["akurasi_arah"].map(lambda v: f"{v:.1%}".replace(".", ",")),
            "Tanggal dinilai": evaluasi["n_dinilai"],
            "Langkah gagal": evaluasi["n_gagal"],
        }
    )
