"""Halaman operasional: waktu pembaruan data, riwayat training, model aktif, hasil evaluasi,
dan status pipeline (proposal bagian 7, langkah 3.5)."""

import os
import sys
from pathlib import Path

import streamlit as st

AKAR = Path(__file__).resolve().parents[2]
# Streamlit hanya menambahkan folder skrip ke sys.path, bukan akar repo.
if str(AKAR) not in sys.path:
    sys.path.insert(0, str(AKAR))

from src.pipeline import operasional as op  # noqa: E402

ARTEFAK = Path(os.getenv("JISDOR_ARTEFAK", str(AKAR / "artifacts")))

st.set_page_config(page_title="Operasional JISDOR", layout="wide")
st.html(
    """
    <style>
    [data-testid="stMainBlockContainer"] {max-width: 1200px; padding: 3.5rem 1.25rem 2rem;}
    [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap: .7rem;}
    [data-testid="stColumn"] [data-testid="stVerticalBlock"] {gap: .25rem;}
    [data-testid="stMetricLabel"] p {font-weight: 600; font-size: 1rem;}
    [data-testid="stMetricValue"] {font-size: 1.6rem; font-weight: 650;}
    [data-testid="stHeading"] h1, [data-testid="stHeading"] h3 {padding: 0;}
    [data-testid="stDivider"] {margin: .3rem 0;}
    </style>
    """
)
st.title("Operasional pipeline")

data = op.baca(ARTEFAK)
if data.status.empty and data.kandidat.empty:
    st.info("Belum ada catatan run. Jalankan alur harian lebih dulu.")
    st.code("uv run python -m src.pipeline.harian", language="bash")
    st.stop()

st.caption("Status alur harian, model aktif, dan riwayat training")
st.divider()

terakhir = data.status.iloc[0] if not data.status.empty else None
pembaruan = op.pembaruan_data_terakhir(data.status)
kolom_run, kolom_data, kolom_model = st.columns(3)

kolom_run.metric(
    "Run terakhir", op.label_status(terakhir["status"]) if terakhir is not None else "–"
)
kolom_run.caption(op.waktu_id(terakhir["waktu"]) if terakhir is not None else "")

kolom_data.metric("Data sampai", op.tanggal_id(op.data_sampai(data.status)))
kolom_data.caption(
    f"Observasi baru terakhir masuk {op.waktu_id(pembaruan['waktu'])}"
    if pembaruan is not None
    else "Belum ada observasi baru sejak catatan dimulai"
)

if data.aktif is not None:
    kolom_model.metric("Model aktif dilatih sampai", op.tanggal_id(data.aktif["tanggal_akhir"]))
    kolom_model.caption(
        f"Run {data.aktif['run_id']} · dipromosikan {op.waktu_id(data.aktif['dipromosikan_utc'])}"
    )
else:
    kolom_model.metric("Model aktif dilatih sampai", "Belum ada")

if terakhir is not None and terakhir["status"] == "gagal":
    beruntun = op.gagal_beruntun(data.status)
    st.error(
        f"Run terakhir gagal di tahap {terakhir['tahap']}"
        + (f", {beruntun} kali berturut-turut" if beruntun > 1 else "")
        + f". {op.teks(terakhir.get('pesan'))} Dashboard tetap menampilkan model aktif terakhir."
    )
elif terakhir is not None and terakhir["status"] == "kandidat ditolak":
    st.warning(
        "Kandidat terakhir tidak dipromosikan: "
        + "; ".join(op.daftar(terakhir.get("alasan_tolak")))
        + ". Model aktif sebelumnya dipertahankan."
    )
if data.berkas_rusak:
    st.warning(f"{len(data.berkas_rusak)} berkas catatan tidak bisa dibaca dan dilewati.")

st.divider()
st.subheader("Hasil evaluasi model aktif")
if data.evaluasi_aktif is not None:
    st.caption("Walk-forward satu hari kerja ke depan, periode validasi 2024–2025")
    st.table(op.tabel_evaluasi(data.evaluasi_aktif), hide_index=True)
else:
    st.caption("Catatan run model aktif tidak ditemukan.")

st.divider()
st.subheader("Riwayat training")
st.caption(
    "Setiap kandidat dinilai dengan aturan promosi. Kandidat yang ditolak tidak mengubah dashboard."
)
riwayat_training = op.tabel_kandidat(data.kandidat, data.aktif)
if riwayat_training.empty:
    st.caption("Belum ada kandidat.")
else:
    st.dataframe(riwayat_training, hide_index=True, width="stretch")

st.divider()
st.subheader("Riwayat run")
st.caption("30 run terakhir alur harian, terbaru di atas")
st.dataframe(op.tabel_status(data.status), hide_index=True, width="stretch")
