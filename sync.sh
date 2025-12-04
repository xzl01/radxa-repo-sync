#!/bin/bash
#
# GitHub Artifacts Sync Script with Deduplication
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Configuration - edit these as needed
REPOS_FILE="${SCRIPT_DIR}/repos.txt"
MIRROR_DIR="/mirror/radxa-deb/"
TMP_DIR="/tmp"
MAX_RETRIES=3
USE_ARIA2C=true
ARIA2C_CONNECTIONS=16

echo "========================================"
echo "  GitHub Artifacts Sync & Dedup Script"
echo "========================================"

# Run sync.py
echo ""
echo "[INFO] Starting artifact download..."

CMD="python3 ${SCRIPT_DIR}/sync.py ${REPOS_FILE}"
CMD+=" --mirror-dir ${MIRROR_DIR}"
CMD+=" --tmp-dir ${TMP_DIR}"
CMD+=" --max-retries ${MAX_RETRIES}"

if [[ "$USE_ARIA2C" == true ]]; then
    CMD+=" --aria2c --aria2c-connections ${ARIA2C_CONNECTIONS}"
fi

echo "[INFO] Running: $CMD"
eval "$CMD"

# Run rdfind deduplication
echo ""
echo "----------------------------------------"
echo "[INFO] Starting deduplication with rdfind..."
echo "[INFO] Target directory: ${MIRROR_DIR}"

rdfind -makehardlinks true "${MIRROR_DIR}"

echo ""
echo "========================================"
echo "[INFO] All tasks completed!"
echo "========================================"
