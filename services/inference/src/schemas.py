"""推理服务 HTTP 请求与响应模型定义（升级至 19 维教育特征，对旧版 9 维客户端 100% 向前兼容）。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """服务健康与模型加载状态探针响应。"""

    status: Literal["ok"]
    pb_connected: bool
    model_loaded: bool
    model_version: str | None
    threshold: float
    feature_columns: list[str]
    class_values: list[str]


class QuestionView(BaseModel):
    """下发给移动端的脱敏题目视图（严格不含 answer_index）。"""

    word: str
    stage: Literal["diagnostic", "consolidation", "transfer"]
    item_version: str
    difficulty_level: int
    prompt: str
    options: list[str]


class FeatureSnapshot(BaseModel):
    """轮次开始前冻结的 19 维防泄漏教育行为特征快照（兼容原 9 维字段）。"""

    # === 原 9 维基础特征 ===
    prior_review_count: int = Field(ge=0)
    hours_since_last_review: float | None = Field(default=None, ge=0.0)
    prior_unaided_count: int = Field(ge=0)
    prior_unaided_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    last_rating: Literal["forgot", "unsure", "remembered", "none"]
    pre_word_lookup_count: int = Field(ge=0)
    pre_context_replay_count: int = Field(ge=0)
    pre_study_seconds: float = Field(ge=0.0)
    word_difficulty_level: int = Field(ge=1, le=3)

    # === 新增 10 维深度教育心理、遗忘曲线与学习者画像特征 ===
    log_hours_since_last_review: float | None = Field(default=None, ge=0.0)
    est_retrievability: float | None = Field(default=None, ge=0.0, le=1.0)
    prior_consecutive_correct: int = Field(default=0, ge=0)
    last_first_answer_wrong: int = Field(default=-1, ge=-1, le=1)
    metacognition_gap: float | None = Field(default=None, ge=-1.0, le=1.0)
    learner_global_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    learner_total_rounds: int = Field(default=0, ge=0)
    learner_recent_3_wrong_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    lookup_to_replay_ratio: float = Field(default=0.0, ge=0.0)
    context_sentence_word_count: int = Field(default=0, ge=0)


class ReviewStartRequest(BaseModel):
    """发起或幂等恢复一轮复习的请求体。"""

    word_item_id: str = Field(min_length=1)
    client_round_id: str | None = Field(default=None, min_length=1, max_length=80)


class ReviewStartResponse(BaseModel):
    """开始复习响应：只下发无提示诊断题，首答提交前不剧透答案与风险提示。"""

    round_id: str
    word_item_id: str
    word: str
    question: QuestionView
    decision_source: Literal["default", "model"]
    model_version: str | None
    resumed: bool


class ReviewSubmitRequest(BaseModel):
    """提交无提示首答的请求体。"""

    round_id: str = Field(min_length=1)
    selected_index: int = Field(ge=0, le=10)
    client_event_id: str = Field(min_length=1, max_length=100)


class ReviewSubmitResponse(BaseModel):
    """服务端判分并揭示 AI 预测与动态教学反馈的响应体。"""

    round_id: str
    word: str
    first_answer_wrong: int = Field(ge=0, le=1)
    selected_index: int
    correct_index: int
    explanation: str
    decision_source: Literal["default", "model"]
    fallback_reason: str
    model_version: str | None
    p_error: float | None
    threshold: float
    recommended_action: Literal["normal_review", "replay_context", "transfer_challenge"]
    feedback_mode: Literal["error_remediation", "high_risk_replay", "low_risk_transfer", "normal_review"]
    feedback_title: str
    feedback_message: str
    next_task: QuestionView | None
    features_used: FeatureSnapshot
    duplicate_submit: bool


class ReviewPredictRequest(BaseModel):
    """独立查询/复核单轮预测结果的请求体。"""

    round_id: str = Field(min_length=1)
    word_item_id: str | None = None


class ReviewPredictResponse(BaseModel):
    """独立可观测预测响应，便于报告与录屏直接核对同一 round_id。"""

    round_id: str
    word: str
    decision_source: Literal["default", "model"]
    fallback_reason: str
    model_version: str | None
    p_error: float | None
    threshold: float
    recommended_action: Literal["normal_review", "replay_context", "transfer_challenge"]
    features_used: FeatureSnapshot


class ReviewFollowupRequest(BaseModel):
    """记录后续巩固/迁移练习、原句回听与三档自评的请求体。"""

    round_id: str = Field(min_length=1)
    action_taken: str = Field(min_length=1, max_length=60)
    replay_succeeded: bool = False
    followup_selected_index: int | None = Field(default=None, ge=0, le=10)
    followup_stage: Literal["consolidation", "transfer"] | None = None
    followup_item_version: str | None = None
    self_rating: Literal["forgot", "unsure", "remembered"]


class ReviewFollowupResponse(BaseModel):
    """后续练习与自评提交响应。"""

    round_id: str
    action_taken: str
    replay_succeeded: bool
    followup_answered: bool
    followup_correct: bool | None
    followup_explanation: str | None
    self_rating: Literal["forgot", "unsure", "remembered"]


class ParityCheckSample(BaseModel):
    """供内部一致性脚本校验单条特征输入的模型。"""

    features: FeatureSnapshot


class ParityCheckResponse(BaseModel):
    """返回模型原始出错概率与类别标签顺序。"""

    model_version: str
    p_error: float
    class_values: list[str]
    recommended_action: Literal["replay_context", "transfer_challenge"]
