#!/usr/bin/env bash
# CueLearn 上海阿里云 ECS（2C2G Ubuntu 24.04 + 宝塔 Nginx）一键幂等部署脚本
set -euo pipefail

echo "=== 1. 检查并补充 Swap 至 >= 2 GiB ==="
SWAP_MB=$(free -m | awk '/Swap:/ {print $2}')
if [ "${SWAP_MB:-0}" -lt 1800 ]; then
  if [ ! -f /swapfile_cuelearn ]; then
    fallocate -l 1G /swapfile_cuelearn || dd if=/dev/zero of=/swapfile_cuelearn bs=1M count=1024
    chmod 600 /swapfile_cuelearn
    mkswap /swapfile_cuelearn
  fi
  swapon /swapfile_cuelearn || true
  grep -q '/swapfile_cuelearn' /etc/fstab || echo '/swapfile_cuelearn none swap sw 0 0' >> /etc/fstab
  sysctl -w vm.swappiness=20 || true
fi
free -h

echo "=== 2. 安装无头 Orange3 所需基础动态库与 unzip ==="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq unzip curl ca-certificates libgl1 libegl1 libxkbcommon0 libdbus-1-3 libglib2.0-0 libgomp1 >/dev/null

echo "=== 3. 准备目录结构 ==="
mkdir -p /opt/cuelearn/pocketbase /opt/cuelearn/pb_migrations /opt/cuelearn/inference /opt/cuelearn/models /opt/cuelearn/scripts /var/lib/cuelearn/pb_data /var/backups/cuelearn

echo "=== 4. 安装 Linux amd64 PocketBase v0.40.4 ==="
PB_BIN="/opt/cuelearn/pocketbase/pocketbase"
if [ ! -x "$PB_BIN" ]; then
  PB_ZIP="/tmp/pocketbase_0.40.4_linux_amd64.zip"
  if [ ! -f "$PB_ZIP" ]; then
    curl -fSL --connect-timeout 15 --max-time 120 \
      "https://github.com/pocketbase/pocketbase/releases/download/v0.40.4/pocketbase_0.40.4_linux_amd64.zip" -o "$PB_ZIP" \
    || curl -fSL --connect-timeout 15 --max-time 120 \
      "https://ghfast.top/https://github.com/pocketbase/pocketbase/releases/download/v0.40.4/pocketbase_0.40.4_linux_amd64.zip" -o "$PB_ZIP"
  fi
  unzip -o "$PB_ZIP" pocketbase -d /opt/cuelearn/pocketbase/
  chmod +x "$PB_BIN"
  rm -f "$PB_ZIP"
fi
"$PB_BIN" --version

echo "=== 5. 安装 uv 与锁定版 Python 3.13 + Orange3 3.41.0 ==="
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
uv --version

export UV_INDEX_URL="https://pypi.tuna.tsinghua.edu.cn/simple"

cd /opt/cuelearn/inference
if [ ! -d ".venv" ]; then
  UV_PYTHON_INSTALL_MIRROR="https://registry.npmmirror.com/-/binary/python-build-standalone" uv python install 3.13 \
    || uv python install 3.13
  uv venv .venv --python 3.13
fi
# 锁定与本机 Windows Orange 完全一致的核心科学计算版本（防 .pkcls 跨版本崩溃）
uv pip install --python .venv/bin/python \
  "fastapi>=0.115,<1" "uvicorn>=0.34,<1" "httpx>=0.28,<1" "pydantic>=2.10,<3" \
  "numpy==2.3.5" "scikit-learn==1.7.2" "Orange3==3.41.0"

QT_QPA_PLATFORM=offscreen .venv/bin/python -c "import sys, Orange, sklearn, numpy; print('ECS ML ENV:', sys.version.split()[0], 'Orange3:', Orange.__version__, 'sklearn:', sklearn.__version__, 'numpy:', numpy.__version__)"

echo "=== 6. 初始化 PocketBase Superuser、systemd 服务与题库种子 ==="
"$PB_BIN" superuser upsert "admin@cuelearn.local" "${PB_ADMIN_PASSWORD:?请先设置 PB_ADMIN_PASSWORD 环境变量}" \
  --dir=/var/lib/cuelearn/pb_data \
  --migrationsDir=/opt/cuelearn/pb_migrations

cp /opt/cuelearn/deploy/cuelearn-pb.service /etc/systemd/system/cuelearn-pb.service
cp /opt/cuelearn/deploy/cuelearn-ai.service /etc/systemd/system/cuelearn-ai.service
chmod +x /opt/cuelearn/deploy/backup_pb.sh

if [ ! -f /opt/cuelearn/inference/.env ]; then
  cat >/opt/cuelearn/inference/.env <<'EOF'
PB_URL=http://127.0.0.1:18090
PB_ADMIN_EMAIL=admin@cuelearn.local
PB_ADMIN_PASSWORD=${PB_ADMIN_PASSWORD:?请先设置 PB_ADMIN_PASSWORD 环境变量}
MODEL_PKCLS_PATH=/opt/cuelearn/models/review_model.pkcls
MODEL_META_PATH=/opt/cuelearn/models/model_meta.json
RISK_THRESHOLD=0.5
EOF
  chmod 600 /opt/cuelearn/inference/.env
fi

systemctl daemon-reload
systemctl enable cuelearn-pb.service cuelearn-ai.service
systemctl restart cuelearn-pb.service
sleep 2

curl -sf http://127.0.0.1:18090/api/health && echo ""
/opt/cuelearn/inference/.venv/bin/python /opt/cuelearn/scripts/seed_course_data.py \
  --pb-url http://127.0.0.1:18090 \
  --email admin@cuelearn.local \
  --password "${PB_ADMIN_PASSWORD:?请先设置 PB_ADMIN_PASSWORD 环境变量}"

systemctl restart cuelearn-ai.service
sleep 2
curl -sf http://127.0.0.1:18000/ai/health && echo ""

echo "=== 7. 配置宝塔 Nginx 18080 统一入口并放行本机 UFW ==="
cp /opt/cuelearn/deploy/cuelearn_18080.conf /www/server/panel/vhost/nginx/cuelearn_18080.conf
/www/server/nginx/sbin/nginx -t
/www/server/nginx/sbin/nginx -s reload
if command -v ufw >/dev/null 2>&1; then
  ufw allow 18080/tcp || true
fi

echo "=== 8. 配置每日备份 Cron ==="
(crontab -l 2>/dev/null | grep -v 'backup_pb.sh'; echo "0 4 * * * /opt/cuelearn/deploy/backup_pb.sh >> /var/log/cuelearn_backup.log 2>&1") | crontab -

echo "=== DEPLOY COMPLETE ==="
free -h
ss -tlnp | grep -E '18080|18090|18000'
