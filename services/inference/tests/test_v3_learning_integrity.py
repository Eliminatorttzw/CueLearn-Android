"""CueLearn v3 防泄漏、交叉验证隔离与推理性能自动化测试（覆盖 T06 / T07 / T14）。"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.features import compute_pre_round_features, format_pb_datetime  # noqa: E402
from src.predictor import OrangeReviewPredictor  # noqa: E402
from src.schemas import FeatureSnapshot  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_T06_篡改未来事件与本轮判分不得改变A冻结特征与概率() -> None:
    """严格验证：追加 started_at 之后的行为/自评/判分或篡改未来事件，特征快照与模型概率逐位不变。"""
    t0 = datetime(2026, 12, 22, 10, 0, 0, tzinfo=timezone.utc)
    past_round = {
        "word_item": "w1",
        "started_at": format_pb_datetime(t0 - timedelta(hours=5)),
        "submitted_at": format_pb_datetime(t0 - timedelta(hours=5) + timedelta(seconds=10)),
        "first_answered": True,
        "first_answer_wrong": 0,
        "self_rating": "remembered",
    }
    past_behavior = {
        "event_type": "word_lookup",
        "duration_ms": 2500,
        "occurred_at": format_pb_datetime(t0 - timedelta(minutes=30)),
    }
    past_event = {"rating": "remembered", "reviewed_at": format_pb_datetime(t0 - timedelta(hours=5))}

    snap_clean = compute_pre_round_features(
        started_at=t0,
        word_difficulty_level=2,
        prior_rounds=[past_round],
        prior_review_events=[past_event],
        prior_behaviors=[past_behavior],
        all_user_rounds=[past_round],
        context_sentence="Good notes turn scattered words into a coherent study plan.",
    )

    # 注入发生在 started_at 瞬间及之后的未来事件、本轮判分与答后自评
    future_round = {
        "word_item": "w1",
        "started_at": format_pb_datetime(t0),
        "submitted_at": format_pb_datetime(t0 + timedelta(seconds=8)),
        "first_answered": True,
        "first_answer_wrong": 1,
        "self_rating": "forgot",
    }
    future_behavior = {
        "event_type": "word_lookup",
        "duration_ms": 90000,
        "occurred_at": format_pb_datetime(t0 + timedelta(seconds=1)),
    }
    future_event = {"rating": "forgot", "reviewed_at": format_pb_datetime(t0 + timedelta(seconds=15))}

    snap_tampered = compute_pre_round_features(
        started_at=t0,
        word_difficulty_level=2,
        prior_rounds=[past_round, future_round],
        prior_review_events=[past_event, future_event],
        prior_behaviors=[past_behavior, future_behavior],
        all_user_rounds=[past_round, future_round],
        context_sentence="Good notes turn scattered words into a coherent study plan.",
    )
    assert snap_clean.model_dump() == snap_tampered.model_dump()

    predictor = OrangeReviewPredictor(
        model_path=REPO_ROOT / "ml" / "review_model.pkcls",
        meta_path=REPO_ROOT / "ml" / "model_meta.json",
    )
    assert predictor.is_loaded
    p1 = predictor.predict_raw_probability(snap_clean)
    p2 = predictor.predict_raw_probability(snap_tampered)
    assert abs(p1 - p2) == 0.0


def test_T07_验证v3双目标清单与正类顺序无泄漏() -> None:
    """检查 ml/v3/manifest_now.json 与 manifest_retention_24h.json 结构、无重复轮次及严格门槛状态。"""
    m_now = json.loads((REPO_ROOT / "ml" / "v3" / "manifest_now.json").read_text(encoding="utf-8"))
    assert m_now["positive_class"] == "1"
    assert m_now["data_quality_audit"]["duplicate_round_ids"] == 0
    assert m_now["promotion_decision"] in ("KEEP_V2_ACTIVE", "PROMOTED_CANDIDATE")
    assert len(m_now["feature_columns"]) == 19

    m_b = json.loads((REPO_ROOT / "ml" / "v3" / "manifest_retention_24h.json").read_text(encoding="utf-8"))
    assert m_b["status"] == "INSUFFICIENT_DATA"
    assert m_b["active_model_version"] is None


def test_T14_单次推理延迟与10条黄金样例跨端精度基准() -> None:
    """验证 Orange .pkcls 加载后单次推理延迟与 10 条黄金样例误差严格 < 1e-6。"""
    predictor = OrangeReviewPredictor(
        model_path=REPO_ROOT / "ml" / "review_model.pkcls",
        meta_path=REPO_ROOT / "ml" / "model_meta.json",
    )
    golden = json.loads((REPO_ROOT / "ml" / "golden_predictions.json").read_text(encoding="utf-8"))
    latencies_ms: list[float] = []
    max_diff = 0.0
    for sample in golden["samples"]:
        snap = FeatureSnapshot.model_validate(sample["features"])
        t_start = time.perf_counter()
        p = predictor.predict_raw_probability(snap)
        latencies_ms.append((time.perf_counter() - t_start) * 1000.0)
        max_diff = max(max_diff, abs(p - float(sample["p_error_orange"])))

    latencies_ms.sort()
    p50 = latencies_ms[len(latencies_ms) // 2]
    p95 = latencies_ms[int(len(latencies_ms) * 0.95) - 1]
    assert max_diff < 1e-6, f"一致性误差超限: {max_diff}"
    assert p95 < 100.0, f"单次推理 P95 偏高: {p95:.2f}ms (P50={p50:.2f}ms)"
