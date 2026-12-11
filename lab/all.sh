#!/usr/bin/env bash
# Full rebuild: fresh QloApps container -> seed -> checks.
#   lab/all.sh          reuse the container if it exists
#   RESET=1 lab/all.sh  wipe it and start from scratch
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -c "import requests, pypdf, aiosmtpd" 2>/dev/null || pip install -q -r lab/requirements.txt
lab/up.sh
python3 lab/seed.py
python3 lab/checks.py
