"""CueLearn 期末自适应复习与 Orange 模型推理 FastAPI 主入口。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Any, AsyncIterator
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from src.config import InferenceSettings
from src.features import compute_pre_round_features, format_pb_datetime, parse_pb_datetime
from src.pb_client import PocketBaseAuthError, PocketBaseClient, PocketBaseNotFoundError
from src.predictor import OrangeReviewPredictor
from src.v3_router import router as v3_router
from src.v3_service import V3AdaptiveService
from src.schemas import (
    FeatureSnapshot,
    HealthResponse,
    ParityCheckResponse,
    ParityCheckSample,
    QuestionView,
    ReviewFollowupRequest,
    ReviewFollowupResponse,
    ReviewPredictRequest,
    ReviewPredictResponse,
    ReviewStartRequest,
    ReviewStartResponse,
    ReviewSubmitRequest,
    ReviewSubmitResponse,
)


def _quote_pb_filter(value: str) -> str:
    """转义 PocketBase filter 字符串中的双引号与反斜杠，防注入。"""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _to_question_view(record: dict[str, Any]) -> QuestionView:
    """将题库记录脱敏转换为前端可见题目对象（严格剔除 answer_index）。"""
    return QuestionView(
        word=str(record["word"]),
        stage=record["stage"],
        item_version=str(record["item_version"]),
        difficulty_level=int(record.get("difficulty_level") or 2),
        prompt=str(record["prompt"]),
        options=[str(opt) for opt in record["options"]],
    )


def _build_feedback_copy(
    *,
    first_answer_wrong: int,
    decision_source: str,
    recommended_action: str,
    p_error: float | None,
) -> tuple[str, str, str]:
    """根据首答结果与 AI 预测动作生成清晰的教学反馈模式、标题与提示文案。"""
    if first_answer_wrong == 1:
        return (
            "error_remediation",
            "先回听原句再巩固",
            "本次无提示首答未命中，建议先查看解析并点击“回听原句”，再完成下方巩固题。",
        )
    if decision_source == "model" and recommended_action == "replay_context":
        pct = int(round((p_error or 0.0) * 100))
        return (
            "high_risk_replay",
            "答对了，但仍有遗忘风险",
            f"AI 模型结合你的学习记录估计出错风险为 {pct}%，建议回听原句后再做一道巩固题（也可跳过）。",
        )
    if decision_source == "model" and recommended_action == "transfer_challenge":
        pct = int(round((p_error or 0.0) * 100))
        return (
            "low_risk_transfer",
            "掌握稳固 · 进入新语境挑战",
            f"AI 模型评估你的出错风险较低（{pct}%），直接挑战下方的新语境迁移题。",
        )
    return (
        "normal_review",
        "普通复习模式",
        "当前词尚无历史行为或模型处于采集期，已完成无提示首答记录，请结合解析完成自评。",
    )


def get_pb(request: Request) -> PocketBaseClient:
    """从 FastAPI 应用状态取出 PocketBase 客户端实例。"""
    return request.app.state.pb


def get_predictor(request: Request) -> OrangeReviewPredictor:
    """从 FastAPI 应用状态取出 Orange 模型推理器实例。"""
    return request.app.state.predictor


def get_current_user(
    pb: Annotated[PocketBaseClient, Depends(get_pb)],
    authorization: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """校验前端携带的 PocketBase 登录 Token 并返回当前用户记录。"""
    try:
        return pb.verify_user_token(authorization)
    except PocketBaseAuthError as err:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(err)) from err


PBDep = Annotated[PocketBaseClient, Depends(get_pb)]
PredDep = Annotated[OrangeReviewPredictor, Depends(get_predictor)]
UserDep = Annotated[dict[str, Any], Depends(get_current_user)]


def create_app(
    settings: InferenceSettings | None = None,
    pb_client: PocketBaseClient | None = None,
    predictor: OrangeReviewPredictor | None = None,
    clock_fn: Any = None,
) -> FastAPI:
    """创建支持依赖注入的 FastAPI 应用实例，便于本地测试与生产部署复用。"""

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        cfg = settings or InferenceSettings.from_env()
        client = pb_client or PocketBaseClient(
            base_url=cfg.pb_url,
            admin_email=cfg.pb_admin_email,
            admin_password=cfg.pb_admin_password,
            timeout=cfg.http_timeout_seconds,
        )
        model_runner = predictor or OrangeReviewPredictor(
            model_path=cfg.model_pkcls_path,
            meta_path=cfg.model_meta_path,
            default_threshold=cfg.default_threshold,
        )
        application.state.settings = cfg
        application.state.pb = client
        application.state.predictor = model_runner
        application.state.v3_service = (
            V3AdaptiveService(
                pb=client,
                predictor=model_runner,
                clock_fn=clock_fn,
                allow_test_overrides=cfg.allow_test_overrides,
                enable_ring=cfg.enable_v3_ring,
                enable_v3_policy=cfg.enable_v3_policy,
            )
            if cfg.enable_v3_ring
            else None
        )
        try:
            yield
        finally:
            if pb_client is None:
                client.close()

    app = FastAPI(
        title="CueLearn 自适应复习与 Orange 推理服务",
        version="3.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v3_router)

    @app.get("/ai/health", response_model=HealthResponse)
    def health(pb: PBDep, model_runner: PredDep) -> HealthResponse:
        """返回 PocketBase 连通性与 Orange 模型加载状态。"""
        return HealthResponse(
            status="ok",
            pb_connected=pb.check_health(),
            model_loaded=model_runner.is_loaded,
            model_version=model_runner.model_version,
            threshold=model_runner.threshold,
            feature_columns=model_runner.feature_columns,
            class_values=model_runner.class_values,
        )

    @app.post("/ai/review/start", response_model=ReviewStartResponse)
    def start_review(payload: ReviewStartRequest, user: UserDep, pb: PBDep, model_runner: PredDep) -> ReviewStartResponse:
        """创建或幂等恢复复习轮次，冻结作答前 9 维特征并完成模型预测。"""
        user_id = str(user["id"])
        try:
            word_item = pb.get_record("vocabulary_items", payload.word_item_id)
        except PocketBaseNotFoundError as err:
            raise HTTPException(status_code=404, detail="词条不存在") from err

        if str(word_item.get("owner")) != user_id:
            raise HTTPException(status_code=403, detail="无权访问他人词条")

        word_text = str(word_item["word"]).strip().lower()

        # 1. 若携带 client_round_id 且已存在，严格幂等恢复原轮次
        if payload.client_round_id:
            existing_by_id = pb.list_records(
                "review_rounds",
                filter_expr=f'round_id = "{_quote_pb_filter(payload.client_round_id)}"',
                per_page=1,
            )
            if existing_by_id:
                rd = existing_by_id[0]
                if str(rd.get("owner")) != user_id:
                    raise HTTPException(status_code=403, detail="无权访问他人复习轮次")
                q_list = pb.list_records(
                    "course_questions",
                    filter_expr=(
                        f'word = "{_quote_pb_filter(str(rd["word"]))}" '
                        f'&& stage = "diagnostic" && item_version = "{_quote_pb_filter(str(rd["item_version"]))}"'
                    ),
                    per_page=1,
                )
                if not q_list:
                    raise HTTPException(status_code=404, detail="对应诊断题不存在")
                return ReviewStartResponse(
                    round_id=str(rd["round_id"]),
                    word_item_id=str(rd["word_item"]),
                    word=str(rd["word"]),
                    question=_to_question_view(q_list[0]),
                    decision_source=rd["decision_source"],
                    model_version=str(rd.get("model_version") or "") or None,
                    resumed=True,
                )

        # 2. 拉取该学习者全部轮次（一次查询同时支撑同词未完成恢复与跨词学习者全局能力画像）
        all_user_rounds = pb.list_records(
            "review_rounds",
            filter_expr=f'owner = "{_quote_pb_filter(user_id)}"',
            sort="-started_at",
            per_page=200,
        )
        prior_rounds = [rd for rd in all_user_rounds if str(rd.get("word_item")) == payload.word_item_id]
        for rd in prior_rounds:
            if not rd.get("first_answered"):
                q_list = pb.list_records(
                    "course_questions",
                    filter_expr=(
                        f'word = "{_quote_pb_filter(str(rd["word"]))}" '
                        f'&& stage = "diagnostic" && item_version = "{_quote_pb_filter(str(rd["item_version"]))}"'
                    ),
                    per_page=1,
                )
                if q_list:
                    return ReviewStartResponse(
                        round_id=str(rd["round_id"]),
                        word_item_id=str(rd["word_item"]),
                        word=str(rd["word"]),
                        question=_to_question_view(q_list[0]),
                        decision_source=rd["decision_source"],
                        model_version=str(rd.get("model_version") or "") or None,
                        resumed=True,
                    )

        # 3. 加载该词的全部无提示诊断题，优先挑选本用户尚未做过的题目版本
        diag_questions = pb.list_records(
            "course_questions",
            filter_expr=f'word = "{_quote_pb_filter(word_text)}" && stage = "diagnostic"',
            sort="item_version",
            per_page=20,
        )
        if not diag_questions:
            raise HTTPException(status_code=404, detail=f"词条 '{word_text}' 尚未配置课程诊断题")

        seen_versions = {str(rd.get("item_version")) for rd in prior_rounds if rd.get("first_answered")}
        chosen_q = next((q for q in diag_questions if str(q["item_version"]) not in seen_versions), diag_questions[len(prior_rounds) % len(diag_questions)])

        # 4. 严格以 started_at 为时间截断线，聚合并冻结 19 维防泄漏特征快照
        started_at = datetime.now(timezone.utc)
        prior_events = pb.list_records(
            "review_events",
            filter_expr=f'owner = "{_quote_pb_filter(user_id)}" && word_item = "{_quote_pb_filter(payload.word_item_id)}"',
            sort="reviewed_at",
            per_page=200,
        )
        prior_behaviors = pb.list_records(
            "study_behaviors",
            filter_expr=f'owner = "{_quote_pb_filter(user_id)}" && word = "{_quote_pb_filter(word_text)}"',
            sort="occurred_at",
            per_page=500,
        )
        word_contexts = pb.list_records(
            "word_contexts",
            filter_expr=f'owner = "{_quote_pb_filter(user_id)}" && word_item = "{_quote_pb_filter(payload.word_item_id)}"',
            per_page=5,
        )
        context_sentence = str(word_contexts[0].get("sentence", "")) if word_contexts else ""
        snapshot = compute_pre_round_features(
            started_at=started_at,
            word_difficulty_level=int(chosen_q.get("difficulty_level") or 2),
            prior_rounds=prior_rounds,
            prior_review_events=prior_events,
            prior_behaviors=prior_behaviors,
            all_user_rounds=all_user_rounds,
            context_sentence=context_sentence,
        )

        # 5. 执行 Orange 推理（或受控 default 路径）并写入 review_rounds
        outcome = model_runner.predict(snapshot)
        round_id = payload.client_round_id or f"r_{started_at.strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:6]}"
        pb.create_record(
            "review_rounds",
            {
                "owner": user_id,
                "round_id": round_id,
                "word_item": payload.word_item_id,
                "word": word_text,
                "item_version": str(chosen_q["item_version"]),
                "started_at": format_pb_datetime(started_at),
                "feature_snapshot": snapshot.model_dump(),
                "first_answered": False,
                "first_selected_index": 0,
                "first_answer_wrong": 0,
                "is_valid_training_sample": False,
                "decision_source": outcome.decision_source,
                "fallback_reason": outcome.fallback_reason,
                "model_version": outcome.model_version or "",
                "has_prediction": outcome.p_error is not None,
                "p_error": outcome.p_error if outcome.p_error is not None else 0.0,
                "recommended_action": outcome.recommended_action,
                "action_taken": "",
                "replay_succeeded": False,
                "followup_answered": False,
                "followup_correct": False,
                "submit_client_event_id": "",
            },
        )
        return ReviewStartResponse(
            round_id=round_id,
            word_item_id=payload.word_item_id,
            word=word_text,
            question=_to_question_view(chosen_q),
            decision_source=outcome.decision_source,
            model_version=outcome.model_version,
            resumed=False,
        )

    @app.post("/ai/review/submit", response_model=ReviewSubmitResponse)
    def submit_review(payload: ReviewSubmitRequest, user: UserDep, pb: PBDep, model_runner: PredDep) -> ReviewSubmitResponse:
        """服务端判分无提示首答，落库真实标签并返回动态教学反馈与后续任务。"""
        user_id = str(user["id"])
        rounds = pb.list_records(
            "review_rounds",
            filter_expr=f'round_id = "{_quote_pb_filter(payload.round_id)}"',
            per_page=1,
        )
        if not rounds:
            raise HTTPException(status_code=404, detail="复习轮次不存在")
        rd = rounds[0]
        if str(rd.get("owner")) != user_id:
            raise HTTPException(status_code=403, detail="无权提交他人复习轮次")

        word_text = str(rd["word"])
        q_list = pb.list_records(
            "course_questions",
            filter_expr=(
                f'word = "{_quote_pb_filter(word_text)}" '
                f'&& stage = "diagnostic" && item_version = "{_quote_pb_filter(str(rd["item_version"]))}"'
            ),
            per_page=1,
        )
        if not q_list:
            raise HTTPException(status_code=404, detail="诊断题不存在")
        question = q_list[0]
        correct_index = int(question.get("answer_index", 0))
        explanation = str(question["explanation"])

        duplicate = bool(rd.get("first_answered"))
        if duplicate:
            selected_index = int(rd.get("first_selected_index", 0))
            first_answer_wrong = int(rd.get("first_answer_wrong", 0))
        else:
            selected_index = payload.selected_index
            first_answer_wrong = 0 if selected_index == correct_index else 1
            now_str = format_pb_datetime(datetime.now(timezone.utc))
            rd = pb.update_record(
                "review_rounds",
                str(rd["id"]),
                {
                    "submitted_at": now_str,
                    "first_answered": True,
                    "first_selected_index": selected_index,
                    "first_answer_wrong": first_answer_wrong,
                    "is_valid_training_sample": True,
                    "submit_client_event_id": payload.client_event_id,
                },
            )

        decision_source = str(rd["decision_source"])
        recommended_action = str(rd["recommended_action"])
        p_error = float(rd["p_error"]) if rd.get("has_prediction") else None
        feedback_mode, feedback_title, feedback_message = _build_feedback_copy(
            first_answer_wrong=first_answer_wrong,
            decision_source=decision_source,
            recommended_action=recommended_action,
            p_error=p_error,
        )

        # 按动态教学策略挑选下一道练习题（巩固题 vs 新语境迁移题）
        next_stage = "transfer" if feedback_mode == "low_risk_transfer" else "consolidation"
        next_q_list = pb.list_records(
            "course_questions",
            filter_expr=f'word = "{_quote_pb_filter(word_text)}" && stage = "{next_stage}"',
            sort="item_version",
            per_page=5,
        )
        next_task = _to_question_view(next_q_list[0]) if next_q_list else None
        snapshot = FeatureSnapshot.model_validate(rd["feature_snapshot"])

        return ReviewSubmitResponse(
            round_id=str(rd["round_id"]),
            word=word_text,
            first_answer_wrong=first_answer_wrong,
            selected_index=selected_index,
            correct_index=correct_index,
            explanation=explanation,
            decision_source=decision_source,  # type: ignore[arg-type]
            fallback_reason=str(rd.get("fallback_reason") or ""),
            model_version=str(rd.get("model_version") or "") or None,
            p_error=p_error,
            threshold=model_runner.threshold,
            recommended_action=recommended_action,  # type: ignore[arg-type]
            feedback_mode=feedback_mode,  # type: ignore[arg-type]
            feedback_title=feedback_title,
            feedback_message=feedback_message,
            next_task=next_task,
            features_used=snapshot,
            duplicate_submit=duplicate,
        )

    @app.post("/ai/review/predict", response_model=ReviewPredictResponse)
    def predict_review(payload: ReviewPredictRequest, user: UserDep, pb: PBDep, model_runner: PredDep) -> ReviewPredictResponse:
        """幂等返回指定复习轮次的冻结特征与 AI 预测结果（供 App 与取证对照）。"""
        user_id = str(user["id"])
        rounds = pb.list_records(
            "review_rounds",
            filter_expr=f'round_id = "{_quote_pb_filter(payload.round_id)}"',
            per_page=1,
        )
        if not rounds:
            raise HTTPException(status_code=404, detail="复习轮次不存在")
        rd = rounds[0]
        if str(rd.get("owner")) != user_id:
            raise HTTPException(status_code=403, detail="无权查询他人复习轮次")
        if payload.word_item_id and str(rd.get("word_item")) != payload.word_item_id:
            raise HTTPException(status_code=400, detail="round_id 与 word_item_id 不匹配")

        p_error = float(rd["p_error"]) if rd.get("has_prediction") else None
        snapshot = FeatureSnapshot.model_validate(rd["feature_snapshot"])
        return ReviewPredictResponse(
            round_id=str(rd["round_id"]),
            word=str(rd["word"]),
            decision_source=rd["decision_source"],
            fallback_reason=str(rd.get("fallback_reason") or ""),
            model_version=str(rd.get("model_version") or "") or None,
            p_error=p_error,
            threshold=model_runner.threshold,
            recommended_action=rd["recommended_action"],
            features_used=snapshot,
        )

    @app.post("/ai/review/followup", response_model=ReviewFollowupResponse)
    def submit_followup(payload: ReviewFollowupRequest, user: UserDep, pb: PBDep) -> ReviewFollowupResponse:
        """记录学生对 AI 推荐的采纳情况、回听结果、巩固/迁移题作答及三档自评。"""
        user_id = str(user["id"])
        rounds = pb.list_records(
            "review_rounds",
            filter_expr=f'round_id = "{_quote_pb_filter(payload.round_id)}"',
            per_page=1,
        )
        if not rounds:
            raise HTTPException(status_code=404, detail="复习轮次不存在")
        rd = rounds[0]
        if str(rd.get("owner")) != user_id:
            raise HTTPException(status_code=403, detail="无权更新他人复习轮次")

        followup_answered = False
        followup_correct: bool | None = None
        followup_explanation: str | None = None
        if payload.followup_selected_index is not None and payload.followup_stage and payload.followup_item_version:
            fq_list = pb.list_records(
                "course_questions",
                filter_expr=(
                    f'word = "{_quote_pb_filter(str(rd["word"]))}" '
                    f'&& stage = "{_quote_pb_filter(payload.followup_stage)}" '
                    f'&& item_version = "{_quote_pb_filter(payload.followup_item_version)}"'
                ),
                per_page=1,
            )
            if fq_list:
                followup_answered = True
                followup_correct = payload.followup_selected_index == int(fq_list[0].get("answer_index", 0))
                followup_explanation = str(fq_list[0]["explanation"])

        pb.update_record(
            "review_rounds",
            str(rd["id"]),
            {
                "action_taken": payload.action_taken,
                "replay_succeeded": payload.replay_succeeded,
                "followup_answered": followup_answered,
                "followup_correct": bool(followup_correct) if followup_correct is not None else False,
                "self_rating": payload.self_rating,
            },
        )
        # 同步写入 review_events 保持与桌面端三档自评表结构兼容
        pb.create_record(
            "review_events",
            {
                "owner": user_id,
                "word_item": str(rd["word_item"]),
                "rating": payload.self_rating,
                "reviewed_at": format_pb_datetime(datetime.now(timezone.utc)),
            },
        )
        return ReviewFollowupResponse(
            round_id=str(rd["round_id"]),
            action_taken=payload.action_taken,
            replay_succeeded=payload.replay_succeeded,
            followup_answered=followup_answered,
            followup_correct=followup_correct,
            followup_explanation=followup_explanation,
            self_rating=payload.self_rating,
        )

    @app.post("/ai/debug/parity-check", response_model=ParityCheckResponse)
    def parity_check(payload: ParityCheckSample, model_runner: PredDep) -> ParityCheckResponse:
        """供部署自检脚本校验线上 .pkcls 推理概率与本机 Orange 完全一致（不写库）。"""
        if not model_runner.is_loaded or not model_runner.model_version:
            raise HTTPException(status_code=503, detail="模型尚未加载，无法执行一致性校验")
        p_error = model_runner.predict_raw_probability(payload.features)
        action = "replay_context" if p_error >= model_runner.threshold else "transfer_challenge"
        return ParityCheckResponse(
            model_version=model_runner.model_version,
            p_error=p_error,
            class_values=model_runner.class_values,
            recommended_action=action,
        )

    return app


def get_asgi_app() -> FastAPI:
    """供 uvicorn --factory src.main:get_asgi_app 启动的工厂函数。"""
    return create_app()
