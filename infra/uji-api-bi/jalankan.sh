#!/usr/bin/env bash
# Uji sekali pakai: apakah Lambda bisa GET API JISDOR Bank Indonesia (proposal 3.1, langkah 2.0).
# Membuat Lambda, memanggilnya sekali, mencetak hasilnya, lalu menghapus Lambda-nya lagi.
#
# Pakai:  bash infra/uji-api-bi/jalankan.sh
set -euo pipefail

PROFILE="${AWS_PROFILE:-learnerlab}"
REGION="us-east-1"
AKUN="$(aws sts get-caller-identity --profile "$PROFILE" --region "$REGION" \
  --query Account --output text)"
ROLE="arn:aws:iam::${AKUN}:role/LabRole"
FUNGSI="uji-api-bi"
export AWS_PAGER=""

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SEMENTARA="$(mktemp -d)"
trap 'rm -rf "$SEMENTARA"; aws lambda delete-function --function-name "$FUNGSI" \
  --profile "$PROFILE" --region "$REGION" 2>/dev/null && echo "==> Lambda $FUNGSI dihapus"' EXIT

echo "==> Akun $AKUN: membuat Lambda $FUNGSI"
(cd "$DIR" && zip -q "$SEMENTARA/fungsi.zip" handler.py)
aws lambda create-function \
  --function-name "$FUNGSI" \
  --runtime python3.11 \
  --role "$ROLE" \
  --handler handler.lambda_handler \
  --zip-file "fileb://$SEMENTARA/fungsi.zip" \
  --timeout 60 \
  --memory-size 128 \
  --description "Sekali pakai: uji GET API JISDOR BI dari Lambda" \
  --profile "$PROFILE" --region "$REGION" >/dev/null
aws lambda wait function-active-v2 --function-name "$FUNGSI" --profile "$PROFILE" --region "$REGION"

echo "==> Memanggil sekali ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
aws lambda invoke --function-name "$FUNGSI" --profile "$PROFILE" --region "$REGION" \
  "$SEMENTARA/hasil.json" >/dev/null
python3 -m json.tool "$SEMENTARA/hasil.json"
