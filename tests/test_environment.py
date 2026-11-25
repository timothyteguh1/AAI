"""Uji bahwa environment punya semua yang dibutuhkan proyek ini.

Test ini sengaja dibuat "bodoh" — tidak menguji logika apa pun, hanya memastikan setiap
pustaka yang dipakai di proposal benar-benar bisa di-import DAN dijalankan. Alasannya: paket
yang berhasil ter-install belum tentu berhasil jalan. Contoh nyata di proyek ini, XGBoost di
macOS ter-install dengan mulus tapi gagal saat import karena OpenMP runtime tidak ada.

Kalau CI atau laptop anggota tim bermasalah, test ini yang pertama memberi tahu di mana
letak masalahnya.
"""

import sys


def test_python_versi_311():
    """Harus 3.11 agar cocok dengan runtime AWS Lambda dan Glue Python Shell."""
    assert sys.version_info[:2] == (3, 11), f"Butuh Python 3.11, dapat {sys.version.split()[0]}"


def test_semua_pustaka_bisa_diimport():
    import boto3  # noqa: F401
    import pandas  # noqa: F401
    import pyarrow  # noqa: F401
    import requests  # noqa: F401
    import sklearn  # noqa: F401
    import statsmodels  # noqa: F401
    import streamlit  # noqa: F401
    import xgboost  # noqa: F401
    import yfinance  # noqa: F401


def test_arima_bisa_fit():
    """Model statistik untuk proposal bagian 4.2."""
    import numpy as np
    import pandas as pd
    from statsmodels.tsa.arima.model import ARIMA

    rng = np.random.default_rng(42)
    log_kurs = pd.Series(np.cumsum(rng.normal(0, 0.003, 300)) + np.log(15_000))
    hasil = ARIMA(log_kurs, order=(1, 1, 1)).fit()

    assert hasil.forecast(steps=1).notna().all()


def test_xgboost_bisa_fit():
    """Model machine learning untuk proposal bagian 4.3.

    Ini yang menangkap masalah libomp di macOS.
    """
    import numpy as np
    import pandas as pd
    from xgboost import XGBRegressor

    rng = np.random.default_rng(42)
    fitur = pd.DataFrame(rng.normal(size=(200, 4)), columns=["lag1", "lag2", "ma5", "vol5"])
    target = rng.normal(size=200)

    model = XGBRegressor(n_estimators=10, max_depth=3, verbosity=0).fit(fitur, target)

    assert model.predict(fitur.head(1)).shape == (1,)


def test_parquet_bisa_baca_tulis(tmp_path):
    """Format penyimpanan dataset terkurasi, proposal bagian 3.2."""
    import pandas as pd

    berkas = tmp_path / "jisdor.parquet"
    asli = pd.DataFrame(
        {
            "tanggal": pd.to_datetime(["2026-11-20", "2026-11-21"]),
            "kurs": [15_850.0, 15_872.5],
        }
    )
    asli.to_parquet(berkas, index=False)

    pd.testing.assert_frame_equal(pd.read_parquet(berkas), asli)
