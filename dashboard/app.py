import json
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

HASIL_DEMO = Path(__file__).resolve().parents[1] / "artifacts/jisdor-demo.json"
BERKAS_HASIL = Path(os.getenv("JISDOR_HASIL", str(HASIL_DEMO)))
BULAN = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()


def rupiah(nilai: float) -> str:
    return f"Rp{nilai:,.2f}".translate(str.maketrans(".,", ",."))


def tanggal_id(nilai: str) -> str:
    tanggal = pd.Timestamp(nilai)
    return f"{tanggal.day} {BULAN[tanggal.month - 1]} {tanggal.year}"


st.set_page_config(page_title="Prediksi JISDOR", layout="wide")
st.html(
    """
    <style>
    [data-testid="stMainBlockContainer"] {
        max-width: 1200px;
        padding: 1.75rem 1.25rem 2rem;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap: .7rem;}
    [data-testid="stColumn"] [data-testid="stVerticalBlock"] {gap: .25rem;}
    [data-testid="stMetricLabel"] p {font-weight: 600; font-size: 1rem;}
    [data-testid="stMetricValue"] {font-size: 2.65rem; font-weight: 650;}
    [data-testid="stHeader"] {display: none;}
    [data-testid="stHeading"] h1 {padding: 0;}
    [data-testid="stHeading"] h3 {padding: 0;}
    [data-testid="stDivider"] {margin: .3rem 0;}
    @media (max-width: 640px) {
        [data-testid="stMainBlockContainer"] {padding-top: 2.75rem;}
        [data-testid="stMetricValue"] {font-size: 1.9rem;}
    }
    </style>
    """
)
st.title("Prediksi JISDOR")

try:
    hasil = json.loads(BERKAS_HASIL.read_text(encoding="utf-8"))
except (OSError, ValueError):
    st.info("Hasil prediksi belum bisa dibaca. Periksa file JSON dari skrip model.")
    if BERKAS_HASIL == HASIL_DEMO:
        st.code("uv run python -m src.models.jisdor", language="bash")
    st.stop()

st.caption(f"{hasil['sumber']} · IDR per USD")
st.divider()
kolom_aktual, kolom_prediksi = st.columns(2)
kolom_aktual.metric("Kurs terakhir", rupiah(hasil["kurs_terakhir"]))
kolom_aktual.caption(tanggal_id(hasil["tanggal_terakhir"]))
st.divider()

st.subheader("Aktual dan prediksi")
pilihan = list(hasil["prediksi"])
model = st.selectbox("Model", pilihan, index=pilihan.index("XGBoost"), width=330)
kolom_prediksi.metric("Prediksi hari kerja berikutnya", rupiah(hasil["prediksi"][model]))
kolom_prediksi.caption(model)

riwayat = pd.DataFrame(hasil["validasi"])
titik = riwayat.tail(60)[["tanggal", "Aktual", model]].rename(columns={model: "Prediksi"})
titik = titik.melt(id_vars="tanggal", var_name="Seri", value_name="Kurs")
titik["Kurs (Rp)"] = titik["Kurs"].map(rupiah)
grafik = (
    alt.Chart(titik)
    .mark_line(strokeWidth=2)
    .encode(
        x=alt.X("tanggal:T", title="Tanggal", axis=alt.Axis(format="%d %b", tickCount=8)),
        y=alt.Y(
            "Kurs:Q",
            title="Kurs (IDR per USD)",
            scale=alt.Scale(zero=False),
            axis=alt.Axis(labelExpr="'Rp' + replace(format(datum.value, ',.0f'), ',', '.')"),
        ),
        color=alt.Color(
            "Seri:N",
            scale=alt.Scale(domain=["Aktual", "Prediksi"], range=["#233d67", "#008778"]),
            legend=alt.Legend(orient="bottom", title=None, offset=10),
        ),
        tooltip=[alt.Tooltip("tanggal:T", title="Tanggal", format="%d-%m-%Y"), "Seri", "Kurs (Rp)"],
    )
    .properties(height=285)
    .configure_view(stroke=None)
    .configure_axis(labelFontSize=12, titleFontSize=12, gridColor="#e0e4e8")
    .configure_axisX(grid=False)
)
st.altair_chart(grafik, width="stretch", theme=None)
st.caption(f"{min(60, len(riwayat))} observasi terakhir dari periode validasi.")

st.divider()
st.subheader("Hasil validasi")
awal, akhir = riwayat["tanggal"].iloc[[0, -1]]
st.caption(f"{tanggal_id(awal)} – {tanggal_id(akhir)} · {len(riwayat)} observasi")
tabel = pd.DataFrame(
    {"Model": nama, "MAE": rupiah(skor["MAE"]), "RMSE": rupiah(skor["RMSE"])}
    for nama, skor in hasil["metrik"].items()
)
st.table(tabel, hide_index=True)
