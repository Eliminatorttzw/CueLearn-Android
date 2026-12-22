# CueLearn v3 部署、功能开关与最短回滚手册（deploy-and-rollback.md）

> 生产节点：上海阿里云 ECS（`8.153.177.51:18080`，Ubuntu 24.04，2 vCPU / 2 GiB RAM + 2 GiB Swap）  
> 现役启用模型：`review-risk-v2`（19 维 Platt 校准朴素贝叶斯，`ml/review_model.pkcls`）；目标 B（次日保持）默认未启用（`INSUFFICIENT_DATA`）。

## 1. 功能开关（环境变量）

在 `/opt/cuelearn/inference/.env` 中支持独立开关控制：

- `ENABLE_V3_RING=1`：设为 `0` 时立即关闭 `/ai/v3/*` 端点（返回 `503`），所有 v2 接口 `/ai/review/*` 与旧版 APK 继续正常运行，新版客户端自动降级保留基础学习与复习。
- `ENABLE_V3_POLICY=1`：控制 v3 7 级教学策略开关。
- `MODEL_PKCLS_PATH=/opt/cuelearn/models/review_model.pkcls`：留空时自动进入纯采集/规则模式（不崩溃）。

## 2. 标准增量部署流程

```bash
# 1. 备份现役数据库、源码与模型
ssh cuelearn-ecs "mkdir -p /opt/cuelearn/backups/v2 && \
  cp -rf /var/lib/cuelearn/pb_data /opt/cuelearn/backups/v2/pb_data_v2_bak && \
  cp -rf /opt/cuelearn/inference/src /opt/cuelearn/backups/v2/src_v2_bak && \
  cp -rf /opt/cuelearn/models /opt/cuelearn/backups/v2/models_v2_bak"

# 2. 上传增量迁移（仅新增 v3 表，不动旧表）与 FastAPI 源码
scp pb_migrations/202612220000_v3_adaptive_ring.js cuelearn-ecs:/opt/cuelearn/pb_migrations/
scp services/inference/src/*.py cuelearn-ecs:/opt/cuelearn/inference/src/

# 3. 重启 PocketBase 应用增量迁移并幂等同步 56 道审核题库
ssh cuelearn-ecs "systemctl restart cuelearn-pb.service && sleep 3 && systemctl is-active cuelearn-pb.service"
PB_ADMIN_PASSWORD="<admin-password>" python scripts/seed_course_data.py --pb-url http://8.153.177.51:18080

# 4. 重启 FastAPI 推理服务并校验健康与 <1e-6 一致性
ssh cuelearn-ecs "systemctl restart cuelearn-ai.service && sleep 7 && systemctl is-active cuelearn-ai.service"
python scripts/v3/run.py verify-parity --base-url http://8.153.177.51:18080
```

## 3. 最短回滚路径（10 秒内恢复，不删表、不丢用户数据）

- **方式 A（仅关闭 v3 增强功能，保留新增事实表）**：
  ```bash
  ssh cuelearn-ecs "grep -q '^ENABLE_V3_RING=' /opt/cuelearn/inference/.env && sed -i 's/^ENABLE_V3_RING=.*/ENABLE_V3_RING=0/' /opt/cuelearn/inference/.env || echo 'ENABLE_V3_RING=0' >> /opt/cuelearn/inference/.env; systemctl restart cuelearn-ai.service"
  ```
- **方式 B（完整回退至 v2 FastAPI 源码与模型）**：
  ```bash
  ssh cuelearn-ecs "cp -rf /opt/cuelearn/backups/v2/src_v2_bak/* /opt/cuelearn/inference/src/ && \
    cp -rf /opt/cuelearn/backups/v2/models_v2_bak/* /opt/cuelearn/models/ && \
    systemctl restart cuelearn-ai.service"
  ```
- **客户端回退**：保留同包名（`com.cuelearn.mobile`）且同 EAS 签名的基线包 `CueLearn-Android-v2.0-LiquidGlass.apk`（`versionCode: 2`）；卸载重装即可回退，云端账号与词条完全保留。
