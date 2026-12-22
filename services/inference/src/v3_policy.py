"""CueLearn v3 纯函数核心域逻辑：彩虹学习环几何算法、日计划分配、7 级教学决策与 24h 回访窗口判定。

所有函数无外部 IO 副作用，确保在单测、离线策略回放与在线 FastAPI 中保持 100% 确定性一致。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from src.v3_schemas import (
    AlternativeActionV3,
    PreConfidence,
    SegmentKind,
    SegmentProgressV3,
    TotalProgressV3,
)

POLICY_VERSION = "v3-policy-2026.12"

SEGMENT_LABELS: dict[SegmentKind, str] = {
    "review": "复习",
    "context": "语境",
    "transfer": "迁移",
    "recheck": "回访",
}

SEGMENT_ORDER: tuple[SegmentKind, ...] = ("review", "context", "transfer", "recheck")

RECHECK_WINDOW_START_HOURS = 20.0
RECHECK_WINDOW_END_HOURS = 32.0
RECHECK_MATURE_EXTRA_HOURS = 24.0


def compute_ring_geometry(
    counts: dict[SegmentKind, tuple[int, int]],
) -> tuple[list[SegmentProgressV3], TotalProgressV3]:
    """严格按第 6.3 节算法计算四段光谱环角度与总进度（0 <= d_i <= g_i）。

    参数 counts 映射: kind -> (done, goal)。
    零目标区段不占角度（start_deg=None, span_deg=0）；全局 G=0 时 progress=None。
    """
    sanitized: list[tuple[SegmentKind, int, int]] = []
    total_done = 0
    total_goal = 0
    for kind in SEGMENT_ORDER:
        raw_done, raw_goal = counts.get(kind, (0, 0))
        goal = max(0, int(raw_goal))
        done = max(0, min(int(raw_done), goal))
        sanitized.append((kind, done, goal))
        total_done += done
        total_goal += goal

    segments: list[SegmentProgressV3] = []
    if total_goal == 0:
        for kind, done, goal in sanitized:
            segments.append(
                SegmentProgressV3(
                    kind=kind,
                    label=SEGMENT_LABELS[kind],
                    done=done,
                    goal=goal,
                    start_deg=None,
                    span_deg=0.0,
                    fill_deg=0.0,
                )
            )
        return segments, TotalProgressV3(done=0, goal=0, progress=None, closed=False)

    acc_goal = 0
    for kind, done, goal in sanitized:
        if goal == 0:
            segments.append(
                SegmentProgressV3(
                    kind=kind,
                    label=SEGMENT_LABELS[kind],
                    done=0,
                    goal=0,
                    start_deg=None,
                    span_deg=0.0,
                    fill_deg=0.0,
                )
            )
            continue
        start_deg = round(-90.0 + 360.0 * acc_goal / total_goal, 6)
        span_deg = round(360.0 * goal / total_goal, 6)
        fill_deg = round(360.0 * done / total_goal, 6)
        segments.append(
            SegmentProgressV3(
                kind=kind,
                label=SEGMENT_LABELS[kind],
                done=done,
                goal=goal,
                start_deg=start_deg,
                span_deg=span_deg,
                fill_deg=fill_deg,
            )
        )
        acc_goal += goal

    progress = round(total_done / total_goal, 10)
    total = TotalProgressV3(
        done=total_done,
        goal=total_goal,
        progress=progress,
        closed=(total_done == total_goal),
    )
    return segments, total


def suggest_default_daily_goal(recent_14d_completed_counts: list[int]) -> int:
    """按第 6.2 节计算默认每日总目标：有效日 >= 3 取中位数四舍五入限 [3, 20]，否则默认 5。"""
    valid = sorted(c for c in recent_14d_completed_counts if c > 0)
    if len(valid) < 3:
        return 5
    mid = len(valid) // 2
    if len(valid) % 2 == 1:
        median_val = float(valid[mid])
    else:
        median_val = (valid[mid - 1] + valid[mid]) / 2.0
    return max(3, min(20, int(round(median_val))))


def allocate_segment_goals(
    *,
    daily_goal: int,
    available_recheck: int,
    available_review: int,
    available_context: int,
    available_transfer: int,
) -> tuple[dict[SegmentKind, int], int]:
    """按第 6.2 节分配四段目标：先保留即将到期回访，剩余按 review:context:transfer = 2:1:1 分配并按可用题重分配。

    返回 (segments_goal, overflow_recheck_count)。
    """
    cap = max(0, int(daily_goal))
    avail: dict[SegmentKind, int] = {
        "recheck": max(0, int(available_recheck)),
        "review": max(0, int(available_review)),
        "context": max(0, int(available_context)),
        "transfer": max(0, int(available_transfer)),
    }

    recheck_goal = min(cap, avail["recheck"])
    overflow_recheck = max(0, avail["recheck"] - recheck_goal)
    remaining = cap - recheck_goal

    # 2:1:1 初始分配，余数优先给 review
    base_unit = remaining // 4
    rem = remaining % 4
    raw_targets: dict[SegmentKind, int] = {
        "review": base_unit * 2 + (1 if rem >= 1 else 0) + (1 if rem >= 3 else 0),
        "context": base_unit + (1 if rem >= 2 else 0),
        "transfer": base_unit,
    }

    assigned: dict[SegmentKind, int] = {
        "recheck": recheck_goal,
        "review": min(raw_targets["review"], avail["review"]),
        "context": min(raw_targets["context"], avail["context"]),
        "transfer": min(raw_targets["transfer"], avail["transfer"]),
    }

    # 将受限于可用题量的结余名额按 review -> transfer -> context 顺序重新分配
    leftover = remaining - (assigned["review"] + assigned["context"] + assigned["transfer"])
    for kind in ("review", "transfer", "context"):
        if leftover <= 0:
            break
        room = avail[kind] - assigned[kind]
        if room > 0:
            add = min(room, leftover)
            assigned[kind] += add
            leftover -= add

    return assigned, overflow_recheck


@dataclass(frozen=True)
class PolicyDecisionV3:
    """7 级教学策略的完整输出（含可解释证据码、推荐动作与替代动作）。"""

    branch_code: str
    recommended_action: str
    feedback_mode: str
    feedback_title: str
    feedback_message: str
    evidence_codes: list[str]
    evidence_texts: list[str]
    next_stage: Literal["consolidation", "transfer", "none"]
    preferred_format: str | None
    alternative_actions: list[AlternativeActionV3]


def evaluate_7_level_policy(
    *,
    is_independent: bool,
    first_answer_wrong: int,
    pre_confidence: PreConfidence,
    decision_source: Literal["default", "model"],
    p_error: float | None,
    threshold: float,
    recent_transfer_correct: int,
    recent_transfer_total: int,
    last_recheck_wrong: bool = False,
    contrast_hint: str = "",
) -> PolicyDecisionV3:
    """严格按第 5.1 节 7 级优先级表决定教学反馈与后续任务。"""
    is_wrong = first_answer_wrong == 1
    alts_consolidate = [
        AlternativeActionV3(action_code="switch_to_transfer", label="直接尝试新语境题", description="跳过巩固，挑战一条未见过的句子"),
        AlternativeActionV3(action_code="defer_later", label="稍后再做", description="保存本次结果，稍后在今日列表继续"),
    ]
    alts_transfer = [
        AlternativeActionV3(action_code="replay_context", label="先回听原句", description="回到收藏的视频原句片段巩固语感"),
        AlternativeActionV3(action_code="defer_later", label="稍后再做", description="直接完成自评并结束本轮"),
    ]

    # 辅助作答仍答错（单独记录为辅助练习，不混入独立首答）
    if not is_independent and is_wrong:
        return PolicyDecisionV3(
            branch_code="assisted_wrong_remediation",
            recommended_action="replay_and_cloze",
            feedback_mode="error_remediation",
            feedback_title="借助提示后仍未命中 · 回到原句拆解",
            feedback_message="本轮已标记为辅助练习（不计入独立首答统计），建议回听原句后完成原句填空。",
            evidence_codes=["assisted_answer", "answer_incorrect"],
            evidence_texts=["本轮作答前使用了提示或回听辅助", "本次选择与目标词义不匹配"],
            next_stage="consolidation",
            preferred_format="context_cloze",
            alternative_actions=alts_consolidate,
        )

    # 优先级 1：独立答错且答前自信高 -> 近义辨析
    if is_independent and is_wrong and pre_confidence == "high":
        diff_line = contrast_hint or "对照误选项与正确义项的核心差别，避免望文生义。"
        return PolicyDecisionV3(
            branch_code="P1_high_conf_error",
            recommended_action="contrast_discrimination",
            feedback_mode="error_remediation",
            feedback_title="高自信误判 · 重点辨析易混义项",
            feedback_message=f"你在作答前非常有把握，但本次未命中。{diff_line}建议完成下方近义辨析题。",
            evidence_codes=["independent_error", "high_pre_confidence"],
            evidence_texts=["本次独立无提示首答未命中", "作答前选择了「很有把握」，存在元认知偏差"],
            next_stage="consolidation",
            preferred_format="contrast_mcq",
            alternative_actions=[
                AlternativeActionV3(action_code="replay_context", label="回听收藏原句", description="先听原视频语境再辨析"),
                AlternativeActionV3(action_code="defer_later", label="稍后再练", description="记录错因，留到下一轮再测"),
            ],
        )

    # 优先级 2：其余独立答错 -> 展示词义原句 + 回听 + 原句填空
    if is_independent and is_wrong:
        return PolicyDecisionV3(
            branch_code="P2_independent_error",
            recommended_action="replay_and_cloze",
            feedback_mode="error_remediation",
            feedback_title="首答未命中 · 回听原句并填空巩固",
            feedback_message="先核对下方词义与收藏原句，点击回听对应视频片段，再完成去掉目标词的巩固题。",
            evidence_codes=["independent_error"],
            evidence_texts=["本次独立无提示首答未命中，优先回溯原句语境"],
            next_stage="consolidation",
            preferred_format="context_cloze",
            alternative_actions=alts_consolidate,
        )

    # 优先级 3：已看提示或回听后才答对 -> 标注借助提示完成，逐步撤支架
    if not is_independent and not is_wrong:
        return PolicyDecisionV3(
            branch_code="P3_assisted_correct",
            recommended_action="gradual_hint_removal",
            feedback_mode="assisted_correct",
            feedback_title="借助提示完成 · 准备撤去提示再测",
            feedback_message="本轮借助了提示或回听才答对，不计入独立掌握；建议直接完成下方无提示短练习以检验独立回忆。",
            evidence_codes=["assisted_answer", "answer_correct"],
            evidence_texts=["本轮在提示或回听辅助下答对", "需在无提示条件下再次独立验证"],
            next_stage="consolidation",
            preferred_format="contrast_mcq",
            alternative_actions=alts_consolidate,
        )

    # 优先级 4：独立答对但 A 风险高（p_error >= threshold），或本次自信低
    high_risk = decision_source == "model" and p_error is not None and p_error >= threshold
    low_conf = pre_confidence == "low"
    if is_independent and not is_wrong and (high_risk or low_conf):
        ev_codes: list[str] = ["independent_correct"]
        ev_texts: list[str] = ["本次独立无提示首答正确"]
        if last_recheck_wrong:
            ev_codes.append("prior_recheck_error")
            ev_texts.append("上次隔天复测未答对，记忆尚未稳固")
        if high_risk and p_error is not None:
            ev_codes.append("high_now_risk")
            ev_texts.append(f"即时首答风险模型评估出错概率为 {p_error * 100:.1f}%（阈值 {threshold * 100:.0f}%）")
        if low_conf:
            ev_codes.append("low_pre_confidence")
            ev_texts.append("你在答前选择了「不太确定」，建议加深辨义印象")
        return PolicyDecisionV3(
            branch_code="P4_high_risk_or_low_conf",
            recommended_action="replay_and_consolidate",
            feedback_mode="high_risk_replay",
            feedback_title="答对了，但仍有遗忘风险",
            feedback_message="结合你的历史表现与本次作答依据，建议回听原句或完成一道辨义巩固题，再进入下一词。",
            evidence_codes=ev_codes,
            evidence_texts=ev_texts,
            next_stage="consolidation",
            preferred_format="contrast_mcq",
            alternative_actions=alts_consolidate,
        )

    # 优先级 5：独立答对，但近期迁移薄弱且有充分记录（近 3 次有效迁移答对 <= 1）
    if is_independent and not is_wrong and recent_transfer_total >= 3 and recent_transfer_correct <= 1:
        return PolicyDecisionV3(
            branch_code="P5_transfer_weak",
            recommended_action="transfer_collocation_focus",
            feedback_mode="transfer_focus",
            feedback_title="原义掌握不错 · 强化新语境迁移",
            feedback_message=f"最近 {recent_transfer_total} 道新句迁移题仅答对 {recent_transfer_correct} 道，建议重点练习同义项在新语境中的搭配。",
            evidence_codes=["independent_correct", "recent_transfer_weak"],
            evidence_texts=[
                "本次独立首答正确",
                f"最近 {recent_transfer_total} 次有效迁移练习答对 {recent_transfer_correct} 次",
            ],
            next_stage="transfer",
            preferred_format="transfer_mcq",
            alternative_actions=alts_transfer,
        )

    # 优先级 6：独立答对且 A 风险低（p_error < threshold）
    if is_independent and not is_wrong and decision_source == "model" and p_error is not None and p_error < threshold:
        return PolicyDecisionV3(
            branch_code="P6_low_risk_transfer",
            recommended_action="transfer_challenge",
            feedback_mode="low_risk_transfer",
            feedback_title="掌握稳固 · 进入新语境挑战",
            feedback_message=f"模型评估当前出错风险较低（{p_error * 100:.1f}%），推荐直接挑战下方未见过的新语境迁移题。",
            evidence_codes=["independent_correct", "low_now_risk"],
            evidence_texts=[
                "本次独立无提示首答正确",
                f"即时首答风险为 {p_error * 100:.1f}%，低于阈值 {threshold * 100:.0f}%",
            ],
            next_stage="transfer",
            preferred_format="transfer_mcq",
            alternative_actions=alts_transfer,
        )

    # 优先级 7：首次接触、模型不可用或证据不足 -> 中性反馈，不给虚构百分比
    return PolicyDecisionV3(
        branch_code="P7_insufficient_evidence",
        recommended_action="neutral_short_practice",
        feedback_mode="normal_review",
        feedback_title="独立答对 · 正在积累评估证据",
        feedback_message="该词历史记录尚不充分或模型暂不可用，不展示推测百分比；可选做下方短练习，或等待次日独立复测验证记忆。",
        evidence_codes=["independent_correct", "insufficient_evidence"],
        evidence_texts=["本次独立无提示首答正确", "历史样本不足或模型未返回预测，已回退规则路径"],
        next_stage="transfer",
        preferred_format="transfer_mcq",
        alternative_actions=alts_transfer,
    )


@dataclass(frozen=True)
class RecheckEvaluationV3:
    """24h 次日复测标签判定结果（严格执行 [20h, 32h) 窗口与防污染规则）。"""

    valid_label: bool
    y24: int | None
    status: Literal["completed", "reexposed", "expired", "invalidated"]
    reason: str


def evaluate_recheck_window(
    *,
    anchor_at: datetime,
    answered_at: datetime,
    is_correct: bool,
    reexposed: bool,
    used_hint: bool,
    has_parallel_item: bool = True,
) -> RecheckEvaluationV3:
    """按第 3.3 节判定一次次日复测是否生成有效独立保持标签 y24。"""
    if not has_parallel_item:
        return RecheckEvaluationV3(False, None, "invalidated", "no_parallel_item")
    if reexposed:
        return RecheckEvaluationV3(False, None, "reexposed", "reexposed_before_recheck")
    if used_hint:
        return RecheckEvaluationV3(False, None, "invalidated", "assisted_answer")

    elapsed_hours = (answered_at - anchor_at).total_seconds() / 3600.0
    if elapsed_hours < RECHECK_WINDOW_START_HOURS:
        return RecheckEvaluationV3(False, None, "invalidated", "before_valid_window")
    if elapsed_hours >= RECHECK_WINDOW_END_HOURS:
        return RecheckEvaluationV3(False, None, "expired", "after_valid_window")

    return RecheckEvaluationV3(True, 0 if is_correct else 1, "completed", "")


def build_anchor_window(anchor_at: datetime) -> tuple[datetime, datetime, datetime]:
    """根据锚点建立时间计算 [window_start=20h, window_end=32h) 及标签成熟时间 (+56h)。"""
    window_start = anchor_at + timedelta(hours=RECHECK_WINDOW_START_HOURS)
    window_end = anchor_at + timedelta(hours=RECHECK_WINDOW_END_HOURS)
    mature_at = window_end + timedelta(hours=RECHECK_MATURE_EXTRA_HOURS)
    return window_start, window_end, mature_at
