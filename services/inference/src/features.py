"""防数据泄漏 19 维教育特征聚合器（在线 FastAPI 与离线导出脚本共用同一实现，杜绝训练-推理漂移）。"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from src.schemas import FeatureSnapshot


FEATURE_COLUMNS: tuple[str, ...] = (
    # 原 9 维基础特征
    "prior_review_count",
    "hours_since_last_review",
    "prior_unaided_count",
    "prior_unaided_accuracy",
    "last_rating",
    "pre_word_lookup_count",
    "pre_context_replay_count",
    "pre_study_seconds",
    "word_difficulty_level",
    # 新增 10 维教育心理、遗忘曲线与学习者画像特征
    "log_hours_since_last_review",
    "est_retrievability",
    "prior_consecutive_correct",
    "last_first_answer_wrong",
    "metacognition_gap",
    "learner_global_accuracy",
    "learner_total_rounds",
    "learner_recent_3_wrong_rate",
    "lookup_to_replay_ratio",
    "context_sentence_word_count",
)

RATING_CONFIDENCE_MAP: dict[str, float] = {
    "forgot": 0.0,
    "unsure": 0.5,
    "remembered": 1.0,
}


def parse_pb_datetime(raw: str | None) -> datetime | None:
    """解析 PocketBase 返回的 ISO / 空格分隔 UTC 时间字符串。"""
    if not raw or not str(raw).strip():
        return None
    text = str(raw).strip().replace(" ", "T")
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_pb_datetime(dt: datetime) -> str:
    """将 UTC datetime 格式化为 PocketBase 兼容的 RFC3339 字符串。"""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + "Z"


def compute_pre_round_features(
    *,
    started_at: datetime,
    word_difficulty_level: int,
    prior_rounds: list[dict[str, Any]],
    prior_review_events: list[dict[str, Any]],
    prior_behaviors: list[dict[str, Any]],
    all_user_rounds: list[dict[str, Any]] | None = None,
    context_sentence: str = "",
) -> FeatureSnapshot:
    """基于 started_at 之前已确认的历史记录，计算并冻结 19 维防泄漏特征。"""
    cutoff = started_at.astimezone(timezone.utc)

    # 1. 仅统计 started_at 之前已经提交首答的该词历史轮次
    completed_rounds: list[tuple[datetime, dict[str, Any]]] = []
    for rd in prior_rounds:
        if not rd.get("first_answered"):
            continue
        ts = parse_pb_datetime(rd.get("submitted_at")) or parse_pb_datetime(rd.get("started_at"))
        if ts is not None and ts < cutoff:
            completed_rounds.append((ts, rd))
    completed_rounds.sort(key=lambda item: item[0])

    # 2. 仅统计 started_at 之前的三档自评事件
    valid_ratings: list[tuple[datetime, str]] = []
    for ev in prior_review_events:
        ts = parse_pb_datetime(ev.get("reviewed_at"))
        rating = str(ev.get("rating", "")).strip()
        if ts is not None and ts < cutoff and rating in ("forgot", "unsure", "remembered"):
            valid_ratings.append((ts, rating))
    valid_ratings.sort(key=lambda item: item[0])

    # 3. 历史复习数与距上次复习时间
    last_activity_times: list[datetime] = []
    if completed_rounds:
        last_activity_times.append(completed_rounds[-1][0])
    if valid_ratings:
        last_activity_times.append(valid_ratings[-1][0])

    prior_review_count = max(len(completed_rounds), len(valid_ratings))
    hours_since_last_review: float | None = None
    if last_activity_times:
        latest_ts = max(last_activity_times)
        diff_hours = max((cutoff - latest_ts).total_seconds() / 3600.0, 0.0)
        hours_since_last_review = round(diff_hours, 4)

    # 4. 既往无提示首答数、正确率、连续答对 streak 与最近一次客观对错
    prior_unaided_count = len(completed_rounds)
    prior_unaided_accuracy: float | None = None
    prior_consecutive_correct = 0
    last_first_answer_wrong = -1
    if prior_unaided_count > 0:
        correct_cnt = sum(1 for _, rd in completed_rounds if int(rd.get("first_answer_wrong", 1)) == 0)
        prior_unaided_accuracy = round(correct_cnt / prior_unaided_count, 4)
        last_first_answer_wrong = int(completed_rounds[-1][1].get("first_answer_wrong", 0))
        for _, rd in reversed(completed_rounds):
            if int(rd.get("first_answer_wrong", 1)) == 0:
                prior_consecutive_correct += 1
            else:
                break

    # 5. 上次自评与元认知偏差（主观自信度 - 客观历史正确率）
    last_rating = "none"
    if valid_ratings:
        last_rating = valid_ratings[-1][1]
    elif completed_rounds:
        cand = str(completed_rounds[-1][1].get("self_rating", "")).strip()
        if cand in ("forgot", "unsure", "remembered"):
            last_rating = cand

    metacognition_gap: float | None = None
    if last_rating in RATING_CONFIDENCE_MAP and prior_unaided_accuracy is not None:
        metacognition_gap = round(RATING_CONFIDENCE_MAP[last_rating] - prior_unaided_accuracy, 4)

    # 6. 非线性遗忘曲线特征（对数时间间隔 + 类 FSRS 估计可提取度）
    log_hours_since_last_review: float | None = None
    est_retrievability: float | None = None
    if hours_since_last_review is not None:
        log_hours_since_last_review = round(math.log1p(hours_since_last_review), 4)
        stability_hours = 24.0 * (1.0 + 1.5 * prior_consecutive_correct)
        est_retrievability = round(math.exp(-hours_since_last_review / stability_hours), 4)

    # 7. 学习者全局能力画像与最近 3 轮疲劳/波动特征（跨所有词严格 < cutoff）
    global_source = all_user_rounds if all_user_rounds is not None else prior_rounds
    global_completed: list[tuple[datetime, dict[str, Any]]] = []
    for rd in global_source:
        if not rd.get("first_answered"):
            continue
        ts = parse_pb_datetime(rd.get("submitted_at")) or parse_pb_datetime(rd.get("started_at"))
        if ts is not None and ts < cutoff:
            global_completed.append((ts, rd))
    global_completed.sort(key=lambda item: item[0])

    learner_total_rounds = len(global_completed)
    learner_global_accuracy: float | None = None
    learner_recent_3_wrong_rate: float | None = None
    if learner_total_rounds > 0:
        g_correct = sum(1 for _, rd in global_completed if int(rd.get("first_answer_wrong", 1)) == 0)
        learner_global_accuracy = round(g_correct / learner_total_rounds, 4)
        recent_3 = global_completed[-3:]
        r3_wrong = sum(1 for _, rd in recent_3 if int(rd.get("first_answer_wrong", 0)) == 1)
        learner_recent_3_wrong_rate = round(r3_wrong / len(recent_3), 4)

    # 8. 作答前学习行为特征、查词/回听比率与原句复杂度
    lookup_cnt = 0
    replay_cnt = 0
    dwell_ms_total = 0.0
    for bh in prior_behaviors:
        ts = parse_pb_datetime(bh.get("occurred_at"))
        if ts is None or ts >= cutoff:
            continue
        etype = str(bh.get("event_type", "")).strip()
        if etype == "word_lookup":
            lookup_cnt += 1
        elif etype == "context_replay":
            replay_cnt += 1
        dur = bh.get("duration_ms")
        if isinstance(dur, (int, float)) and dur > 0:
            dwell_ms_total += float(dur)

    lookup_to_replay_ratio = round(lookup_cnt / (1.0 + replay_cnt), 4)
    context_sentence_word_count = len([tok for tok in context_sentence.strip().split() if tok])
    clamped_diff = min(max(int(word_difficulty_level), 1), 3)

    return FeatureSnapshot(
        prior_review_count=prior_review_count,
        hours_since_last_review=hours_since_last_review,
        prior_unaided_count=prior_unaided_count,
        prior_unaided_accuracy=prior_unaided_accuracy,
        last_rating=last_rating,  # type: ignore[arg-type]
        pre_word_lookup_count=lookup_cnt,
        pre_context_replay_count=replay_cnt,
        pre_study_seconds=round(dwell_ms_total / 1000.0, 2),
        word_difficulty_level=clamped_diff,
        log_hours_since_last_review=log_hours_since_last_review,
        est_retrievability=est_retrievability,
        prior_consecutive_correct=prior_consecutive_correct,
        last_first_answer_wrong=last_first_answer_wrong,
        metacognition_gap=metacognition_gap,
        learner_global_accuracy=learner_global_accuracy,
        learner_total_rounds=learner_total_rounds,
        learner_recent_3_wrong_rate=learner_recent_3_wrong_rate,
        lookup_to_replay_ratio=lookup_to_replay_ratio,
        context_sentence_word_count=context_sentence_word_count,
    )


def has_actionable_signal(features: FeatureSnapshot) -> bool:
    """判断样本是否具备足够的行为或历史信号；纯空白冷启动新词返回 False。"""
    return (
        features.prior_review_count > 0
        or features.prior_unaided_count > 0
        or features.pre_word_lookup_count > 0
        or features.pre_context_replay_count > 0
        or features.pre_study_seconds > 0.0
    )
