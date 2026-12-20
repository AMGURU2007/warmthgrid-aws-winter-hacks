#!/usr/bin/env bash
set -euo pipefail

REGION="${AWS_DEFAULT_REGION:-ap-south-1}"
ALERT_EMAIL="${ALERT_EMAIL:-}"

if [[ -z "${AWS_ACCESS_KEY_ID:-}" ]]; then
  read -r -p "Enter AWS Access Key ID: " AWS_ACCESS_KEY_ID
  export AWS_ACCESS_KEY_ID
fi
if [[ -z "${AWS_SECRET_ACCESS_KEY:-}" ]]; then
  read -r -s -p "Enter AWS Secret Access Key: " AWS_SECRET_ACCESS_KEY
  echo
  export AWS_SECRET_ACCESS_KEY
fi
export AWS_DEFAULT_REGION="$REGION"

python3 -m pip install --quiet boto3
EXTRA=()
[[ -n "$ALERT_EMAIL" ]] && EXTRA+=(--alert-email "$ALERT_EMAIL")
python3 deploy_aws.py --region "$REGION" "${EXTRA[@]}" --seed
