"""CueLearn v3 FastAPI 请求与响应 Pydantic 数据契约（彩虹学习环、7 级教学、次日复测与双目标快照）。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from src.schemas import FeatureSnapshot, QuestionView

SelfRating = Literal["forgot", "unsure", "remembered"]


SegmentKind = Literal["review", "context", "transfer", "recheck"]
PreConfidence = Literal["low", "medium", "high", "skipped"]
ThemeMode = Literal["system", "dark", "light"]
RiskStatus = Literal["ready", "partial", "insufficient_data", "unavailable"]


class SegmentProgressV3(BaseModel):
    """彩虹学习环单个区段的计划与完成计数及精确几何角度。"""

    kind: SegmentKind
    label: str
    done: int = Field(ge=0)
    goal: int = Field(ge=0)
    start_deg: float | None = None
    span_deg: float = 0.0
    fill_deg: float = 0.0


class TotalProgressV3(BaseModel):
    """今日总任务进度。"""

    done: int = Field(ge=0)
    goal: int = Field(ge=0)
    progress: float | None = None
    closed: bool = False


class RiskTargetSummaryV3(BaseModel):
    """单个预测目标（A 即时首答风险 / B 次日复测风险）的首页覆盖摘要。"""

    status: RiskStatus
    eligible: int = Field(ge=0)
    scored: int = Field(ge=0)
    high: int | None = None
    model_version: str | None = None
    threshold: float | None = None
    unavailable_reason: str = ""


class DualRiskSummaryV3(BaseModel):
    """严格隔离 A 与 B 两个预测目标的摘要对象。"""

    now: RiskTargetSummaryV3
    retention_24h: RiskTargetSummaryV3


class NextActionV3(BaseModel):
    """首页主操作建议。"""

    task_id: str | None = None
    kind: SegmentKind | Literal["import_video", "daily_review_done", "free_study"]
    word_item_id: str | None = None
    word: str | None = None
    reason_code: str
    label: str


class SummaryResponseV3(BaseModel):
    """`GET /ai/v3/me/summary` 与 `POST /ai/v3/plans/today` 返回的当日/历史摘要。"""

    schema_version: int = 3
    date: str
    timezone: str
    as_of: str
    plan_id: str
    plan_version: int
    summary_version: int
    segments: list[SegmentProgressV3]
    total: TotalProgressV3
    priority_count: int = Field(ge=0)
    risk: DualRiskSummaryV3
    next: NextActionV3
    extra_completed_count: int = 0
    more_due_recheck_count: int = 0
    policy_version: str
    stale: bool = False
    empty_message: str | None = None


class PlanTodayRequestV3(BaseModel):
    """`POST /ai/v3/plans/today` 请求体。"""

    date: str | None = None
    timezone: str = "Asia/Shanghai"
    rebalance: bool = False
    expected_plan_version: int | None = None


class TrendDayV3(BaseModel):
    """按自然日统计的可复算分子分母明细（分母为 0 时比率为 null，绝不填 0）。"""

    date: str
    done: int | None = None
    goal: int | None = None
    completion_rate: float | None = None
    accuracy_num: int = 0
    accuracy_den: int = 0
    accuracy_rate: float | None = None
    transfer_num: int = 0
    transfer_den: int = 0
    transfer_rate: float | None = None
    retention_24h_num: int = 0
    retention_24h_den: int = 0
    retention_24h_rate: float | None = None
    model_version: str | None = None
    unavailable_reason: str | None = None


class TrendsResponseV3(BaseModel):
    """`GET /ai/v3/me/trends?days=7|30` 响应。"""

    days: int
    timezone: str
    as_of: str
    interval_completion_done: int
    interval_completion_goal: int
    interval_completion_rate: float | None
    interval_accuracy_num: int
    interval_accuracy_den: int
    interval_accuracy_rate: float | None
    interval_transfer_num: int
    interval_transfer_den: int
    interval_transfer_rate: float | None
    interval_retention_24h_num: int
    interval_retention_24h_den: int
    interval_retention_24h_rate: float | None
    points: list[TrendDayV3]


class TargetPredictionDetailV3(BaseModel):
    """优先词条目中单个预测目标（now / retention_24h）的独立可解释明细。"""

    target: Literal["now", "retention_24h"]
    probability: float | None = None
    band: Literal["high", "low", "unknown"] = "unknown"
    as_of: str
    valid_until: str | None = None
    model_version: str | None = None
    unavailable_reason: str = ""
    anchor_id: str | None = None
    window_start: str | None = None
    window_end: str | None = None


class PriorityWordItemV3(BaseModel):
    """去重后的优先复习词明细。"""

    word_id: str
    display_word: str
    meaning: str = ""
    reason_codes: list[str]
    evidence: list[str]
    next_task_id: str | None = None
    next_task_kind: SegmentKind | None = None
    now: TargetPredictionDetailV3
    retention_24h: TargetPredictionDetailV3


class PriorityWordsResponseV3(BaseModel):
    """`GET /ai/v3/me/priority-words` 响应。"""

    date: str
    summary_version: int
    as_of: str
    priority_count: int
    risk: DualRiskSummaryV3
    items: list[PriorityWordItemV3]
    total_items: int
    page: int = 1
    per_page: int = 50


class PlanTaskItemV3(BaseModel):
    """日计划任务项（用于按段查看计划、已完成项与剩余词）。"""

    task_id: str
    plan_id: str
    plan_version: int
    kind: SegmentKind
    word_item_id: str
    word: str
    meaning: str = ""
    status: Literal["pending", "completed", "replaced", "expired"]
    completed: bool
    is_extra: bool = False
    reason_codes: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    anchor_id: str | None = None
    due_at: str | None = None
    window_start: str | None = None
    window_end: str | None = None
    completion_round_id: str | None = None


class TasksResponseV3(BaseModel):
    """`GET /ai/v3/me/tasks` 响应。"""

    date: str
    kind: str | None = None
    summary_version: int
    items: list[PlanTaskItemV3]
    more_due_rechecks: list[PlanTaskItemV3] = Field(default_factory=list)
    extra_items: list[PlanTaskItemV3] = Field(default_factory=list)


class QuestionViewV3(QuestionView):
    """v3 脱敏题面（支持 recheck 阶段与题型标识，绝不含正确答案与解析）。"""

    stage: Literal["diagnostic", "consolidation", "transfer", "recheck"]  # type: ignore[assignment]
    format: str = "meaning_mcq"
    context_id: str = ""
    sense_id: str = ""
    is_recheck: bool = False


class ReviewStartRequestV3(BaseModel):
    """`POST /ai/v3/review/start` 请求体。"""

    word_item_id: str = Field(min_length=1)
    task_id: str | None = None
    kind: SegmentKind | None = None
    anchor_id: str | None = None
    idempotency_key: str | None = None
    timezone: str = "Asia/Shanghai"


class ReviewStartResponseV3(BaseModel):
    """`POST /ai/v3/review/start` 响应（答前严禁泄露词义、答案或解析）。"""

    round_id: str
    task_id: str | None = None
    kind: SegmentKind
    word_item_id: str
    word: str
    question: QuestionViewV3
    decision_source: Literal["default", "model"]
    model_version: str | None = None
    policy_version: str
    is_recheck: bool = False
    anchor_id: str | None = None
    resumed: bool = False


class AlternativeActionV3(BaseModel):
    """推荐动作之外允许用户改选的替代动作。"""

    action_code: str
    label: str
    description: str


class ReviewSubmitRequestV3(BaseModel):
    """`POST /ai/v3/review/submit` 请求体。"""

    round_id: str = Field(min_length=1)
    selected_index: int | None = Field(default=None, ge=0, le=10)
    answer_text: str | None = None
    used_hint: bool = False
    pre_confidence: PreConfidence = "skipped"
    response_ms: int = Field(default=0, ge=0)
    client_event_id: str = Field(min_length=1)
    timezone: str = "Asia/Shanghai"


class ReviewSubmitResponseV3(BaseModel):
    """`POST /ai/v3/review/submit` 响应：客观判分 + 7 级教学决策 + 证据理由 + 更新后的摘要版本号。"""

    round_id: str
    task_id: str | None = None
    decision_id: str
    word: str
    is_independent: bool
    first_answer_wrong: int
    selected_index: int
    correct_index: int
    explanation: str
    contrast_hint: str = ""
    decision_source: Literal["default", "model"]
    fallback_reason: str
    model_version: str | None = None
    policy_version: str
    p_error: float | None = None
    threshold: float
    branch_code: str
    recommended_action: str
    feedback_mode: str
    feedback_title: str
    feedback_message: str
    evidence_codes: list[str]
    evidence_texts: list[str]
    alternative_actions: list[AlternativeActionV3]
    next_task: QuestionViewV3 | None = None
    recheck_scheduled: bool = False
    recheck_window_start: str | None = None
    recheck_window_end: str | None = None
    features_used: FeatureSnapshot
    duplicate_submit: bool = False
    summary_version: int
    summary: SummaryResponseV3 | None = None


class ReviewFollowupRequestV3(BaseModel):
    """`POST /ai/v3/review/followup` 请求体。"""

    round_id: str = Field(min_length=1)
    decision_id: str | None = None
    actual_action: str = Field(min_length=1)
    alt_reason: str = ""
    replay_succeeded: bool = False
    followup_selected_index: int | None = Field(default=None, ge=0, le=10)
    followup_stage: Literal["consolidation", "transfer", "recheck"] | None = None
    followup_item_version: str | None = None
    self_rating: SelfRating
    client_event_id: str | None = None
    timezone: str = "Asia/Shanghai"


class ReviewFollowupResponseV3(BaseModel):
    """`POST /ai/v3/review/followup` 响应。"""

    round_id: str
    actual_action: str
    replay_succeeded: bool
    followup_answered: bool
    followup_correct: bool | None = None
    followup_explanation: str | None = None
    self_rating: SelfRating
    anchor_invalidated: bool = False
    summary_version: int
    summary: SummaryResponseV3 | None = None


class EventItemV3(BaseModel):
    """批量上报的单条学习事件。"""

    client_event_id: str = Field(min_length=1)
    event_type: Literal[
        "word_lookup",
        "context_replay",
        "context_replay_completed",
        "study_dwell",
        "collect_word",
        "hint_opened",
        "exercise_skipped",
        "recommendation_selected",
    ]
    word_item_id: str | None = None
    word: str = ""
    round_id: str = ""
    task_id: str = ""
    duration_ms: int = Field(default=0, ge=0)
    occurred_at: str
    payload: dict[str, Any] = Field(default_factory=dict)


class EventBatchRequestV3(BaseModel):
    """`POST /ai/v3/events/batch` 请求体。"""

    events: list[EventItemV3] = Field(min_length=1, max_length=100)


class EventReceiptV3(BaseModel):
    """单条事件处理回执。"""

    client_event_id: str
    status: Literal["accepted", "duplicate", "rejected"]
    reason: str = ""


class EventBatchResponseV3(BaseModel):
    """`POST /ai/v3/events/batch` 响应。"""

    accepted: int
    duplicates: int
    rejected: int
    receipts: list[EventReceiptV3]


class PreferencesPatchRequestV3(BaseModel):
    """`PATCH /ai/v3/me/preferences` 请求体（每日目标默认次日生效，可选今日立即重排未完成项）。"""

    daily_goal: int | None = Field(default=None, ge=3, le=20)
    apply_goal_today: bool = False
    timezone: str | None = None
    theme_mode: ThemeMode | None = None
    reduced_motion: bool | None = None
    haptics_enabled: bool | None = None
    allow_research_events: bool | None = None
    allow_model_training: bool | None = None


class PreferencesResponseV3(BaseModel):
    """用户偏好与隐私授权状态响应。"""

    daily_goal: int
    pending_daily_goal: int | None = None
    pending_goal_effective_date: str | None = None
    timezone: str
    theme_mode: ThemeMode
    reduced_motion: bool
    haptics_enabled: bool
    allow_research_events: bool
    allow_model_training: bool
    consent_updated_at: str | None = None
