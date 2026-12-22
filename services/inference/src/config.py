"""CueLearn 推理服务配置定义，所有关键配置缺失时显式报错，不做静默兜底。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class InferenceSettings:
    """推理服务运行时配置集合。"""

    pb_url: str
    pb_admin_email: str
    pb_admin_password: str
    model_pkcls_path: Path | None
    model_meta_path: Path | None
    default_threshold: float = 0.5
    http_timeout_seconds: float = 10.0
    enable_v3_ring: bool = True
    enable_v3_policy: bool = True
    allow_test_overrides: bool = False

    @classmethod
    def from_env(cls) -> InferenceSettings:
        """从环境变量加载配置，必填项缺失时立即抛出 ValueError。"""
        pb_url = os.environ.get("PB_URL", "").strip().rstrip("/")
        pb_admin_email = os.environ.get("PB_ADMIN_EMAIL", "").strip()
        pb_admin_password = os.environ.get("PB_ADMIN_PASSWORD", "").strip()
        if not pb_url:
            raise ValueError("缺少必填环境变量 PB_URL")
        if not pb_admin_email or not pb_admin_password:
            raise ValueError("缺少必填环境变量 PB_ADMIN_EMAIL 或 PB_ADMIN_PASSWORD")

        raw_model = os.environ.get("MODEL_PKCLS_PATH", "").strip()
        raw_meta = os.environ.get("MODEL_META_PATH", "").strip()
        model_path = Path(raw_model) if raw_model else None
        meta_path = Path(raw_meta) if raw_meta else (model_path.parent / "model_meta.json" if model_path else None)

        raw_threshold = os.environ.get("RISK_THRESHOLD", "0.5").strip()
        threshold = float(raw_threshold)
        if not (0.0 < threshold < 1.0):
            raise ValueError(f"RISK_THRESHOLD 必须在 (0, 1) 之间，当前值：{threshold}")

        enable_v3_ring = os.environ.get("ENABLE_V3_RING", "1").strip().lower() not in ("0", "false", "no")
        enable_v3_policy = os.environ.get("ENABLE_V3_POLICY", "1").strip().lower() not in ("0", "false", "no")

        return cls(
            pb_url=pb_url,
            pb_admin_email=pb_admin_email,
            pb_admin_password=pb_admin_password,
            model_pkcls_path=model_path,
            model_meta_path=meta_path,
            default_threshold=threshold,
            enable_v3_ring=enable_v3_ring,
            enable_v3_policy=enable_v3_policy,
            allow_test_overrides=False,
        )
