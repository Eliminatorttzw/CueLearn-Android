"""Orange .pkcls 模型加载与在线推理封装。

核心防坑约束：
1. 若 MODEL_PKCLS_PATH 指向文件存在但反序列化失败，必须立即抛异常（Fail-Fast），绝不静默吞错。
2. 严禁硬编码概率列索引 [1]，必须通过 model.domain.class_var.values 动态定位“答错”标签 '1' 所在列。
"""

from __future__ import annotations

import json
import math
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from src.features import FEATURE_COLUMNS, has_actionable_signal
from src.schemas import FeatureSnapshot


@dataclass(frozen=True)
class PredictionOutcome:
    """单次推理或显式降级的完整输出。"""

    decision_source: Literal["default", "model"]
    fallback_reason: str
    model_version: str | None
    p_error: float | None
    threshold: float
    recommended_action: Literal["normal_review", "replay_context", "transfer_challenge"]


class OrangeReviewPredictor:
    """封装 Orange3 导出的 .pkcls 分类器，支持采集模式与正式推理模式切换。"""

    def __init__(
        self,
        model_path: Path | None,
        meta_path: Path | None = None,
        default_threshold: float = 0.5,
    ) -> None:
        """初始化推理器；若模型文件存在则立即加载并校验类别标签。"""
        self._model_path = model_path
        self._meta_path = meta_path
        self._threshold = default_threshold
        self._model: Any = None
        self._model_version: str | None = None
        self._wrong_class_index: int | None = None
        self._class_values: list[str] = []
        self._feature_columns: list[str] = list(FEATURE_COLUMNS)

        if self._model_path is not None and self._model_path.exists():
            self._load_model()

    def _load_model(self) -> None:
        """反序列化 .pkcls 并校验 Orange 域与类别标签顺序。"""
        assert self._model_path is not None
        # 延迟导入 Orange3，确保未配置模型的纯采集单测环境也能独立运行
        import Orange  # noqa: F401

        with self._model_path.open("rb") as fh:
            model = pickle.load(fh)

        if not hasattr(model, "domain") or model.domain is None or model.domain.class_var is None:
            raise ValueError(f"模型文件 {self._model_path} 缺少有效的 Orange domain / class_var")

        class_values = [str(v) for v in model.domain.class_var.values]
        if "1" not in class_values:
            raise ValueError(f"模型类别标签 {class_values} 中未找到表示答错的类别 '1'")

        self._model = model
        self._class_values = class_values
        self._wrong_class_index = class_values.index("1")
        # Orange 分类器内置预处理（如 Continuize/Impute）后，原始输入列保存在 original_domain 中
        orig_domain = getattr(model, "original_domain", None)
        raw_domain = orig_domain if orig_domain is not None else model.domain
        self._raw_attributes = tuple(raw_domain.attributes)
        self._feature_columns = [attr.name for attr in self._raw_attributes]
        self._model_version = self._model_path.stem

        if self._meta_path is not None and self._meta_path.exists():
            meta = json.loads(self._meta_path.read_text(encoding="utf-8"))
            if "model_version" in meta and str(meta["model_version"]).strip():
                self._model_version = str(meta["model_version"]).strip()
            if "threshold" in meta:
                th = float(meta["threshold"])
                if not (0.0 < th < 1.0):
                    raise ValueError(f"model_meta.json 中 threshold 非法: {th}")
                self._threshold = th

    @property
    def is_loaded(self) -> bool:
        """返回 .pkcls 模型是否已成功载入内存。"""
        return self._model is not None

    @property
    def model_version(self) -> str | None:
        """返回当前载入的模型版本号。"""
        return self._model_version

    @property
    def threshold(self) -> float:
        """返回高风险判定阈值。"""
        return self._threshold

    @property
    def class_values(self) -> list[str]:
        """返回模型内部的离散目标类别顺序。"""
        return list(self._class_values)

    @property
    def feature_columns(self) -> list[str]:
        """返回模型期望的特征列顺序。"""
        return list(self._feature_columns)

    def predict_raw_probability(self, features: FeatureSnapshot) -> float:
        """直接调用已加载的 Orange .pkcls 计算答错概率（供推理与一致性校验共用）。"""
        if self._model is None or self._wrong_class_index is None:
            raise RuntimeError("模型尚未加载，无法执行预测")

        from Orange.data import Domain, Table

        feature_dict = features.model_dump()
        row: list[Any] = []
        for var in self._raw_attributes:
            raw_val = feature_dict.get(var.name)
            if var.is_continuous:
                if raw_val is None:
                    row.append(math.nan)
                else:
                    row.append(float(raw_val))
            elif var.is_discrete:
                if raw_val is None or str(raw_val) == "":
                    row.append(math.nan)
                else:
                    str_val = str(raw_val)
                    if str_val in var.values:
                        row.append(var.to_val(str_val))
                    elif "none" in var.values:
                        row.append(var.to_val("none"))
                    else:
                        row.append(math.nan)
            else:
                row.append(raw_val)

        input_domain = Domain(self._raw_attributes)
        table = Table.from_list(input_domain, [row])
        probs = self._model(table, self._model.Probs)
        p_wrong = float(probs[0][self._wrong_class_index])
        return round(min(max(p_wrong, 0.0), 1.0), 6)

    def predict(self, features: FeatureSnapshot) -> PredictionOutcome:
        """结合模型状态与样本信号输出最终教学决策。"""
        if not self.is_loaded:
            return PredictionOutcome(
                decision_source="default",
                fallback_reason="model_not_deployed",
                model_version=None,
                p_error=None,
                threshold=self._threshold,
                recommended_action="normal_review",
            )

        if not has_actionable_signal(features):
            return PredictionOutcome(
                decision_source="default",
                fallback_reason="no_prior_history",
                model_version=self._model_version,
                p_error=None,
                threshold=self._threshold,
                recommended_action="normal_review",
            )

        p_error = self.predict_raw_probability(features)
        action: Literal["replay_context", "transfer_challenge"] = (
            "replay_context" if p_error >= self._threshold else "transfer_challenge"
        )
        return PredictionOutcome(
            decision_source="model",
            fallback_reason="",
            model_version=self._model_version,
            p_error=p_error,
            threshold=self._threshold,
            recommended_action=action,
        )
