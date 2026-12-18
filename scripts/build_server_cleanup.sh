#!/usr/bin/env bash
set -uo pipefail

DISK_THRESHOLD=80

echo "=== [1/4] Checking root filesystem disk usage ==="
df -h /
ROOT_USAGE=$(df -P / | awk 'NR==2 {gsub(/%/, "", $5); print $5}')
if [[ -n "${ROOT_USAGE}" && "${ROOT_USAGE}" -gt "${DISK_THRESHOLD}" ]]; then
    echo "WARNING: Root disk usage is ${ROOT_USAGE}% (threshold: ${DISK_THRESHOLD}%)."
else
    echo "OK: Root disk usage is ${ROOT_USAGE:-unknown}% (within ${DISK_THRESHOLD}% threshold)."
fi

echo ""
echo "=== [2/4] Pruning unused Docker build cache ==="
if command -v docker >/dev/null 2>&1; then
    if ! docker builder prune -f; then
        echo "WARNING: 'docker builder prune -f' failed (check Docker daemon or permissions)."
    fi
else
    echo "SKIP: Docker CLI not installed."
fi

echo ""
echo "=== [3/4] Cleaning old Gradle caches ==="
GRADLE_CACHE_DIR="${HOME}/.gradle/caches"
if [[ -d "${GRADLE_CACHE_DIR}" ]]; then
    echo "Found Gradle cache at ${GRADLE_CACHE_DIR}; removing files older than 7 days..."
    find "${GRADLE_CACHE_DIR}" -type f -atime +7 -delete 2>/dev/null || true
    find "${GRADLE_CACHE_DIR}" -type d -empty -delete 2>/dev/null || true
    echo "Gradle cache cleanup complete."
else
    echo "SKIP: No Gradle cache directory found at ${GRADLE_CACHE_DIR}."
fi

echo ""
echo "=== [4/4] Checking kernel logs for OOM events ==="
if command -v dmesg >/dev/null 2>&1; then
    if DMESG_OUT=$(dmesg 2>/dev/null); then
        OOM_LOGS=$(printf '%s\n' "${DMESG_OUT}" | grep -iE 'out of memory|oom-killer|killed process' | tail -n 10 || true)
        if [[ -n "${OOM_LOGS}" ]]; then
            echo "Recent OOM messages:"
            printf '%s\n' "${OOM_LOGS}"
        else
            echo "No OOM messages found in dmesg."
        fi
    else
        echo "SKIP: Insufficient permissions to read dmesg (try running with sudo)."
    fi
else
    echo "SKIP: dmesg command not available."
fi
