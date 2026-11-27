# Sekali pakai: membuktikan wsKursBI bisa dipanggil dari AWS (proposal 3.1).
# GET biasa ke antarmuka resminya, User-Agent menyebut nama proyek apa adanya.

import json
import urllib.error
import urllib.request

ENDPOINT = "https://www.bi.go.id/biwebservice/wskursbi.asmx/getSubKursJisdor3"
USER_AGENT = "fx-forecastops-id/0.1 (proyek kuliah TF4580)"
BATAS_WAKTU = 30


def lambda_handler(event, context):
    url = f"{ENDPOINT}?mts=USD&startDate=2026-11-17&endDate=2026-11-21"
    permintaan = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

    try:
        with urllib.request.urlopen(permintaan, timeout=BATAS_WAKTU) as respons:
            tubuh = respons.read()
            hasil = {
                "berhasil": True,
                "status": respons.status,
                "tipe_konten": respons.headers.get("Content-Type"),
                "ukuran_byte": len(tubuh),
                # Jumlah <Table> = jumlah hari kerja yang dikembalikan. Kalau 0 padahal
                # status 200, kemungkinan yang kembali halaman penolakan, bukan data.
                "jumlah_baris": tubuh.count(b"<Table "),
                "cuplikan": tubuh[:300].decode("utf-8", errors="replace"),
            }
    except urllib.error.HTTPError as e:
        tubuh = e.read()
        hasil = {
            "berhasil": False,
            "jenis": "HTTPError",
            "status": e.code,
            "cuplikan": tubuh[:300].decode("utf-8", errors="replace"),
        }
    except Exception as e:  # noqa: BLE001 - kita memang ingin tahu kegagalan apa pun
        hasil = {"berhasil": False, "jenis": type(e).__name__, "pesan": str(e)[:300]}

    print(json.dumps(hasil, ensure_ascii=False)[:1500])
    return hasil
