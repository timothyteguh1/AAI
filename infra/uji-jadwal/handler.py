"""Lambda sekali pakai untuk menjawab SATU pertanyaan.

Pertanyaannya: apakah EventBridge Scheduler tetap menembak Lambda ketika sesi AWS Academy
Learner Lab sudah ditutup?

Jawabannya menentukan apakah janji proposal bagian 2.2a — data diperbarui otomatis setiap
hari kerja — bisa dipenuhi di Learner Lab apa adanya (Jalur A), atau pipeline-nya harus
dipindah ke lingkungan lain (Jalur C).

Fungsi ini meninggalkan dua jejak setiap kali dipanggil:

1. Satu baris di CloudWatch Logs
2. Satu object kecil di S3, dinamai menurut waktu pemanggilan

Dua jejak karena keduanya saling menutupi kelemahan. Log CloudWatch gampang dibaca tapi
punya masa simpan. Daftar object S3 lebih kaku tapi jadi bukti yang tidak terbantah: nama
file-nya sendiri adalah timestamp-nya.

HAPUS fungsi ini beserta schedule-nya setelah pertanyaannya terjawab.
"""

import datetime
import json
import os

import boto3

BUCKET = os.environ["BUCKET"]
PREFIKS = "_uji-jadwal"

s3 = boto3.client("s3")


def lambda_handler(event, context):
    sekarang = datetime.datetime.now(datetime.UTC)
    cap_waktu = sekarang.strftime("%Y%m%dT%H%M%SZ")

    catatan = {
        "dipanggil_pada_utc": sekarang.isoformat(),
        "dipanggil_pada_wib": (sekarang + datetime.timedelta(hours=7)).isoformat(),
        "request_id": context.aws_request_id,
        "sumber": event.get("sumber", "tidak diketahui"),
    }

    print(f"UJI-JADWAL ditembak pada {sekarang.isoformat()} UTC — {json.dumps(catatan)}")

    s3.put_object(
        Bucket=BUCKET,
        Key=f"{PREFIKS}/{cap_waktu}.json",
        Body=json.dumps(catatan, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    return catatan
