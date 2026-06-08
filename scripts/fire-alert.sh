#!/usr/bin/env bash
#
# fire-alert.sh — sends a sample alert payload to the running assistant
# and prints back its AI-generated triage. This is the whole demo:
#
#   ./scripts/fire-alert.sh sample-alerts/cloudwatch-high-cpu.json cloudwatch
#   ./scripts/fire-alert.sh sample-alerts/alertmanager-pod-crashloop.json alertmanager
#
set -euo pipefail

PAYLOAD_FILE="${1:?Usage: fire-alert.sh <payload-file> <cloudwatch|alertmanager> [base-url]}"
SOURCE="${2:?Usage: fire-alert.sh <payload-file> <cloudwatch|alertmanager> [base-url]}"
BASE_URL="${3:-http://127.0.0.1:8080}"

echo "POST ${BASE_URL}/alerts/${SOURCE}  <-  ${PAYLOAD_FILE}"
echo "---"

curl -sS -X POST \
  -H "Content-Type: application/json" \
  --data @"${PAYLOAD_FILE}" \
  "${BASE_URL}/alerts/${SOURCE}" \
  | python3 -m json.tool
