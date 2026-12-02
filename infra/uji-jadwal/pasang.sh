#!/usr/bin/env bash
# Memasang uji ketahanan jadwal: satu Lambda + satu EventBridge schedule tiap jam.
#
# Dipisah jadi skrip supaya bisa diulang kalau gagal di tengah, dan supaya langkahnya
# terdokumentasi — bukan perintah sekali ketik yang hilang dari ingatan.
#
# Pakai:  bash infra/uji-jadwal/pasang.sh
set -euo pipefail

PROFILE="${AWS_PROFILE:-learnerlab}"
REGION="us-east-1"
# Akun dibaca dari kredensial yang aktif, supaya skrip jalan di akun Learner Lab anggota mana pun.
AKUN="$(aws sts get-caller-identity --profile "$PROFILE" --region "$REGION" \
  --query Account --output text)"
ROLE="arn:aws:iam::${AKUN}:role/LabRole"
BUCKET="fx-forecastops-${AKUN}"
FUNGSI="uji-jadwal"
JADWAL="uji-jadwal-tiap-jam"

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ZIP="$(mktemp -d)/fungsi.zip"

echo "==> Akun $AKUN, bucket $BUCKET"
if ! aws s3api head-bucket --bucket "$BUCKET" --profile "$PROFILE" --region "$REGION" 2>/dev/null; then
  echo "    bucket belum ada — membuat"
  aws s3api create-bucket --bucket "$BUCKET" --profile "$PROFILE" --region "$REGION" >/dev/null
fi

echo "==> Membungkus kode"
(cd "$DIR" && zip -q "$ZIP" handler.py)

echo "==> Membuat Lambda '$FUNGSI'"
if aws lambda get-function --function-name "$FUNGSI" \
     --profile "$PROFILE" --region "$REGION" >/dev/null 2>&1; then
  echo "    sudah ada — memperbarui kodenya saja"
  aws lambda update-function-code \
    --function-name "$FUNGSI" --zip-file "fileb://$ZIP" \
    --profile "$PROFILE" --region "$REGION" --no-cli-pager >/dev/null
else
  aws lambda create-function \
    --function-name "$FUNGSI" \
    --runtime python3.11 \
    --role "$ROLE" \
    --handler handler.lambda_handler \
    --zip-file "fileb://$ZIP" \
    --timeout 30 \
    --memory-size 128 \
    --environment "Variables={BUCKET=$BUCKET}" \
    --description "Sekali pakai: menguji apakah jadwal tetap jalan saat sesi lab tutup" \
    --profile "$PROFILE" --region "$REGION" --no-cli-pager >/dev/null
fi

echo "==> Menunggu Lambda siap"
aws lambda wait function-active-v2 \
  --function-name "$FUNGSI" --profile "$PROFILE" --region "$REGION"

echo "==> Membuat schedule '$JADWAL' (tiap 1 jam)"
LAMBDA_ARN="arn:aws:lambda:${REGION}:${AKUN}:function:${FUNGSI}"
if aws scheduler get-schedule --name "$JADWAL" \
     --profile "$PROFILE" --region "$REGION" >/dev/null 2>&1; then
  echo "    sudah ada — dilewati"
else
  aws scheduler create-schedule \
    --name "$JADWAL" \
    --schedule-expression "rate(1 hour)" \
    --flexible-time-window "Mode=OFF" \
    --target "{\"Arn\":\"${LAMBDA_ARN}\",\"RoleArn\":\"${ROLE}\",\"Input\":\"{\\\"sumber\\\":\\\"eventbridge-scheduler\\\"}\"}" \
    --description "Sekali pakai: uji ketahanan jadwal lintas sesi lab" \
    --profile "$PROFILE" --region "$REGION" --no-cli-pager >/dev/null
fi

echo "==> Selesai"
echo "    Lambda   : $FUNGSI"
echo "    Schedule : $JADWAL  (rate 1 hour)"
echo "    Bukti    : s3://$BUCKET/_uji-jadwal/"
