# Sekali pakai: menguji apakah EventBridge Scheduler tetap memanggil Lambda
# saat sesi Learner Lab tutup. Jawabannya: tidak, karena policy voc-cancel-cred.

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
