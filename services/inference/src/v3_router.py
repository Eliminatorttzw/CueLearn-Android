"""CueLearn v3 FastAPI 路由层（/ai/v3/*），严格保持 v2 旧路由完全兼容。"""

from __future__ import annotations

from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

from src.pb_client import PocketBaseAuthError, PocketBaseClient
from src.v3_schemas import (
    EventBatchRequestV3,
    EventBatchResponseV3,
    PlanTodayRequestV3,
    PreferencesPatchRequestV3,
    PreferencesResponseV3,
    PriorityWordsResponseV3,
    ReviewFollowupRequestV3,
    ReviewFollowupResponseV3,
    ReviewStartRequestV3,
    ReviewStartResponseV3,
    ReviewSubmitRequestV3,
    ReviewSubmitResponseV3,
    SummaryResponseV3,
    TasksResponseV3,
    TrendsResponseV3,
)
from src.v3_service import V3AdaptiveService


def _get_v3_service(request: Request) -> V3AdaptiveService:
    svc = getattr(request.app.state, "v3_service", None)
    if svc is None:
        raise HTTPException(status_code=503, detail="v3 服务尚未初始化或已通过开关降级关闭")
    return svc


def _get_v3_user(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> dict[str, object]:
    if getattr(request.app.state, "v3_service", None) is None:
        raise HTTPException(status_code=503, detail="v3 服务已通过回滚开关降级关闭")
    pb: PocketBaseClient = request.app.state.pb
    try:
        return pb.verify_user_token(authorization)
    except PocketBaseAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="后端认证服务暂不可用") from exc


V3SvcDep = Annotated[V3AdaptiveService, Depends(_get_v3_service)]
V3UserDep = Annotated[dict[str, object], Depends(_get_v3_user)]

router = APIRouter(prefix="/ai/v3", tags=["v3-adaptive-ring"])


@router.post("/plans/today", response_model=SummaryResponseV3)
def post_plans_today(payload: PlanTodayRequestV3, user: V3UserDep, svc: V3SvcDep) -> SummaryResponseV3:
    """首次幂等建计划或按版本号校验显式重排今日未完成项。"""
    return svc.create_or_rebalance_today_plan(str(user["id"]), payload)


@router.get("/me/summary", response_model=SummaryResponseV3)
def get_me_summary(
    user: V3UserDep,
    svc: V3SvcDep,
    date: str | None = Query(default=None, description="YYYY-MM-DD 本地自然日"),
    timezone: str | None = Query(default=None, description="IANA 时区名"),
) -> SummaryResponseV3:
    """只读返回当日或历史指定日期的彩虹环四段进度、双目标风险覆盖与主操作建议。"""
    return svc.get_summary(str(user["id"]), date_str=date, timezone_name=timezone)


@router.get("/me/trends", response_model=TrendsResponseV3)
def get_me_trends(
    user: V3UserDep,
    svc: V3SvcDep,
    days: int = Query(default=7, description="7 或 30 天"),
    timezone: str | None = Query(default=None),
) -> TrendsResponseV3:
    """按用户当地自然日返回 7 天或 30 天可复算分子分母趋势序列。"""
    return svc.get_trends(str(user["id"]), days=days, timezone_name=timezone)


@router.get("/me/tasks", response_model=TasksResponseV3)
def get_me_tasks(
    user: V3UserDep,
    svc: V3SvcDep,
    date: str | None = Query(default=None),
    kind: str | None = Query(default=None),
    timezone: str | None = Query(default=None),
) -> TasksResponseV3:
    """按日期与可选区段（review/context/transfer/recheck）返回计划任务、已完成项与剩余到期回访。"""
    return svc.get_tasks(str(user["id"]), date_str=date, kind=kind, timezone_name=timezone)


@router.get("/me/priority-words", response_model=PriorityWordsResponseV3)
def get_me_priority_words(
    user: V3UserDep,
    svc: V3SvcDep,
    date: str | None = Query(default=None),
    timezone: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
) -> PriorityWordsResponseV3:
    """分页返回去重后的优先复习词明细，含独立的 now 与 retention_24h 预测对象与理由码。"""
    return svc.get_priority_words(
        str(user["id"]),
        date_str=date,
        timezone_name=timezone,
        page=page,
        per_page=per_page,
    )


@router.post("/review/start", response_model=ReviewStartResponseV3)
def post_review_start_v3(payload: ReviewStartRequestV3, user: V3UserDep, svc: V3SvcDep) -> ReviewStartResponseV3:
    """校验词条与任务归属，冻结 19 维特征与即时风险快照，下发不含答案的脱敏题面。"""
    return svc.start_review_v3(str(user["id"]), payload)


@router.post("/review/submit", response_model=ReviewSubmitResponseV3)
def post_review_submit_v3(payload: ReviewSubmitRequestV3, user: V3UserDep, svc: V3SvcDep) -> ReviewSubmitResponseV3:
    """服务端判分、幂等核销任务、按 7 级教学策略生成反馈与替代动作、安排/结算 24h 回访并刷新汇总版本号。"""
    return svc.submit_review_v3(str(user["id"]), payload)


@router.post("/review/followup", response_model=ReviewFollowupResponseV3)
def post_review_followup_v3(payload: ReviewFollowupRequestV3, user: V3UserDep, svc: V3SvcDep) -> ReviewFollowupResponseV3:
    """记录实际采纳动作、巩固/迁移题结果与三档自评，同步更新汇总快照。"""
    return svc.followup_review_v3(str(user["id"]), payload)


@router.post("/events/batch", response_model=EventBatchResponseV3)
def post_events_batch_v3(payload: EventBatchRequestV3, user: V3UserDep, svc: V3SvcDep) -> EventBatchResponseV3:
    """批量幂等接收客户端学习事件并逐条回执，严禁客户端注入判分或预测字段。"""
    return svc.ingest_event_batch(str(user["id"]), payload)


@router.get("/me/preferences", response_model=PreferencesResponseV3)
def get_me_preferences(user: V3UserDep, svc: V3SvcDep) -> PreferencesResponseV3:
    """读取当前用户的学习目标、时区、深浅主题、动效与可选数据采集授权。"""
    pref = svc.get_or_create_preferences(str(user["id"]))
    return svc.to_pref_response(pref)


@router.patch("/me/preferences", response_model=PreferencesResponseV3)
def patch_me_preferences(payload: PreferencesPatchRequestV3, user: V3UserDep, svc: V3SvcDep) -> PreferencesResponseV3:
    """更新每日目标（默认次日生效）、时区、深浅主题及可选数据采集授权。"""
    return svc.patch_preferences(str(user["id"]), payload)
