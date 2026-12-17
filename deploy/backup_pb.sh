#!/usr/bin/env bash
# 每日安全备份 PocketBase 数据目录（保留最近 7 份）
set -euo pipefail
BACKUP_DIR="/var/backups/cuelearn"
mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
tar -czf "${BACKUP_DIR}/pb_data_${STAMP}.tar.gz" -C /var/lib/cuelearn pb_data
ls -1t "${BACKUP_DIR}"/pb_data_*.tar.gz | tail -n +8 | xargs -r rm -f
echo "Backup created: ${BACKUP_DIR}/pb_data_${STAMP}.tar.gz"
