"""Alur harian: ambil JISDOR dari Bank Indonesia sampai JSON dashboard (langkah 1.8 dan 2.1).

Satu run mengambil ulang data sejak beberapa hari sebelum tanggal valid terakhir, memvalidasi
respons, menambahkan observasi baru ke snapshot, lalu menjalankan perbandingan resmi tiga model.
Modul ini tidak bergantung pada pemicu, jadi bisa dipanggil dari Lambda, Docker, atau GitHub
Actions. Lihat docs/keputusan-arsitektur.md.

Tiga skenario ketahanan proposal bagian 6.1:
(a) gangguan sementara saat mengambil data dicoba ulang dengan jeda yang makin panjang;
(b) respons yang tidak valid ditolak dan disimpan untuk diperiksa, snapshot tidak berubah;
(c) kegagalan model tidak menimpa JSON dashboard sebelumnya, dan run berikutnya mencoba lagi.
    Kandidat yang berhasil dilatih pun baru tampil di dashboard bila lolos aturan promosi di
    src/pipeline/registry.py; bila tidak, model aktif sebelumnya dipertahankan.
"""

from __future__ import annotations

import argparse
import json
import shutil
import ssl
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import certifi
import pandas as pd

from src.evaluation import periode
from src.evaluation.bandingkan import FOLDER_RUN, bandingkan, tulis_json, versi_kode
from src.ingestion.parse_jisdor import ZONA, DataTidakValid, parse_jisdor_xml, validasi
from src.pipeline.registry import FOLDER_REGISTRY, promosikan, sudah_dinilai

ENDPOINT = "https://www.bi.go.id/biwebservice/wskursbi.asmx/getSubKursJisdor3"
# Nama proyek apa adanya. Tidak menyamar sebagai browser (docs/bi-api-findings.md).
USER_AGENT = "fx-forecastops-id/0.1 (proyek kuliah TF4580)"
BATAS_WAKTU = 30
PERCOBAAN = 3
JEDA_AWAL = 2.0
# Hari kalender yang diambil ulang sebelum tanggal terakhir, untuk memeriksa revisi dari BI.
TUMPANG_TINDIH = 10

SNAPSHOT = Path("data/curated/jisdor-harian.parquet")
FOLDER_MENTAH = Path("data/raw/jisdor")
FOLDER_STATUS = Path("artifacts/status")
HASIL_DASHBOARD = Path("artifacts/jisdor-harian.json")

# Data latih model prediksi harian. Diputuskan 2 Des 2026: "semua", karena proposal bagian 6
# meminta observasi baru yang valid memicu training. Kunci data uji di periode.py tetap
# berlaku untuk evaluasi dan pemilihan parameter. Lihat docs/keputusan-arsitektur.md.
LATIH_PREDIKSI = {"semua": None, "tanpa-uji": periode.VALIDASI_AKHIR}
LATIH_PREDIKSI_BAKU = "semua"


class GagalSementara(Exception):
    """Gangguan yang layak dicoba ulang: batas waktu, jaringan, HTTP 429 atau 5xx."""


class AksesDitolak(Exception):
    """Sumber menolak permintaan atau sertifikatnya tidak bisa diverifikasi. Tidak dicoba ulang."""


# Bundel CA certifi, bukan bawaan sistem: /etc/ssl/cert.pem di macOS belum memuat
# GlobalSign Root R46 yang dipakai bi.go.id. Verifikasi sertifikat tidak pernah dimatikan.
KONTEKS_TLS = ssl.create_default_context(cafile=certifi.where())


def ambil_bi(mulai: date, akhir: date, buka: Callable | None = None) -> bytes:
    url = f"{ENDPOINT}?mts=USD&startDate={mulai:%Y-%m-%d}&endDate={akhir:%Y-%m-%d}"
    permintaan = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    buka = (
        buka or urllib.request.build_opener(urllib.request.HTTPSHandler(context=KONTEKS_TLS)).open
    )
    try:
        with buka(permintaan, timeout=BATAS_WAKTU) as respons:
            return respons.read()
    except urllib.error.HTTPError as error:
        if error.code == 429 or error.code >= 500:
            raise GagalSementara(f"HTTP {error.code}") from error
        raise AksesDitolak(f"HTTP {error.code}") from error
    except urllib.error.URLError as error:
        if isinstance(error.reason, ssl.SSLCertVerificationError):
            raise AksesDitolak(f"sertifikat tidak valid: {error.reason}") from error
        raise GagalSementara(f"URLError: {error.reason}") from error
    except (TimeoutError, ConnectionError) as error:
        raise GagalSementara(f"{type(error).__name__}: {error}") from error


def dengan_coba_ulang(
    fungsi: Callable[[], bytes],
    percobaan: int = PERCOBAAN,
    jeda_awal: float = JEDA_AWAL,
    tidur: Callable[[float], None] = time.sleep,
) -> tuple[bytes, int]:
    for ke in range(1, percobaan + 1):
        try:
            return fungsi(), ke
        except GagalSementara:
            if ke == percobaan:
                raise
            tidur(jeda_awal * 2 ** (ke - 1))
    raise AssertionError("tidak terjangkau")


def gabungkan(lama: pd.DataFrame, baru: pd.DataFrame, mulai: pd.Timestamp) -> pd.DataFrame:
    """Tambahkan observasi sesudah tanggal terakhir. Rentang yang tumpang-tindih harus identik.

    Respons kosong untuk rentang yang memuat tanggal tersimpan juga ditolak: BI tidak pernah
    menghapus kurs yang sudah terbit, jadi itu tanda ada yang salah di sisi sumber.
    """
    lama = lama.sort_values("tanggal", ignore_index=True)
    terakhir = lama["tanggal"].max()
    jendela_lama = lama.loc[lama["tanggal"].between(mulai, terakhir)].set_index("tanggal")["kurs"]
    jendela_baru = baru.loc[baru["tanggal"].between(mulai, terakhir)].set_index("tanggal")["kurs"]

    masalah = []
    if hilang := sorted(set(jendela_lama.index) - set(jendela_baru.index)):
        masalah.append(f"tanggal tersimpan tidak ada di respons: {_daftar(hilang)}")
    if tambahan := sorted(set(jendela_baru.index) - set(jendela_lama.index)):
        masalah.append(f"tanggal lama yang belum tersimpan: {_daftar(tambahan)}")
    sama = jendela_lama.index.intersection(jendela_baru.index)
    if beda := [t for t in sama if jendela_lama[t] != jendela_baru[t]]:
        masalah.append(f"kurs berbeda dari yang tersimpan: {_daftar(beda)}")
    if masalah:
        raise DataTidakValid("; ".join(masalah))

    tambah = baru.loc[baru["tanggal"] > terakhir, ["tanggal", "kurs"]]
    hasil = pd.concat([lama[["tanggal", "kurs"]], tambah], ignore_index=True)
    return hasil.astype({"tanggal": lama["tanggal"].dtype, "kurs": "float64"})


def _daftar(tanggal: list[pd.Timestamp]) -> str:
    return ", ".join(t.strftime("%Y-%m-%d") for t in tanggal)


def tulis_parquet(data: pd.DataFrame, tujuan: Path) -> None:
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=tujuan.parent, suffix=".parquet", delete=False) as tmp:
        sementara = Path(tmp.name)
    try:
        data.to_parquet(sementara, index=False)
        sementara.replace(tujuan)
    finally:
        sementara.unlink(missing_ok=True)


def jalankan_harian(
    latih_prediksi: str = LATIH_PREDIKSI_BAKU,
    snapshot: Path = SNAPSHOT,
    dashboard: Path = HASIL_DASHBOARD,
    folder_run: Path = FOLDER_RUN,
    folder_mentah: Path = FOLDER_MENTAH,
    folder_status: Path = FOLDER_STATUS,
    folder_registry: Path = FOLDER_REGISTRY,
    sumber: str = "Bank Indonesia",
    ambil: Callable[[date, date], bytes] = ambil_bi,
    hari_ini: date | None = None,
    tidur: Callable[[float], None] = time.sleep,
    model_resmi: dict | None = None,
) -> dict:
    if latih_prediksi not in LATIH_PREDIKSI:
        raise ValueError(f"latih_prediksi harus salah satu dari {sorted(LATIH_PREDIKSI)}")
    mulai_run = datetime.now(UTC)
    hari_ini = hari_ini or pd.Timestamp.now(tz=ZONA).date()
    status = {
        "waktu_mulai_utc": mulai_run.isoformat(timespec="seconds"),
        "snapshot": str(snapshot),
        "latih_prediksi": latih_prediksi,
        "status": "gagal",
        "tahap": "snapshot",
        "percobaan_ambil": 0,
        "n_observasi_baru": 0,
        "run_id": None,
        "dipromosikan": None,
        "alasan_tolak": [],
        "pesan": None,
    }

    try:
        lama = pd.read_parquet(snapshot)
        terakhir = lama["tanggal"].max()
        mulai = terakhir - pd.Timedelta(days=TUMPANG_TINDIH)
        status["tanggal_terakhir_sebelum"] = terakhir.strftime("%Y-%m-%d")

        status["tahap"] = "ambil"

        def ambil_tercatat() -> bytes:
            status["percobaan_ambil"] += 1
            return ambil(mulai.date(), hari_ini)

        mentah, _ = dengan_coba_ulang(ambil_tercatat, tidur=tidur)

        # Respons selalu disimpan, termasuk yang nanti ditolak, sebagai bukti pemeriksaan.
        status["tahap"] = "validasi"
        berkas_mentah = folder_mentah / f"{mulai_run:%Y%m%dT%H%M%SZ}.xml"
        berkas_mentah.parent.mkdir(parents=True, exist_ok=True)
        berkas_mentah.write_bytes(mentah)
        status["berkas_mentah"] = str(berkas_mentah)

        baru = validasi(parse_jisdor_xml(mentah), batas_atas=pd.Timestamp(hari_ini))
        data = gabungkan(lama, baru, mulai)
        status["n_observasi_baru"] = len(data) - len(lama)
        if status["n_observasi_baru"]:
            tulis_parquet(data, snapshot)
        status["tanggal_terakhir"] = data["tanggal"].iat[-1].strftime("%Y-%m-%d")

        # Dilatih ulang bila ada data baru atau kode berubah. Model yang gagal kemarin tidak
        # meninggalkan kandidat, jadi dicoba lagi hari ini walaupun tidak ada data baru.
        status["tahap"] = "model"
        if sudah_dinilai(
            folder_registry, status["tanggal_terakhir"], versi_kode()["commit"], latih_prediksi
        ):
            status["status"] = "tidak ada data baru"
            return status

        run = bandingkan(
            data,
            "validasi",
            sumber,
            snapshot,
            model_resmi=model_resmi,
            batas_latih_prediksi=LATIH_PREDIKSI[latih_prediksi],
        )
        run["latih_prediksi"] = latih_prediksi
        tulis_json(run, folder_run / f"{run['run_id']}.json")
        status["run_id"] = run["run_id"]

        status["tahap"] = "promosi"
        keputusan = promosikan(run, folder_registry, dashboard)
        status["dipromosikan"] = keputusan["dipromosikan"]
        status["alasan_tolak"] = keputusan["alasan_tolak"]
        status["status"] = "berhasil" if keputusan["dipromosikan"] else "kandidat ditolak"
        return status
    except Exception as error:  # noqa: BLE001 - setiap kegagalan dicatat di status run
        status["pesan"] = f"{type(error).__name__}: {error}"
        return status
    finally:
        selesai = datetime.now(UTC)
        status["durasi_detik"] = round((selesai - mulai_run).total_seconds(), 2)
        tulis_json(status, folder_status / f"{mulai_run:%Y%m%dT%H%M%S%fZ}.json")


def cek_sumber(
    hari_ini: date | None = None,
    ambil: Callable[[date, date], bytes] = ambil_bi,
    tidur: Callable[[float], None] = time.sleep,
) -> dict:
    """Uji akses API BI dari lingkungan ini tanpa menulis apa pun (bukti untuk langkah 2.0)."""
    hari_ini = hari_ini or pd.Timestamp.now(tz=ZONA).date()
    mulai = hari_ini - pd.Timedelta(days=TUMPANG_TINDIH)
    hasil = {"rentang": f"{mulai:%Y-%m-%d}/{hari_ini:%Y-%m-%d}", "berhasil": False}
    try:
        mentah, hasil["percobaan"] = dengan_coba_ulang(lambda: ambil(mulai, hari_ini), tidur=tidur)
        data = validasi(parse_jisdor_xml(mentah), batas_atas=pd.Timestamp(hari_ini))
        hasil |= {"berhasil": not data.empty, "n_baris": len(data)}
        if not data.empty:
            hasil |= {
                "tanggal_terakhir": data["tanggal"].iat[-1].strftime("%Y-%m-%d"),
                "kurs_terakhir": float(data["kurs"].iat[-1]),
            }
    except Exception as error:  # noqa: BLE001 - hasil uji harus selalu tercetak
        hasil["pesan"] = f"{type(error).__name__}: {error}"
    return hasil


def main() -> None:
    parser = argparse.ArgumentParser(description="Alur harian JISDOR: ambil, validasi, model.")
    parser.add_argument(
        "--latih-prediksi",
        default=LATIH_PREDIKSI_BAKU,
        choices=sorted(LATIH_PREDIKSI),
        help="data latih model prediksi harian (baku: semua)",
    )
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    parser.add_argument(
        "--benih",
        type=Path,
        default=None,
        help="salin snapshot ini sebagai titik awal bila --snapshot belum ada",
    )
    parser.add_argument("--sumber", default="Bank Indonesia", help="label sumber untuk dashboard")
    parser.add_argument("--dashboard", type=Path, default=HASIL_DASHBOARD)
    parser.add_argument("--registry", type=Path, default=FOLDER_REGISTRY)
    parser.add_argument(
        "--cek-sumber",
        action="store_true",
        help="hanya uji akses API BI dari lingkungan ini, tanpa menulis apa pun",
    )
    args = parser.parse_args()

    if args.cek_sumber:
        hasil = cek_sumber()
        print(json.dumps(hasil, ensure_ascii=False, indent=2))
        sys.exit(0 if hasil["berhasil"] else 1)

    if not args.snapshot.is_file():
        if args.benih is None or not args.benih.is_file():
            parser.error(f"Snapshot {args.snapshot} belum ada. Beri --benih untuk titik awal.")
        if args.benih.resolve() == args.snapshot.resolve():
            parser.error("--benih dan --snapshot harus berbeda.")
        args.snapshot.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(args.benih, args.snapshot)

    status = jalankan_harian(
        args.latih_prediksi,
        args.snapshot,
        args.dashboard,
        folder_registry=args.registry,
        sumber=args.sumber,
    )
    print(json.dumps(status, ensure_ascii=False, indent=2))
    sys.exit(0 if status["status"] != "gagal" else 1)


if __name__ == "__main__":
    main()
