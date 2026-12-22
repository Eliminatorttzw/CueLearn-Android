"""CueLearn v3 核心业务服务：日计划生成、彩虹学习环聚合、双目标缓存预测、7 级复习闭环与 24h 回访锚点管理。"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from src.features import compute_pre_round_features, format_pb_datetime, parse_pb_datetime
from src.pb_client import PocketBaseClient, PocketBaseNotFoundError
from src.predictor import OrangeReviewPredictor
from src.schemas import FeatureSnapshot
from src.v3_policy import (
    POLICY_VERSION,
    SEGMENT_ORDER,
    allocate_segment_goals,
    build_anchor_window,
    compute_ring_geometry,
    evaluate_7_level_policy,
    evaluate_recheck_window,
    suggest_default_daily_goal,
)
from src.v3_schemas import (
    DualRiskSummaryV3,
    EventBatchRequestV3,
    EventBatchResponseV3,
    EventReceiptV3,
    NextActionV3,
    PlanTaskItemV3,
    PlanTodayRequestV3,
    PreferencesPatchRequestV3,
    PreferencesResponseV3,
    PriorityWordItemV3,
    PriorityWordsResponseV3,
    QuestionViewV3,
    ReviewFollowupRequestV3,
    ReviewFollowupResponseV3,
    ReviewStartRequestV3,
    ReviewStartResponseV3,
    ReviewSubmitRequestV3,
    ReviewSubmitResponseV3,
    RiskTargetSummaryV3,
    SegmentKind,
    SummaryResponseV3,
    TargetPredictionDetailV3,
    TasksResponseV3,
    TrendDayV3,
    TrendsResponseV3,
)


def _quote(val: str) -> str:
    return val.replace("\\", "\\\\").replace('"', '\\"')


def _safe_zoneinfo(tz_name: str | None) -> tuple[str, ZoneInfo]:
    candidate = (tz_name or "Asia/Shanghai").strip() or "Asia/Shanghai"
    try:
        return candidate, ZoneInfo(candidate)
    except Exception:
        return "Asia/Shanghai", ZoneInfo("Asia/Shanghai")


def _local_date_str(now_utc: datetime, tz_name: str | None) -> tuple[str, str]:
    clean_tz, zi = _safe_zoneinfo(tz_name)
    return now_utc.astimezone(zi).strftime("%Y-%m-%d"), clean_tz


def _to_q_view_v3(q: dict[str, Any], *, is_recheck: bool = False) -> QuestionViewV3:
    stage = str(q.get("stage") or "diagnostic")
    if stage not in ("diagnostic", "consolidation", "transfer", "recheck"):
        stage = "diagnostic"
    return QuestionViewV3(
        word=str(q["word"]),
        stage=stage,  # type: ignore[arg-type]
        item_version=str(q["item_version"]),
        difficulty_level=int(q.get("difficulty_level") or 2),
        prompt=str(q["prompt"]),
        options=[str(o) for o in (q.get("options") or [])],
        format=str(q.get("format") or "meaning_mcq"),
        context_id=str(q.get("context_id") or ""),
        sense_id=str(q.get("sense_id") or ""),
        is_recheck=is_recheck or stage == "recheck",
    )


class V3AdaptiveService:
    """封装 v3 彩虹学习环、日计划、回访锚点、7 级教学决策与只读风险批量缓存。"""

    def __init__(
        self,
        pb: PocketBaseClient,
        predictor: OrangeReviewPredictor,
        *,
        clock_fn: Any = None,
        allow_test_overrides: bool = False,
        enable_ring: bool = True,
        enable_v3_policy: bool = True,
    ) -> None:
        self._pb = pb
        self._predictor = predictor
        self._clock_fn = clock_fn or (lambda: datetime.now(timezone.utc))
        self._allow_test_overrides = allow_test_overrides
        self._enable_ring = enable_ring
        self._enable_v3_policy = enable_v3_policy
        # 按账户 + 时间桶隔离的只读预测缓存：避免首页 N 次重复计算
        self._risk_cache: dict[tuple[str, str, str, str], TargetPredictionDetailV3] = {}
        self._cache_lock = threading.Lock()
        # 仅隔离测试可注入的边界概率覆盖 (owner, word_item_id) -> float | None
        self._test_prob_overrides: dict[tuple[str, str], tuple[bool, float | None]] = {}

    def now_utc(self) -> datetime:
        """返回当前 UTC 时间（测试中可通过可控时钟注入验证 20h/24h/32h 窗口）。"""
        return self._clock_fn()

    def set_test_probability_override(self, user_id: str, word_item_id: str, prob: float | None) -> None:
        """仅在允许隔离测试覆盖时注入指定词的预测概率，用于 T03 阈值边界测试。"""
        if not self._allow_test_overrides:
            raise RuntimeError("生产环境禁止注入测试概率覆盖")
        self._test_prob_overrides[(user_id, word_item_id)] = (True, prob)
        self.invalidate_user_cache(user_id)

    def clear_test_probability_overrides(self) -> None:
        """清理全部隔离测试概率覆盖。"""
        self._test_prob_overrides.clear()

    def invalidate_user_cache(self, user_id: str) -> None:
        """账号状态变更或提交答案后立即失效该账号的只读预测缓存。"""
        with self._cache_lock:
            keys = [k for k in self._risk_cache if k[0] == user_id]
            for k in keys:
                del self._risk_cache[k]

    # ==================== 用户偏好与隐私授权 ====================

    def get_or_create_preferences(self, user_id: str, default_tz: str = "Asia/Shanghai") -> dict[str, Any]:
        rows = self._pb.list_records(
            "user_preferences_v3",
            filter_expr=f'owner = "{_quote(user_id)}"',
            per_page=1,
        )
        if rows:
            pref = rows[0]
            # 若待生效目标已到达生效日，自动生效
            now_dt = self.now_utc()
            today_str, _ = _local_date_str(now_dt, str(pref.get("timezone") or default_tz))
            eff = str(pref.get("pending_goal_effective_date") or "")
            pending_goal = int(pref.get("pending_daily_goal") or 0)
            if pending_goal >= 3 and eff and today_str >= eff:
                pref = self._pb.update_record(
                    "user_preferences_v3",
                    str(pref["id"]),
                    {
                        "daily_goal": pending_goal,
                        "pending_daily_goal": 0,
                        "pending_goal_effective_date": "",
                    },
                )
            return pref

        # 新用户：按最近 14 天历史汇总计算推荐默认目标（不足 3 天默认 5）
        summaries = self._pb.list_records(
            "daily_summaries_v3",
            filter_expr=f'owner = "{_quote(user_id)}"',
            sort="-local_date",
            per_page=14,
        )
        suggested = suggest_default_daily_goal([int(s.get("total_done") or 0) for s in summaries])
        clean_tz, _ = _safe_zoneinfo(default_tz)
        return self._pb.create_record(
            "user_preferences_v3",
            {
                "owner": user_id,
                "daily_goal": suggested,
                "pending_daily_goal": 0,
                "pending_goal_effective_date": "",
                "timezone": clean_tz,
                "theme_mode": "system",
                "reduced_motion": False,
                "haptics_enabled": True,
                "allow_research_events": True,
                "allow_model_training": False,
                "consent_updated_at": format_pb_datetime(self.now_utc()),
            },
        )

    def to_pref_response(self, pref: dict[str, Any]) -> PreferencesResponseV3:
        pending_val = int(pref.get("pending_daily_goal") or 0)
        return PreferencesResponseV3(
            daily_goal=int(pref.get("daily_goal") or 5),
            pending_daily_goal=pending_val if pending_val >= 3 else None,
            pending_goal_effective_date=str(pref.get("pending_goal_effective_date") or "") or None,
            timezone=str(pref.get("timezone") or "Asia/Shanghai"),
            theme_mode=(str(pref.get("theme_mode") or "system") if pref.get("theme_mode") in ("system", "dark", "light") else "system"),  # type: ignore[arg-type]
            reduced_motion=bool(pref.get("reduced_motion", False)),
            haptics_enabled=bool(pref.get("haptics_enabled", True)),
            allow_research_events=bool(pref.get("allow_research_events", True)),
            allow_model_training=bool(pref.get("allow_model_training", False)),
            consent_updated_at=str(pref.get("consent_updated_at") or "") or None,
        )

    def patch_preferences(self, user_id: str, payload: PreferencesPatchRequestV3) -> PreferencesResponseV3:
        pref = self.get_or_create_preferences(user_id)
        now_dt = self.now_utc()
        tz_name = str(pref.get("timezone") or "Asia/Shanghai")
        updates: dict[str, Any] = {}

        if payload.timezone is not None:
            clean_tz, _ = _safe_zoneinfo(payload.timezone)
            updates["timezone"] = clean_tz
            tz_name = clean_tz
        if payload.theme_mode is not None:
            updates["theme_mode"] = payload.theme_mode
        if payload.reduced_motion is not None:
            updates["reduced_motion"] = payload.reduced_motion
        if payload.haptics_enabled is not None:
            updates["haptics_enabled"] = payload.haptics_enabled
        if payload.allow_research_events is not None:
            updates["allow_research_events"] = payload.allow_research_events
            updates["consent_updated_at"] = format_pb_datetime(now_dt)
        if payload.allow_model_training is not None:
            updates["allow_model_training"] = payload.allow_model_training
            updates["consent_updated_at"] = format_pb_datetime(now_dt)

        if payload.daily_goal is not None:
            today_str, zi = _safe_zoneinfo(tz_name)
            local_today = now_dt.astimezone(zi)
            if payload.apply_goal_today:
                updates["daily_goal"] = payload.daily_goal
                updates["pending_daily_goal"] = 0
                updates["pending_goal_effective_date"] = ""
            else:
                tomorrow_str = (local_today + timedelta(days=1)).strftime("%Y-%m-%d")
                updates["pending_daily_goal"] = payload.daily_goal
                updates["pending_goal_effective_date"] = tomorrow_str

        if updates:
            pref = self._pb.update_record("user_preferences_v3", str(pref["id"]), updates)
            if payload.daily_goal is not None and payload.apply_goal_today:
                local_date, clean_tz = _local_date_str(now_dt, tz_name)
                self.ensure_daily_plan(user_id, local_date=local_date, timezone_name=clean_tz, rebalance=True)
        return self.to_pref_response(pref)

    # ==================== 题库与只读双目标风险批量计算 ====================

    def _load_approved_questions_by_word(self) -> dict[str, list[dict[str, Any]]]:
        rows = self._pb.list_records("course_questions", per_page=500)
        by_word: dict[str, list[dict[str, Any]]] = {}
        for q in rows:
            status = str(q.get("review_status") or "approved")
            if status != "approved":
                continue
            w = str(q.get("word") or "").strip().lower()
            if w:
                by_word.setdefault(w, []).append(q)
        return by_word

    def _predict_word_now_readonly(
        self,
        *,
        user_id: str,
        vocab_item: dict[str, Any],
        as_of: datetime,
        word_difficulty: int,
        all_user_rounds: list[dict[str, Any]],
        all_user_events: list[dict[str, Any]],
        all_user_behaviors: list[dict[str, Any]],
        contexts_by_word_id: dict[str, str],
    ) -> tuple[TargetPredictionDetailV3, FeatureSnapshot]:
        word_id = str(vocab_item["id"])
        word_text = str(vocab_item["word"]).strip().lower()
        prior_rounds = [r for r in all_user_rounds if str(r.get("word_item")) == word_id]
        prior_events = [e for e in all_user_events if str(e.get("word_item")) == word_id]
        prior_behaviors = [b for b in all_user_behaviors if str(b.get("word") or "").strip().lower() == word_text]
        ctx_sentence = contexts_by_word_id.get(word_id, "")

        snapshot = compute_pre_round_features(
            started_at=as_of,
            word_difficulty_level=word_difficulty,
            prior_rounds=prior_rounds,
            prior_review_events=prior_events,
            prior_behaviors=prior_behaviors,
            all_user_rounds=all_user_rounds,
            context_sentence=ctx_sentence,
        )

        # 隔离测试覆盖优先（仅测试模式开启）
        if self._allow_test_overrides and (user_id, word_id) in self._test_prob_overrides:
            _, ov_prob = self._test_prob_overrides[(user_id, word_id)]
            th = self._predictor.threshold
            if ov_prob is None:
                return (
                    TargetPredictionDetailV3(
                        target="now",
                        probability=None,
                        band="unknown",
                        as_of=format_pb_datetime(as_of),
                        valid_until=format_pb_datetime(as_of + timedelta(minutes=15)),
                        model_version=self._predictor.model_version,
                        unavailable_reason="test_null_probability",
                    ),
                    snapshot,
                )
            band = "high" if ov_prob >= th else "low"
            return (
                TargetPredictionDetailV3(
                    target="now",
                    probability=ov_prob,
                    band=band,
                    as_of=format_pb_datetime(as_of),
                    valid_until=format_pb_datetime(as_of + timedelta(minutes=15)),
                    model_version=self._predictor.model_version or "test-override",
                    unavailable_reason="",
                ),
                snapshot,
            )

        # 15 分钟时间桶批量缓存
        bucket = as_of.strftime("%Y%m%d%H") + f"_{as_of.minute // 15}"
        cache_key = (user_id, word_id, bucket, str(self._predictor.model_version or "none"))
        with self._cache_lock:
            cached = self._risk_cache.get(cache_key)
        if cached is not None:
            return cached, snapshot

        outcome = self._predictor.predict(snapshot)
        if outcome.decision_source == "model" and outcome.p_error is not None:
            band = "high" if outcome.p_error >= outcome.threshold else "low"
            detail = TargetPredictionDetailV3(
                target="now",
                probability=outcome.p_error,
                band=band,
                as_of=format_pb_datetime(as_of),
                valid_until=format_pb_datetime(as_of + timedelta(minutes=15)),
                model_version=outcome.model_version,
                unavailable_reason="",
            )
        else:
            detail = TargetPredictionDetailV3(
                target="now",
                probability=None,
                band="unknown",
                as_of=format_pb_datetime(as_of),
                valid_until=format_pb_datetime(as_of + timedelta(minutes=15)),
                model_version=outcome.model_version,
                unavailable_reason=outcome.fallback_reason or "insufficient_history",
            )

        with self._cache_lock:
            self._risk_cache[cache_key] = detail
        return detail, snapshot

    def _build_word_risk_and_priority(
        self,
        *,
        user_id: str,
        as_of: datetime,
        vocab_items: list[dict[str, Any]],
        questions_by_word: dict[str, list[dict[str, Any]]],
        all_user_rounds: list[dict[str, Any]],
        all_user_events: list[dict[str, Any]],
        all_user_behaviors: list[dict[str, Any]],
        contexts_by_word_id: dict[str, str],
        open_anchors: list[dict[str, Any]],
        pending_tasks_by_word: dict[str, dict[str, Any]],
    ) -> tuple[DualRiskSummaryV3, list[PriorityWordItemV3], dict[str, TargetPredictionDetailV3]]:
        """批量计算全部有题词条的 A（即时风险）与 B（次日保持风险，现阶段诚实报 insufficient_data）并去重生成优先词列表。"""
        anchor_by_word: dict[str, dict[str, Any]] = {}
        for anc in open_anchors:
            if str(anc.get("horizon")) == "24h" and str(anc.get("status")) == "open":
                anchor_by_word[str(anc["word_item"])] = anc

        eligible_now = 0
        scored_now = 0
        high_now = 0
        eligible_b = len(anchor_by_word)

        priority_items: list[PriorityWordItemV3] = []
        now_details_map: dict[str, TargetPredictionDetailV3] = {}

        for v in vocab_items:
            word_id = str(v["id"])
            word_text = str(v["word"]).strip().lower()
            q_list = questions_by_word.get(word_text) or []
            if not q_list:
                continue  # 无题词条不进入模型覆盖分母与客观得分
            eligible_now += 1
            diff = int(q_list[0].get("difficulty_level") or 2)
            now_detail, _ = self._predict_word_now_readonly(
                user_id=user_id,
                vocab_item=v,
                as_of=as_of,
                word_difficulty=diff,
                all_user_rounds=all_user_rounds,
                all_user_events=all_user_events,
                all_user_behaviors=all_user_behaviors,
                contexts_by_word_id=contexts_by_word_id,
            )
            now_details_map[word_id] = now_detail
            if now_detail.probability is not None:
                scored_now += 1
                if now_detail.band == "high":
                    high_now += 1

            anc = anchor_by_word.get(word_id)
            b_detail = TargetPredictionDetailV3(
                target="retention_24h",
                probability=None,
                band="unknown",
                as_of=format_pb_datetime(as_of),
                valid_until=str(anc.get("window_end") or "") or None if anc else None,
                model_version=None,
                unavailable_reason="insufficient_data",
                anchor_id=str(anc.get("anchor_id")) if anc else None,
                window_start=str(anc.get("window_start")) if anc else None,
                window_end=str(anc.get("window_end")) if anc else None,
            )

            # 判定是否纳入去重优先列表（模型高风险 / 近期未纠正错答 / 即将到期回访）
            reason_codes: list[str] = []
            evidence: list[str] = []
            word_rounds = [r for r in all_user_rounds if str(r.get("word_item")) == word_id and r.get("first_answered")]
            word_rounds.sort(key=lambda r: parse_pb_datetime(r.get("submitted_at") or r.get("started_at")) or datetime.min.replace(tzinfo=timezone.utc))
            if word_rounds and int(word_rounds[-1].get("first_answer_wrong") or 0) == 1:
                reason_codes.append("prior_independent_error")
                evidence.append("最近一次独立无提示首答未命中")
            if now_detail.band == "high" and now_detail.probability is not None:
                reason_codes.append("high_now_risk")
                evidence.append(f"模型预测即时出错风险 {now_detail.probability * 100:.1f}%")
            if anc is not None:
                ws = parse_pb_datetime(anc.get("window_start"))
                we = parse_pb_datetime(anc.get("window_end"))
                if ws and we and as_of < we:
                    if as_of >= ws:
                        reason_codes.append("recheck_due_now")
                        evidence.append("24 小时独立复测已进入有效窗口")
                    elif (ws - as_of).total_seconds() <= 6 * 3600:
                        reason_codes.append("recheck_due_soon")
                        evidence.append("24 小时独立复测即将到期")

            if reason_codes:
                task_row = pending_tasks_by_word.get(word_id)
                priority_items.append(
                    PriorityWordItemV3(
                        word_id=word_id,
                        display_word=str(v["word"]),
                        meaning=str(v.get("meaning") or ""),
                        reason_codes=reason_codes,
                        evidence=evidence,
                        next_task_id=str(task_row["task_id"]) if task_row else None,
                        next_task_kind=str(task_row["kind"]) if task_row else None,  # type: ignore[arg-type]
                        now=now_detail,
                        retention_24h=b_detail,
                    )
                )

        # 稳定排序：回访到期 > 近期未纠正错答 > 高风险概率降序 > word_id
        def _prio_key(item: PriorityWordItemV3) -> tuple[int, int, float, str]:
            has_rc = 0 if ("recheck_due_now" in item.reason_codes or "recheck_due_soon" in item.reason_codes) else 1
            has_err = 0 if "prior_independent_error" in item.reason_codes else 1
            p_sort = -(item.now.probability if item.now.probability is not None else -1.0)
            return (has_rc, has_err, p_sort, item.word_id)

        priority_items.sort(key=_prio_key)

        # A 状态判定（保证 high <= scored <= eligible；无预测时 high=None）
        if not self._predictor.is_loaded and not self._allow_test_overrides:
            now_status = "unavailable"
            now_high_out: int | None = None
            now_reason = "model_not_deployed"
        elif eligible_now == 0:
            now_status = "insufficient_data"
            now_high_out = None
            now_reason = "no_eligible_words"
        elif scored_now == 0:
            now_status = "insufficient_data"
            now_high_out = None
            now_reason = "no_prior_history"
        elif scored_now < eligible_now:
            now_status = "partial"
            now_high_out = high_now
            now_reason = "partial_history_coverage"
        else:
            now_status = "ready"
            now_high_out = high_now
            now_reason = ""

        dual_risk = DualRiskSummaryV3(
            now=RiskTargetSummaryV3(
                status=now_status,  # type: ignore[arg-type]
                eligible=eligible_now,
                scored=scored_now,
                high=now_high_out,
                model_version=self._predictor.model_version if scored_now > 0 else None,
                threshold=self._predictor.threshold if scored_now > 0 else None,
                unavailable_reason=now_reason,
            ),
            retention_24h=RiskTargetSummaryV3(
                status="insufficient_data",
                eligible=eligible_b,
                scored=0,
                high=None,
                model_version=None,
                threshold=None,
                unavailable_reason="正在积累次日复测记录（启用门槛：≥30名学习者且≥300条成熟标签）",
            ),
        )
        return dual_risk, priority_items, now_details_map

    # ==================== 日计划生成、重排与摘要汇总 ====================

    def ensure_daily_plan(
        self,
        user_id: str,
        *,
        local_date: str | None = None,
        timezone_name: str | None = None,
        rebalance: bool = False,
        expected_plan_version: int | None = None,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """幂等创建或读取指定本地自然日的学习计划；支持按版本校验显式重排未完成项。"""
        now_dt = self.now_utc()
        pref = self.get_or_create_preferences(user_id, default_tz=timezone_name or "Asia/Shanghai")
        effective_tz = timezone_name or str(pref.get("timezone") or "Asia/Shanghai")
        target_date, clean_tz = (local_date, _safe_zoneinfo(effective_tz)[0]) if local_date else _local_date_str(now_dt, effective_tz)

        existing_plans = self._pb.list_records(
            "daily_plans_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && local_date = "{_quote(target_date)}"',
            per_page=1,
        )
        if existing_plans and not rebalance:
            plan = existing_plans[0]
            items = self._pb.list_records(
                "daily_plan_items_v3",
                filter_expr=f'owner = "{_quote(user_id)}" && plan_id = "{_quote(str(plan["plan_id"]))}"',
                sort="priority_rank",
                per_page=200,
            )
            # 若原先为空计划（用户刚导入词条），自动补全今日计划项
            if int(plan.get("daily_goal") or 0) == 0 and not items:
                rebalance = True
            else:
                return plan, items

        if existing_plans and rebalance:
            plan = existing_plans[0]
            cur_ver = int(plan.get("plan_version") or 1)
            if expected_plan_version is not None and expected_plan_version != cur_ver:
                raise HTTPException(status_code=409, detail=f"计划版本冲突：当前版本 {cur_ver}，请求版本 {expected_plan_version}")

        # 收集当前用户候选词条、题库与开放回访
        vocab_items = self._pb.list_records("vocabulary_items", filter_expr=f'owner = "{_quote(user_id)}"', per_page=200)
        questions_by_word = self._load_approved_questions_by_word()
        all_rounds = self._pb.list_records("review_rounds", filter_expr=f'owner = "{_quote(user_id)}"', sort="started_at", per_page=500)
        all_events = self._pb.list_records("review_events", filter_expr=f'owner = "{_quote(user_id)}"', sort="reviewed_at", per_page=500)
        all_behaviors = self._pb.list_records("study_behaviors", filter_expr=f'owner = "{_quote(user_id)}"', sort="occurred_at", per_page=500)
        contexts = self._pb.list_records("word_contexts", filter_expr=f'owner = "{_quote(user_id)}"', per_page=300)
        contexts_by_word_id = {str(c["word_item"]): str(c.get("sentence") or "") for c in contexts}
        open_anchors = self._pb.list_records(
            "recheck_anchors_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && status = "open"',
            sort="window_end",
            per_page=100,
        )

        # 筛选有效窗口内或今日即将到期的 24h 回访
        due_rechecks: list[dict[str, Any]] = []
        recheck_word_ids: set[str] = set()
        for anc in open_anchors:
            we = parse_pb_datetime(anc.get("window_end"))
            ws = parse_pb_datetime(anc.get("window_start"))
            if not ws or not we:
                continue
            if now_dt >= we:
                self._pb.update_record(
                    "recheck_anchors_v3",
                    str(anc["id"]),
                    {"status": "expired", "unavailable_reason": "after_valid_window"},
                )
                continue
            if now_dt >= ws or (ws - now_dt).total_seconds() <= 12 * 3600:
                w_text = str(anc.get("word") or "").strip().lower()
                if any(q.get("stage") in ("recheck", "diagnostic") for q in questions_by_word.get(w_text, [])):
                    due_rechecks.append(anc)
                    recheck_word_ids.add(str(anc["word_item"]))

        # 对其余有题词条按稳定键排序（未纠正错答 > 高风险 > 距上次间隔长 > 稳定 word_id）
        eligible_vocab = [
            v for v in vocab_items if str(v.get("word") or "").strip().lower() in questions_by_word
        ]
        _, _, now_map = self._build_word_risk_and_priority(
            user_id=user_id,
            as_of=now_dt,
            vocab_items=eligible_vocab,
            questions_by_word=questions_by_word,
            all_user_rounds=all_rounds,
            all_user_events=all_events,
            all_user_behaviors=all_behaviors,
            contexts_by_word_id=contexts_by_word_id,
            open_anchors=due_rechecks,
            pending_tasks_by_word={},
        )

        def _word_rank_key(v: dict[str, Any]) -> tuple[int, int, float, str]:
            wid = str(v["id"])
            w_rounds = [r for r in all_rounds if str(r.get("word_item")) == wid and r.get("first_answered")]
            w_rounds.sort(key=lambda r: parse_pb_datetime(r.get("submitted_at") or r.get("started_at")) or datetime.min.replace(tzinfo=timezone.utc))
            has_recent_err = 0 if (w_rounds and int(w_rounds[-1].get("first_answer_wrong") or 0) == 1) else 1
            nd = now_map.get(wid)
            is_high = 0 if (nd and nd.band == "high") else 1
            if w_rounds:
                last_t = parse_pb_datetime(w_rounds[-1].get("submitted_at") or w_rounds[-1].get("started_at")) or now_dt
                hours_ago = (now_dt - last_t).total_seconds() / 3600.0
            else:
                hours_ago = 9999.0
            return (has_recent_err, is_high, -hours_ago, wid)

        non_recheck_vocab = [v for v in eligible_vocab if str(v["id"]) not in recheck_word_ids]
        non_recheck_vocab.sort(key=_word_rank_key)

        # 确定可用题池
        avail_review_words = list(non_recheck_vocab)
        avail_context_words = [
            v for v in non_recheck_vocab
            if any(q.get("stage") == "consolidation" for q in questions_by_word.get(str(v["word"]).lower(), []))
        ]
        avail_transfer_words = [
            v for v in non_recheck_vocab
            if any(q.get("stage") == "transfer" for q in questions_by_word.get(str(v["word"]).lower(), []))
        ]

        daily_goal = int(pref.get("daily_goal") or 5)
        seg_goals, _ = allocate_segment_goals(
            daily_goal=daily_goal,
            available_recheck=len(due_rechecks),
            available_review=len(avail_review_words),
            available_context=len(avail_context_words),
            available_transfer=len(avail_transfer_words),
        )

        # 保留已完成项（重排场景），仅替换未完成项
        existing_completed_items: list[dict[str, Any]] = []
        if existing_plans:
            plan = existing_plans[0]
            plan_id = str(plan["plan_id"])
            old_items = self._pb.list_records(
                "daily_plan_items_v3",
                filter_expr=f'owner = "{_quote(user_id)}" && plan_id = "{_quote(plan_id)}"',
                per_page=200,
            )
            for it in old_items:
                if it.get("completed"):
                    existing_completed_items.append(it)
                elif str(it.get("status")) == "pending":
                    self._pb.update_record("daily_plan_items_v3", str(it["id"]), {"status": "replaced"})
            new_ver = int(plan.get("plan_version") or 1) + 1
            new_sum_ver = int(plan.get("summary_version") or 1) + 1
            plan = self._pb.update_record(
                "daily_plans_v3",
                str(plan["id"]),
                {
                    "plan_version": new_ver,
                    "daily_goal": sum(seg_goals.values()),
                    "segments_goal": seg_goals,
                    "summary_version": new_sum_ver,
                    "revision_reason": "user_rebalance" if rebalance else "auto_init",
                },
            )
        else:
            plan_id = f"plan_{target_date.replace('-', '')}_{uuid4().hex[:8]}"
            new_ver = 1
            try:
                plan = self._pb.create_record(
                    "daily_plans_v3",
                    {
                        "owner": user_id,
                        "plan_id": plan_id,
                        "local_date": target_date,
                        "timezone": clean_tz,
                        "plan_version": 1,
                        "daily_goal": sum(seg_goals.values()),
                        "segments_goal": seg_goals,
                        "summary_version": 1,
                        "status": "active",
                        "revision_reason": "",
                    },
                )
            except RuntimeError:
                # 并发创建命中 (owner, local_date) 唯一索引 -> 直接读取已建计划实现幂等
                retry = self._pb.list_records(
                    "daily_plans_v3",
                    filter_expr=f'owner = "{_quote(user_id)}" && local_date = "{_quote(target_date)}"',
                    per_page=1,
                )
                if not retry:
                    raise
                plan = retry[0]
                items = self._pb.list_records(
                    "daily_plan_items_v3",
                    filter_expr=f'owner = "{_quote(user_id)}" && plan_id = "{_quote(str(plan["plan_id"]))}"',
                    sort="priority_rank",
                    per_page=200,
                )
                return plan, items

        # 创建计划任务项（避免同词回访与普通题重复核销）
        created_items: list[dict[str, Any]] = list(existing_completed_items)
        done_by_kind: dict[str, int] = {k: 0 for k in SEGMENT_ORDER}
        done_words_by_kind: dict[str, set[str]] = {k: set() for k in SEGMENT_ORDER}
        for it in existing_completed_items:
            k = str(it.get("kind"))
            done_by_kind[k] = done_by_kind.get(k, 0) + 1
            done_words_by_kind.setdefault(k, set()).add(str(it.get("word_item")))

        rank_cursor = len(created_items) + 1

        def _add_task(
            kind: SegmentKind,
            word_item_id: str,
            word_text: str,
            reasons: list[str],
            evidences: list[str],
            anchor: dict[str, Any] | None = None,
        ) -> None:
            nonlocal rank_cursor
            task_id = f"task_{target_date.replace('-', '')}_{kind[:3]}_{uuid4().hex[:8]}"
            payload: dict[str, Any] = {
                "owner": user_id,
                "plan_id": str(plan["plan_id"]),
                "local_date": target_date,
                "plan_version": new_ver,
                "task_id": task_id,
                "kind": kind,
                "word_item": word_item_id,
                "word": word_text,
                "priority_rank": rank_cursor,
                "reason_codes": reasons,
                "evidence": evidences,
                "anchor_id": str(anchor["anchor_id"]) if anchor else "",
                "due_at": str(anchor["window_end"]) if anchor else format_pb_datetime(now_dt + timedelta(hours=12)),
                "window_start": str(anchor["window_start"]) if anchor else "",
                "window_end": str(anchor["window_end"]) if anchor else "",
                "completed": False,
                "is_extra": False,
                "status": "pending",
            }
            rec = self._pb.create_record("daily_plan_items_v3", payload)
            created_items.append(rec)
            rank_cursor += 1

        # 1. 回访项
        need_rc = max(0, seg_goals["recheck"] - done_by_kind["recheck"])
        for anc in due_rechecks[:need_rc]:
            if str(anc["word_item"]) in done_words_by_kind["recheck"]:
                continue
            _add_task(
                "recheck",
                str(anc["word_item"]),
                str(anc["word"]),
                ["recheck_due_now"],
                ["24 小时独立复测有效窗口内"],
                anchor=anc,
            )

        # 2. 独立复习项
        need_rev = max(0, seg_goals["review"] - done_by_kind["review"])
        used_review_ids: set[str] = set(done_words_by_kind["review"])
        for v in avail_review_words:
            if need_rev <= 0:
                break
            wid = str(v["id"])
            if wid in used_review_ids:
                continue
            nd = now_map.get(wid)
            reasons = ["high_now_risk"] if (nd and nd.band == "high") else ["scheduled_review"]
            ev = [f"即时出错风险 {nd.probability * 100:.1f}%"] if (nd and nd.probability is not None) else ["依据历史与新词安排复习"]
            _add_task("review", wid, str(v["word"]), reasons, ev)
            used_review_ids.add(wid)
            need_rev -= 1

        # 3. 语境巩固项
        need_ctx = max(0, seg_goals["context"] - done_by_kind["context"])
        for v in avail_context_words:
            if need_ctx <= 0:
                break
            wid = str(v["id"])
            if wid in done_words_by_kind["context"]:
                continue
            _add_task("context", wid, str(v["word"]), ["context_consolidation"], ["回听收藏原句并完成语境巩固"])
            done_words_by_kind["context"].add(wid)
            need_ctx -= 1

        # 4. 新语境迁移项
        need_tr = max(0, seg_goals["transfer"] - done_by_kind["transfer"])
        for v in avail_transfer_words:
            if need_tr <= 0:
                break
            wid = str(v["id"])
            if wid in done_words_by_kind["transfer"]:
                continue
            _add_task("transfer", wid, str(v["word"]), ["transfer_challenge"], ["在未见过的新句子中验证词义应用"])
            done_words_by_kind["transfer"].add(wid)
            need_tr -= 1

        # 更新真实分配到的 segments_goal（避免词数不足时分母虚高）
        actual_goals: dict[SegmentKind, int] = {k: 0 for k in SEGMENT_ORDER}
        for it in created_items:
            if str(it.get("status")) in ("pending", "completed") and not it.get("is_extra"):
                k = str(it["kind"])
                if k in actual_goals:
                    actual_goals[k] += 1  # type: ignore[index]
        plan = self._pb.update_record(
            "daily_plans_v3",
            str(plan["id"]),
            {"daily_goal": sum(actual_goals.values()), "segments_goal": actual_goals},
        )
        return plan, created_items

    def _compute_and_save_summary(
        self,
        user_id: str,
        *,
        local_date: str,
        timezone_name: str,
        bump_version: bool = False,
    ) -> tuple[SummaryResponseV3, list[PriorityWordItemV3], list[dict[str, Any]]]:
        """按计划版本与服务端事实幂等重算并持久化当日汇总快照。"""
        now_dt = self.now_utc()
        today_str, clean_tz = _local_date_str(now_dt, timezone_name)

        # 历史日期直接返回当时快照（不篡改历史风险）
        if local_date != today_str:
            hist = self._pb.list_records(
                "daily_summaries_v3",
                filter_expr=f'owner = "{_quote(user_id)}" && local_date = "{_quote(local_date)}"',
                per_page=1,
            )
            if hist:
                h = hist[0]
                segs_raw = h.get("segments") or []
                counts: dict[SegmentKind, tuple[int, int]] = {
                    str(s["kind"]): (int(s["done"]), int(s["goal"])) for s in segs_raw if s.get("kind") in SEGMENT_ORDER  # type: ignore[misc]
                }
                segments, total = compute_ring_geometry(counts)
                risk_raw = h.get("risk_payload") or {}
                risk = DualRiskSummaryV3.model_validate(risk_raw) if risk_raw else DualRiskSummaryV3(
                    now=RiskTargetSummaryV3(status="insufficient_data", eligible=0, scored=0, high=None),
                    retention_24h=RiskTargetSummaryV3(status="insufficient_data", eligible=0, scored=0, high=None),
                )
                next_raw = h.get("next_task") or {"kind": "daily_review_done", "reason_code": "historical_snapshot", "label": "查看当日回顾"}
                return (
                    SummaryResponseV3(
                        date=local_date,
                        timezone=str(h.get("timezone") or clean_tz),
                        as_of=str(h.get("as_of") or format_pb_datetime(now_dt)),
                        plan_id=str(h.get("plan_id") or ""),
                        plan_version=int(h.get("plan_version") or 1),
                        summary_version=int(h.get("summary_version") or 1),
                        segments=segments,
                        total=total,
                        priority_count=int(h.get("priority_count") or 0),
                        risk=risk,
                        next=NextActionV3.model_validate(next_raw),
                        policy_version=str(h.get("policy_version") or POLICY_VERSION),
                        stale=False,
                        empty_message="该日期暂无任务计划" if total.goal == 0 else None,
                    ),
                    [],
                    [],
                )
            # 无历史记录的日期返回空计划态
            empty_segs, empty_total = compute_ring_geometry({k: (0, 0) for k in SEGMENT_ORDER})
            return (
                SummaryResponseV3(
                    date=local_date,
                    timezone=clean_tz,
                    as_of=format_pb_datetime(now_dt),
                    plan_id="",
                    plan_version=0,
                    summary_version=0,
                    segments=empty_segs,
                    total=empty_total,
                    priority_count=0,
                    risk=DualRiskSummaryV3(
                        now=RiskTargetSummaryV3(status="insufficient_data", eligible=0, scored=0, high=None, unavailable_reason="no_snapshot"),
                        retention_24h=RiskTargetSummaryV3(status="insufficient_data", eligible=0, scored=0, high=None, unavailable_reason="no_snapshot"),
                    ),
                    next=NextActionV3(kind="daily_review_done", reason_code="no_plan_on_date", label="该日暂无计划"),
                    policy_version=POLICY_VERSION,
                    empty_message="暂无计划",
                ),
                [],
                [],
            )

        plan, plan_items = self.ensure_daily_plan(user_id, local_date=local_date, timezone_name=clean_tz)
        active_items = [it for it in plan_items if str(it.get("status")) in ("pending", "completed") and not it.get("is_extra")]
        extra_done = sum(1 for it in plan_items if it.get("is_extra") and it.get("completed"))

        counts = {}
        pending_by_word: dict[str, dict[str, Any]] = {}
        first_pending_task: dict[str, Any] | None = None
        for kind in SEGMENT_ORDER:
            k_items = [it for it in active_items if str(it.get("kind")) == kind]
            done_cnt = sum(1 for it in k_items if it.get("completed"))
            counts[kind] = (done_cnt, len(k_items))

        # 回访任务优先作为下一个推荐任务
        ordered_pending = sorted(
            [it for it in active_items if not it.get("completed")],
            key=lambda it: (0 if str(it.get("kind")) == "recheck" else 1, int(it.get("priority_rank") or 999)),
        )
        for it in ordered_pending:
            wid = str(it["word_item"])
            pending_by_word.setdefault(wid, it)
        if ordered_pending:
            first_pending_task = ordered_pending[0]

        segments, total = compute_ring_geometry(counts)

        vocab_items = self._pb.list_records("vocabulary_items", filter_expr=f'owner = "{_quote(user_id)}"', per_page=200)
        questions_by_word = self._load_approved_questions_by_word()
        all_rounds = self._pb.list_records("review_rounds", filter_expr=f'owner = "{_quote(user_id)}"', sort="started_at", per_page=500)
        all_events = self._pb.list_records("review_events", filter_expr=f'owner = "{_quote(user_id)}"', sort="reviewed_at", per_page=500)
        all_behaviors = self._pb.list_records("study_behaviors", filter_expr=f'owner = "{_quote(user_id)}"', sort="occurred_at", per_page=500)
        contexts = self._pb.list_records("word_contexts", filter_expr=f'owner = "{_quote(user_id)}"', per_page=300)
        contexts_by_word_id = {str(c["word_item"]): str(c.get("sentence") or "") for c in contexts}
        open_anchors = self._pb.list_records(
            "recheck_anchors_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && status = "open"',
            sort="window_end",
            per_page=100,
        )

        dual_risk, priority_items, _ = self._build_word_risk_and_priority(
            user_id=user_id,
            as_of=now_dt,
            vocab_items=vocab_items,
            questions_by_word=questions_by_word,
            all_user_rounds=all_rounds,
            all_user_events=all_events,
            all_user_behaviors=all_behaviors,
            contexts_by_word_id=contexts_by_word_id,
            open_anchors=open_anchors,
            pending_tasks_by_word=pending_by_word,
        )

        # 超出当日目标的更多到期回访数
        planned_anchor_ids = {str(it.get("anchor_id") or "") for it in active_items if it.get("anchor_id")}
        more_due_rechecks = sum(
            1
            for anc in open_anchors
            if str(anc.get("anchor_id") or "") not in planned_anchor_ids
            and (parse_pb_datetime(anc.get("window_start")) or now_dt + timedelta(days=9)) <= now_dt
            and (parse_pb_datetime(anc.get("window_end")) or now_dt - timedelta(days=1)) > now_dt
        )

        # 决定首页主操作 CTA
        if not vocab_items:
            next_action = NextActionV3(kind="import_video", reason_code="new_user_no_vocab", label="导入第一个视频")
        elif total.goal == 0:
            next_action = NextActionV3(kind="free_study", reason_code="no_due_tasks", label="去词本自由学习")
        elif total.closed:
            next_action = NextActionV3(kind="daily_review_done", reason_code="daily_plan_completed", label="查看今日回顾")
        elif first_pending_task is not None:
            k = str(first_pending_task["kind"])
            label_map = {"recheck": "开始次日复测", "review": "继续复习", "context": "回听语境巩固", "transfer": "新语境迁移挑战"}
            rc_list = first_pending_task.get("reason_codes") or ["scheduled_task"]
            next_action = NextActionV3(
                task_id=str(first_pending_task["task_id"]),
                kind=k,  # type: ignore[arg-type]
                word_item_id=str(first_pending_task["word_item"]),
                word=str(first_pending_task["word"]),
                reason_code=str(rc_list[0]),
                label=label_map.get(k, "继续复习"),
            )
        else:
            next_action = NextActionV3(kind="daily_review_done", reason_code="all_pending_done", label="查看今日回顾")

        # 统计当日真实分子分母（独立首答正确率、迁移正确率、次日保持率）
        _, zi = _safe_zoneinfo(clean_tz)
        attempts = self._pb.list_records(
            "review_attempts_v3",
            filter_expr=f'owner = "{_quote(user_id)}"',
            per_page=500,
        )
        acc_num = acc_den = tr_num = tr_den = ret_num = ret_den = 0
        for att in attempts:
            dt = parse_pb_datetime(att.get("occurred_at"))
            if not dt or dt.astimezone(zi).strftime("%Y-%m-%d") != local_date:
                continue
            if not att.get("is_independent"):
                continue
            stage = str(att.get("stage") or "")
            ok = bool(att.get("is_correct"))
            if stage == "diagnostic" and att.get("is_first_attempt"):
                acc_den += 1
                if ok:
                    acc_num += 1
            elif stage == "transfer":
                tr_den += 1
                if ok:
                    tr_num += 1
            elif stage == "recheck":
                ret_den += 1
                if ok:
                    ret_num += 1

        # 也兼容当日由旧版 v2 提交的 review_rounds 独立首答
        v3_round_ids = {str(a.get("round_id")) for a in attempts}
        for rd in all_rounds:
            if not rd.get("first_answered") or str(rd.get("round_id")) in v3_round_ids:
                continue
            dt = parse_pb_datetime(rd.get("submitted_at") or rd.get("started_at"))
            if dt and dt.astimezone(zi).strftime("%Y-%m-%d") == local_date:
                acc_den += 1
                if int(rd.get("first_answer_wrong") or 0) == 0:
                    acc_num += 1

        # 持久化或递增 summary_version
        existing_sums = self._pb.list_records(
            "daily_summaries_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && local_date = "{_quote(local_date)}"',
            per_page=1,
        )
        prev_ver = int(existing_sums[0].get("summary_version") or 1) if existing_sums else 0
        new_sum_ver = (prev_ver + 1) if (bump_version or prev_ver == 0) else prev_ver

        sum_payload = {
            "owner": user_id,
            "local_date": local_date,
            "timezone": clean_tz,
            "plan_id": str(plan["plan_id"]),
            "plan_version": int(plan.get("plan_version") or 1),
            "summary_version": new_sum_ver,
            "as_of": format_pb_datetime(now_dt),
            "segments": [s.model_dump() for s in segments],
            "total_done": total.done,
            "total_goal": total.goal,
            "closed": total.closed,
            "priority_count": len(priority_items),
            "risk_payload": dual_risk.model_dump(),
            "next_task": next_action.model_dump(),
            "accuracy_num": acc_num,
            "accuracy_den": acc_den,
            "transfer_num": tr_num,
            "transfer_den": tr_den,
            "retention_24h_num": ret_num,
            "retention_24h_den": ret_den,
            "policy_version": POLICY_VERSION,
            "model_version": self._predictor.model_version or "",
        }
        if existing_sums:
            self._pb.update_record("daily_summaries_v3", str(existing_sums[0]["id"]), sum_payload)
        else:
            try:
                self._pb.create_record("daily_summaries_v3", sum_payload)
            except RuntimeError:
                pass

        if bump_version:
            self._pb.update_record("daily_plans_v3", str(plan["id"]), {"summary_version": new_sum_ver})

        resp = SummaryResponseV3(
            date=local_date,
            timezone=clean_tz,
            as_of=format_pb_datetime(now_dt),
            plan_id=str(plan["plan_id"]),
            plan_version=int(plan.get("plan_version") or 1),
            summary_version=new_sum_ver,
            segments=segments,
            total=total,
            priority_count=len(priority_items),
            risk=dual_risk,
            next=next_action,
            extra_completed_count=extra_done,
            more_due_recheck_count=more_due_rechecks,
            policy_version=POLICY_VERSION,
            stale=False,
            empty_message="今天没有到期任务" if total.goal == 0 else None,
        )
        return resp, priority_items, plan_items

    def get_summary(self, user_id: str, *, date_str: str | None = None, timezone_name: str | None = None) -> SummaryResponseV3:
        pref = self.get_or_create_preferences(user_id, default_tz=timezone_name or "Asia/Shanghai")
        tz = timezone_name or str(pref.get("timezone") or "Asia/Shanghai")
        target_date, clean_tz = (date_str, _safe_zoneinfo(tz)[0]) if date_str else _local_date_str(self.now_utc(), tz)
        resp, _, _ = self._compute_and_save_summary(user_id, local_date=target_date, timezone_name=clean_tz)
        return resp

    def create_or_rebalance_today_plan(self, user_id: str, req: PlanTodayRequestV3) -> SummaryResponseV3:
        pref = self.get_or_create_preferences(user_id, default_tz=req.timezone)
        tz = req.timezone or str(pref.get("timezone") or "Asia/Shanghai")
        target_date, clean_tz = (req.date, _safe_zoneinfo(tz)[0]) if req.date else _local_date_str(self.now_utc(), tz)
        self.ensure_daily_plan(
            user_id,
            local_date=target_date,
            timezone_name=clean_tz,
            rebalance=req.rebalance,
            expected_plan_version=req.expected_plan_version,
        )
        resp, _, _ = self._compute_and_save_summary(user_id, local_date=target_date, timezone_name=clean_tz, bump_version=req.rebalance)
        return resp

    def get_priority_words(
        self,
        user_id: str,
        *,
        date_str: str | None = None,
        timezone_name: str | None = None,
        page: int = 1,
        per_page: int = 50,
    ) -> PriorityWordsResponseV3:
        pref = self.get_or_create_preferences(user_id, default_tz=timezone_name or "Asia/Shanghai")
        tz = timezone_name or str(pref.get("timezone") or "Asia/Shanghai")
        target_date, clean_tz = (date_str, _safe_zoneinfo(tz)[0]) if date_str else _local_date_str(self.now_utc(), tz)
        summary, prios, _ = self._compute_and_save_summary(user_id, local_date=target_date, timezone_name=clean_tz)
        start = max(0, (page - 1) * per_page)
        end = start + per_page
        return PriorityWordsResponseV3(
            date=summary.date,
            summary_version=summary.summary_version,
            as_of=summary.as_of,
            priority_count=summary.priority_count,
            risk=summary.risk,
            items=prios[start:end],
            total_items=len(prios),
            page=page,
            per_page=per_page,
        )

    def get_tasks(
        self,
        user_id: str,
        *,
        date_str: str | None = None,
        kind: str | None = None,
        timezone_name: str | None = None,
    ) -> TasksResponseV3:
        pref = self.get_or_create_preferences(user_id, default_tz=timezone_name or "Asia/Shanghai")
        tz = timezone_name or str(pref.get("timezone") or "Asia/Shanghai")
        target_date, clean_tz = (date_str, _safe_zoneinfo(tz)[0]) if date_str else _local_date_str(self.now_utc(), tz)
        summary, _, plan_items = self._compute_and_save_summary(user_id, local_date=target_date, timezone_name=clean_tz)
        vocab_items = self._pb.list_records("vocabulary_items", filter_expr=f'owner = "{_quote(user_id)}"', per_page=200)
        meaning_map = {str(v["id"]): str(v.get("meaning") or "") for v in vocab_items}

        items_out: list[PlanTaskItemV3] = []
        extras_out: list[PlanTaskItemV3] = []
        for it in plan_items:
            if str(it.get("status")) == "replaced":
                continue
            if kind and str(it.get("kind")) != kind:
                continue
            row = PlanTaskItemV3(
                task_id=str(it["task_id"]),
                plan_id=str(it["plan_id"]),
                plan_version=int(it.get("plan_version") or 1),
                kind=str(it["kind"]),  # type: ignore[arg-type]
                word_item_id=str(it["word_item"]),
                word=str(it["word"]),
                meaning=meaning_map.get(str(it["word_item"]), ""),
                status=str(it.get("status") or "pending"),  # type: ignore[arg-type]
                completed=bool(it.get("completed")),
                is_extra=bool(it.get("is_extra")),
                reason_codes=[str(x) for x in (it.get("reason_codes") or [])],
                evidence=[str(x) for x in (it.get("evidence") or [])],
                anchor_id=str(it.get("anchor_id") or "") or None,
                due_at=str(it.get("due_at") or "") or None,
                window_start=str(it.get("window_start") or "") or None,
                window_end=str(it.get("window_end") or "") or None,
                completion_round_id=str(it.get("completion_round_id") or "") or None,
            )
            if row.is_extra:
                extras_out.append(row)
            else:
                items_out.append(row)

        # 超出当日目标的更多到期回访
        now_dt = self.now_utc()
        planned_anchor_ids = {r.anchor_id for r in items_out if r.anchor_id}
        open_anchors = self._pb.list_records(
            "recheck_anchors_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && status = "open"',
            sort="window_end",
            per_page=50,
        )
        more_rechecks: list[PlanTaskItemV3] = []
        for anc in open_anchors:
            aid = str(anc.get("anchor_id") or "")
            if aid in planned_anchor_ids:
                continue
            ws = parse_pb_datetime(anc.get("window_start"))
            we = parse_pb_datetime(anc.get("window_end"))
            if ws and we and ws <= now_dt < we:
                more_rechecks.append(
                    PlanTaskItemV3(
                        task_id=f"overflow_{aid}",
                        plan_id=summary.plan_id,
                        plan_version=summary.plan_version,
                        kind="recheck",
                        word_item_id=str(anc["word_item"]),
                        word=str(anc["word"]),
                        meaning=meaning_map.get(str(anc["word_item"]), ""),
                        status="pending",
                        completed=False,
                        is_extra=True,
                        reason_codes=["recheck_overflow_due"],
                        evidence=["超出今日目标的到期次日复测，可自选补做"],
                        anchor_id=aid,
                        due_at=str(anc.get("window_end") or ""),
                        window_start=str(anc.get("window_start") or ""),
                        window_end=str(anc.get("window_end") or ""),
                    )
                )

        return TasksResponseV3(
            date=summary.date,
            kind=kind,
            summary_version=summary.summary_version,
            items=items_out,
            more_due_rechecks=more_rechecks,
            extra_items=extras_out,
        )

    def get_trends(self, user_id: str, *, days: int = 7, timezone_name: str | None = None) -> TrendsResponseV3:
        if days not in (7, 30):
            raise HTTPException(status_code=422, detail="days 参数仅支持 7 或 30")
        pref = self.get_or_create_preferences(user_id, default_tz=timezone_name or "Asia/Shanghai")
        tz = timezone_name or str(pref.get("timezone") or "Asia/Shanghai")
        now_dt = self.now_utc()
        today_str, clean_tz = _local_date_str(now_dt, tz)
        # 确保今日汇总已最新
        self._compute_and_save_summary(user_id, local_date=today_str, timezone_name=clean_tz)

        _, zi = _safe_zoneinfo(clean_tz)
        local_today = now_dt.astimezone(zi).date()
        date_seq = [(local_today - timedelta(days=offset)).strftime("%Y-%m-%d") for offset in range(days - 1, -1, -1)]
        start_date = date_seq[0]

        rows = self._pb.list_records(
            "daily_summaries_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && local_date >= "{_quote(start_date)}"',
            sort="local_date",
            per_page=60,
        )
        by_date = {str(r["local_date"]): r for r in rows}

        points: list[TrendDayV3] = []
        sum_done = sum_goal = sum_acc_n = sum_acc_d = sum_tr_n = sum_tr_d = sum_ret_n = sum_ret_d = 0
        for d_str in date_seq:
            rec = by_date.get(d_str)
            if not rec:
                points.append(TrendDayV3(date=d_str, unavailable_reason="no_record"))
                continue
            done = int(rec.get("total_done") or 0)
            goal = int(rec.get("total_goal") or 0)
            acc_n, acc_d = int(rec.get("accuracy_num") or 0), int(rec.get("accuracy_den") or 0)
            tr_n, tr_d = int(rec.get("transfer_num") or 0), int(rec.get("transfer_den") or 0)
            ret_n, ret_d = int(rec.get("retention_24h_num") or 0), int(rec.get("retention_24h_den") or 0)

            sum_done += done
            sum_goal += goal
            sum_acc_n += acc_n
            sum_acc_d += acc_d
            sum_tr_n += tr_n
            sum_tr_d += tr_d
            sum_ret_n += ret_n
            sum_ret_d += ret_d

            points.append(
                TrendDayV3(
                    date=d_str,
                    done=done,
                    goal=goal,
                    completion_rate=round(done / goal, 4) if goal > 0 else None,
                    accuracy_num=acc_n,
                    accuracy_den=acc_d,
                    accuracy_rate=round(acc_n / acc_d, 4) if acc_d > 0 else None,
                    transfer_num=tr_n,
                    transfer_den=tr_d,
                    transfer_rate=round(tr_n / tr_d, 4) if tr_d > 0 else None,
                    retention_24h_num=ret_n,
                    retention_24h_den=ret_d,
                    retention_24h_rate=round(ret_n / ret_d, 4) if ret_d > 0 else None,
                    model_version=str(rec.get("model_version") or "") or None,
                )
            )

        return TrendsResponseV3(
            days=days,
            timezone=clean_tz,
            as_of=format_pb_datetime(now_dt),
            interval_completion_done=sum_done,
            interval_completion_goal=sum_goal,
            interval_completion_rate=round(sum_done / sum_goal, 4) if sum_goal > 0 else None,
            interval_accuracy_num=sum_acc_n,
            interval_accuracy_den=sum_acc_d,
            interval_accuracy_rate=round(sum_acc_n / sum_acc_d, 4) if sum_acc_d > 0 else None,
            interval_transfer_num=sum_tr_n,
            interval_transfer_den=sum_tr_d,
            interval_transfer_rate=round(sum_tr_n / sum_tr_d, 4) if sum_tr_d > 0 else None,
            interval_retention_24h_num=sum_ret_n,
            interval_retention_24h_den=sum_ret_d,
            interval_retention_24h_rate=round(sum_ret_n / sum_ret_d, 4) if sum_ret_d > 0 else None,
            points=points,
        )

    # ==================== v3 两阶段自适应复习与核销 ====================

    def _verify_word_ownership(self, user_id: str, word_item_id: str) -> dict[str, Any]:
        try:
            vocab = self._pb.get_record("vocabulary_items", word_item_id)
        except PocketBaseNotFoundError as exc:
            raise HTTPException(status_code=404, detail="词条不存在") from exc
        if str(vocab.get("owner")) != user_id:
            raise HTTPException(status_code=403, detail="无权访问其他用户的词条")
        return vocab

    def _find_task_for_user(self, user_id: str, task_id: str) -> dict[str, Any]:
        rows = self._pb.list_records(
            "daily_plan_items_v3",
            filter_expr=f'task_id = "{_quote(task_id)}"',
            per_page=1,
        )
        if not rows:
            raise HTTPException(status_code=404, detail="计划任务不存在")
        if str(rows[0].get("owner")) != user_id:
            raise HTTPException(status_code=403, detail="无权访问其他用户的计划任务")
        return rows[0]

    def start_review_v3(self, user_id: str, req: ReviewStartRequestV3) -> ReviewStartResponseV3:
        vocab = self._verify_word_ownership(user_id, req.word_item_id)
        word_text = str(vocab["word"]).strip().lower()

        task_row: dict[str, Any] | None = None
        kind: SegmentKind = req.kind or "review"
        anchor_id = req.anchor_id

        if req.task_id and not req.task_id.startswith("overflow_"):
            task_row = self._find_task_for_user(user_id, req.task_id)
            kind = str(task_row["kind"])  # type: ignore[assignment]
            if not anchor_id and task_row.get("anchor_id"):
                anchor_id = str(task_row["anchor_id"])
            if str(task_row["word_item"]) != req.word_item_id:
                raise HTTPException(status_code=422, detail="task_id 与 word_item_id 不匹配")

        # 幂等恢复同词未提交轮次
        all_user_rounds = self._pb.list_records(
            "review_rounds",
            filter_expr=f'owner = "{_quote(user_id)}"',
            sort="started_at",
            per_page=500,
        )
        prior_rounds = [r for r in all_user_rounds if str(r.get("word_item")) == req.word_item_id]

        if req.idempotency_key:
            for rd in prior_rounds:
                if str(rd.get("round_id")) == req.idempotency_key:
                    q_list = self._pb.list_records(
                        "course_questions",
                        filter_expr=f'word = "{_quote(word_text)}" && item_version = "{_quote(str(rd["item_version"]))}"',
                        per_page=1,
                    )
                    if q_list:
                        return ReviewStartResponseV3(
                            round_id=str(rd["round_id"]),
                            task_id=req.task_id,
                            kind=kind,
                            word_item_id=req.word_item_id,
                            word=word_text,
                            question=_to_q_view_v3(q_list[0], is_recheck=(kind == "recheck")),
                            decision_source=rd["decision_source"],
                            model_version=str(rd.get("model_version") or "") or None,
                            policy_version=POLICY_VERSION,
                            is_recheck=(kind == "recheck"),
                            anchor_id=anchor_id,
                            resumed=True,
                        )

        # 选择对应阶段的审核题目（按历史避免短期重复）
        target_stage = {
            "review": "diagnostic",
            "context": "consolidation",
            "transfer": "transfer",
            "recheck": "recheck",
        }[kind]
        candidates = self._pb.list_records(
            "course_questions",
            filter_expr=f'word = "{_quote(word_text)}" && stage = "{target_stage}"',
            sort="item_version",
            per_page=20,
        )
        if not candidates and kind == "recheck":
            # 若无专用 recheck 题，降级选择与锚点不同版本的 diagnostic 等价题
            candidates = self._pb.list_records(
                "course_questions",
                filter_expr=f'word = "{_quote(word_text)}" && stage = "diagnostic"',
                sort="item_version",
                per_page=20,
            )
        if not candidates:
            raise HTTPException(status_code=404, detail=f"词条 '{word_text}' 暂无可用的 {target_stage} 审核题")

        seen_versions = {str(r.get("item_version")) for r in prior_rounds if r.get("first_answered")}
        chosen_q = next((q for q in candidates if str(q["item_version"]) not in seen_versions), candidates[len(prior_rounds) % len(candidates)])

        # 冻结 started_at 与 19 维特征快照 + 即时风险预测
        started_at = self.now_utc()
        prior_events = self._pb.list_records(
            "review_events",
            filter_expr=f'owner = "{_quote(user_id)}" && word_item = "{_quote(req.word_item_id)}"',
            sort="reviewed_at",
            per_page=200,
        )
        prior_behaviors = self._pb.list_records(
            "study_behaviors",
            filter_expr=f'owner = "{_quote(user_id)}" && word = "{_quote(word_text)}"',
            sort="occurred_at",
            per_page=500,
        )
        word_contexts = self._pb.list_records(
            "word_contexts",
            filter_expr=f'owner = "{_quote(user_id)}" && word_item = "{_quote(req.word_item_id)}"',
            per_page=5,
        )
        ctx_sentence = str(word_contexts[0].get("sentence", "")) if word_contexts else ""

        snapshot = compute_pre_round_features(
            started_at=started_at,
            word_difficulty_level=int(chosen_q.get("difficulty_level") or 2),
            prior_rounds=prior_rounds,
            prior_review_events=prior_events,
            prior_behaviors=prior_behaviors,
            all_user_rounds=all_user_rounds,
            context_sentence=ctx_sentence,
        )

        # 应用测试边界覆盖或真实 Orange 预测
        if self._allow_test_overrides and (user_id, req.word_item_id) in self._test_prob_overrides:
            _, ov_prob = self._test_prob_overrides[(user_id, req.word_item_id)]
            th = self._predictor.threshold
            if ov_prob is None:
                decision_source: Any = "default"
                fallback_reason = "test_null_probability"
                p_error: float | None = None
                model_ver = self._predictor.model_version
                rec_action = "normal_review"
            else:
                decision_source = "model"
                fallback_reason = ""
                p_error = ov_prob
                model_ver = self._predictor.model_version or "test-override"
                rec_action = "replay_context" if ov_prob >= th else "transfer_challenge"
        else:
            outcome = self._predictor.predict(snapshot)
            decision_source = outcome.decision_source
            fallback_reason = outcome.fallback_reason
            p_error = outcome.p_error
            model_ver = outcome.model_version
            rec_action = outcome.recommended_action

        round_id = req.idempotency_key or f"r3_{started_at.strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:6]}"
        # 额外将 v3 元数据附着在 feature_snapshot["_v3_meta"] 中？不！保持 feature_snapshot 纯净 19 维，单独写 prediction_snapshots_v3
        self._pb.create_record(
            "review_rounds",
            {
                "owner": user_id,
                "round_id": round_id,
                "word_item": req.word_item_id,
                "word": word_text,
                "item_version": str(chosen_q["item_version"]),
                "started_at": format_pb_datetime(started_at),
                "feature_snapshot": snapshot.model_dump(),
                "first_answered": False,
                "first_selected_index": 0,
                "first_answer_wrong": 0,
                "is_valid_training_sample": False,
                "decision_source": decision_source,
                "fallback_reason": fallback_reason,
                "model_version": model_ver or "",
                "has_prediction": p_error is not None,
                "p_error": p_error if p_error is not None else 0.0,
                "recommended_action": rec_action,
                "action_taken": f"v3:{kind}:{req.task_id or ''}:{anchor_id or ''}",
                "replay_succeeded": False,
                "followup_answered": False,
                "followup_correct": False,
                "submit_client_event_id": "",
            },
        )

        # 写入冻结预测快照
        self._pb.create_record(
            "prediction_snapshots_v3",
            {
                "owner": user_id,
                "target": "now",
                "word_item": req.word_item_id,
                "word": word_text,
                "as_of": format_pb_datetime(started_at),
                "feature_version": "v2_19dim",
                "feature_snapshot": snapshot.model_dump(),
                "has_probability": p_error is not None,
                "probability": p_error if p_error is not None else 0.0,
                "band": ("high" if p_error >= self._predictor.threshold else "low") if p_error is not None else "unknown",
                "model_version": model_ver or "",
                "policy_version": POLICY_VERSION,
                "threshold": self._predictor.threshold,
                "evidence_level": "model" if p_error is not None else "rule_fallback",
                "unavailable_reason": fallback_reason,
                "is_readonly_preview": False,
            },
        )

        # 若进行非回访的普通练习且该词存在开放 24h 锚点，标记锚点已提前暴露（避免污染次日标签）
        if kind != "recheck":
            open_ancs = self._pb.list_records(
                "recheck_anchors_v3",
                filter_expr=f'owner = "{_quote(user_id)}" && word_item = "{_quote(req.word_item_id)}" && status = "open"',
                per_page=5,
            )
            for anc in open_ancs:
                self._pb.update_record(
                    "recheck_anchors_v3",
                    str(anc["id"]),
                    {"reexposed": True, "status": "reexposed", "unavailable_reason": "reexposed_by_regular_review"},
                )

        return ReviewStartResponseV3(
            round_id=round_id,
            task_id=req.task_id,
            kind=kind,
            word_item_id=req.word_item_id,
            word=word_text,
            question=_to_q_view_v3(chosen_q, is_recheck=(kind == "recheck")),
            decision_source=decision_source,
            model_version=model_ver,
            policy_version=POLICY_VERSION,
            is_recheck=(kind == "recheck"),
            anchor_id=anchor_id,
            resumed=False,
        )

    def submit_review_v3(self, user_id: str, req: ReviewSubmitRequestV3) -> ReviewSubmitResponseV3:
        rounds = self._pb.list_records(
            "review_rounds",
            filter_expr=f'round_id = "{_quote(req.round_id)}"',
            per_page=1,
        )
        if not rounds:
            raise HTTPException(status_code=404, detail="复习轮次不存在")
        rd = rounds[0]
        if str(rd.get("owner")) != user_id:
            raise HTTPException(status_code=403, detail="无权提交其他用户的复习轮次")

        word_text = str(rd["word"]).strip().lower()
        word_item_id = str(rd["word_item"])
        item_version = str(rd["item_version"])
        q_list = self._pb.list_records(
            "course_questions",
            filter_expr=f'word = "{_quote(word_text)}" && item_version = "{_quote(item_version)}"',
            per_page=1,
        )
        if not q_list:
            raise HTTPException(status_code=500, detail="题库记录缺失")
        question = q_list[0]
        correct_idx = int(question["answer_index"])
        stage = str(question.get("stage") or "diagnostic")

        # 解析 start 阶段写入的 v3 绑定上下文（kind / task_id / anchor_id）
        meta_raw = str(rd.get("action_taken") or "")
        kind: SegmentKind = "review"
        task_id: str | None = None
        anchor_id: str | None = None
        if meta_raw.startswith("v3:"):
            parts = meta_raw.split(":")
            if len(parts) >= 2 and parts[1] in SEGMENT_ORDER:
                kind = parts[1]  # type: ignore[assignment]
            if len(parts) >= 3 and parts[2]:
                task_id = parts[2]
            if len(parts) >= 4 and parts[3]:
                anchor_id = parts[3]

        # 检查是否重复提交（首答永不被覆盖；相同幂等键不同答案报 409）
        duplicate = bool(rd.get("first_answered"))
        now_dt = self.now_utc()

        if duplicate:
            prev_evt = str(rd.get("submit_client_event_id") or "")
            selected_idx = int(rd.get("first_selected_index") or 0)
            if prev_evt and prev_evt == req.client_event_id and req.selected_index is not None and req.selected_index != selected_idx:
                raise HTTPException(status_code=409, detail="相同幂等键提交了不同的答案内容")
            first_wrong = int(rd.get("first_answer_wrong") or 0)
            is_independent = bool(rd.get("is_valid_training_sample", True))
        else:
            if req.selected_index is None and not (req.answer_text or "").strip():
                raise HTTPException(status_code=422, detail="必须提供 selected_index 或 answer_text")
            if req.selected_index is not None:
                selected_idx = req.selected_index
                is_correct = selected_idx == correct_idx
            else:
                expected_txt = str(question.get("expected_answer_text") or word_text).strip().lower()
                is_correct = (req.answer_text or "").strip().lower() == expected_txt
                selected_idx = correct_idx if is_correct else -1
            first_wrong = 0 if is_correct else 1
            is_independent = not req.used_hint

            self._pb.update_record(
                "review_rounds",
                str(rd["id"]),
                {
                    "submitted_at": format_pb_datetime(now_dt),
                    "first_answered": True,
                    "first_selected_index": max(0, selected_idx),
                    "first_answer_wrong": first_wrong,
                    "is_valid_training_sample": is_independent and kind in ("review", "recheck"),
                    "submit_client_event_id": req.client_event_id,
                },
            )
            # 写入唯一作答事实 review_attempts_v3
            try:
                self._pb.create_record(
                    "review_attempts_v3",
                    {
                        "owner": user_id,
                        "round_id": req.round_id,
                        "task_id": task_id or "",
                        "word_item": word_item_id,
                        "word": word_text,
                        "question_id": str(question["id"]),
                        "item_version": item_version,
                        "format": str(question.get("format") or "meaning_mcq"),
                        "context_id": str(question.get("context_id") or ""),
                        "stage": stage,
                        "attempt_no": 1,
                        "is_first_attempt": True,
                        "used_hint": req.used_hint,
                        "is_independent": is_independent,
                        "is_correct": first_wrong == 0,
                        "selected_index": selected_idx,
                        "answer_text": (req.answer_text or "").strip(),
                        "response_ms": req.response_ms,
                        "pre_confidence": req.pre_confidence,
                        "client_event_id": req.client_event_id,
                        "occurred_at": format_pb_datetime(now_dt),
                    },
                )
            except RuntimeError:
                pass

        # 统计该学生最近 3 次有效迁移表现（用于 P5 分支）
        all_attempts = self._pb.list_records(
            "review_attempts_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && word_item = "{_quote(word_item_id)}"',
            sort="-occurred_at",
            per_page=50,
        )
        transfer_attempts = [a for a in all_attempts if str(a.get("stage")) == "transfer" and a.get("is_independent")][:3]
        recent_tr_total = len(transfer_attempts)
        recent_tr_correct = sum(1 for a in transfer_attempts if a.get("is_correct"))

        # 检查是否曾有上轮回访失败
        past_anchors = self._pb.list_records(
            "recheck_anchors_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && word_item = "{_quote(word_item_id)}" && has_label = true',
            sort="-recheck_answered_at",
            per_page=3,
        )
        last_recheck_wrong = bool(past_anchors and int(past_anchors[0].get("y_value") or 0) == 1)

        p_error = float(rd["p_error"]) if rd.get("has_prediction") else None
        decision_source = str(rd["decision_source"])
        threshold = self._predictor.threshold

        policy = evaluate_7_level_policy(
            is_independent=is_independent,
            first_answer_wrong=first_wrong,
            pre_confidence=req.pre_confidence,
            decision_source=decision_source,  # type: ignore[arg-type]
            p_error=p_error,
            threshold=threshold,
            recent_transfer_correct=recent_tr_correct,
            recent_transfer_total=recent_tr_total,
            last_recheck_wrong=last_recheck_wrong,
            contrast_hint=str(question.get("contrast_hint") or ""),
        )

        # 挑选推荐的下一步题目（避免与本轮同题重复）
        next_q: QuestionViewV3 | None = None
        if policy.next_stage != "none":
            stage_qs = self._pb.list_records(
                "course_questions",
                filter_expr=f'word = "{_quote(word_text)}" && stage = "{policy.next_stage}"',
                sort="item_version",
                per_page=10,
            )
            if stage_qs:
                picked = next(
                    (q for q in stage_qs if str(q.get("format") or "") == policy.preferred_format and str(q["item_version"]) != item_version),
                    next((q for q in stage_qs if str(q["item_version"]) != item_version), stage_qs[0]),
                )
                next_q = _to_q_view_v3(picked)

        decision_id = f"dec_{req.round_id}"
        if not duplicate:
            try:
                self._pb.create_record(
                    "intervention_logs_v3",
                    {
                        "owner": user_id,
                        "round_id": req.round_id,
                        "decision_id": decision_id,
                        "word_item": word_item_id,
                        "policy_version": POLICY_VERSION,
                        "branch_code": policy.branch_code,
                        "recommended_action": policy.recommended_action,
                        "evidence_codes": policy.evidence_codes,
                        "presented_at": format_pb_datetime(now_dt),
                    },
                )
            except RuntimeError:
                pass

        # 回访核销与 24h 锚点建立逻辑
        recheck_scheduled = False
        rc_ws: str | None = None
        rc_we: str | None = None

        if not duplicate:
            if kind == "recheck" and anchor_id:
                ancs = self._pb.list_records(
                    "recheck_anchors_v3",
                    filter_expr=f'owner = "{_quote(user_id)}" && anchor_id = "{_quote(anchor_id)}"',
                    per_page=1,
                )
                if ancs:
                    anc = ancs[0]
                    anchor_dt = parse_pb_datetime(anc.get("anchor_at")) or now_dt
                    ev_rc = evaluate_recheck_window(
                        anchor_at=anchor_dt,
                        answered_at=now_dt,
                        is_correct=(first_wrong == 0),
                        reexposed=bool(anc.get("reexposed", False)),
                        used_hint=req.used_hint,
                        has_parallel_item=True,
                    )
                    self._pb.update_record(
                        "recheck_anchors_v3",
                        str(anc["id"]),
                        {
                            "status": ev_rc.status,
                            "recheck_round_id": req.round_id,
                            "recheck_answered_at": format_pb_datetime(now_dt),
                            "has_label": ev_rc.valid_label,
                            "y_value": ev_rc.y24 if ev_rc.y24 is not None else -1,
                            "unavailable_reason": ev_rc.reason,
                        },
                    )
            elif is_independent and first_wrong == 0 and kind in ("review", "transfer"):
                # 仅独立答对且存在平行题、且当前无开放 24h 锚点时建立新锚点
                open_same = self._pb.list_records(
                    "recheck_anchors_v3",
                    filter_expr=f'owner = "{_quote(user_id)}" && word_item = "{_quote(word_item_id)}" && horizon = "24h" && status = "open"',
                    per_page=1,
                )
                parallel_qs = self._pb.list_records(
                    "course_questions",
                    filter_expr=f'word = "{_quote(word_text)}" && stage = "recheck"',
                    per_page=2,
                )
                if not open_same and parallel_qs:
                    ws, we, mat = build_anchor_window(now_dt)
                    new_aid = f"anc_{now_dt.strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:6]}"
                    self._pb.create_record(
                        "recheck_anchors_v3",
                        {
                            "owner": user_id,
                            "anchor_id": new_aid,
                            "word_item": word_item_id,
                            "word": word_text,
                            "sense_id": str(question.get("sense_id") or f"{word_text}_s1"),
                            "horizon": "24h",
                            "source_round_id": req.round_id,
                            "source_item_version": item_version,
                            "source_difficulty": int(question.get("difficulty_level") or 2),
                            "anchor_at": format_pb_datetime(now_dt),
                            "window_start": format_pb_datetime(ws),
                            "window_end": format_pb_datetime(we),
                            "mature_at": format_pb_datetime(mat),
                            "status": "open",
                            "reexposed": False,
                            "has_label": False,
                            "y_value": -1,
                            "unavailable_reason": "",
                        },
                    )
                    recheck_scheduled = True
                    rc_ws = format_pb_datetime(ws)
                    rc_we = format_pb_datetime(we)

            # 核销当日对应计划项（每项至多核销一次，对错均属完成）
            if task_id and not task_id.startswith("overflow_"):
                t_rows = self._pb.list_records(
                    "daily_plan_items_v3",
                    filter_expr=f'owner = "{_quote(user_id)}" && task_id = "{_quote(task_id)}"',
                    per_page=1,
                )
                if t_rows and not t_rows[0].get("completed"):
                    # 语境巩固任务要求先回听或提交巩固，其余任务在首答提交后即可核销
                    if kind in ("review", "transfer", "recheck"):
                        self._pb.update_record(
                            "daily_plan_items_v3",
                            str(t_rows[0]["id"]),
                            {
                                "completed": True,
                                "completed_at": format_pb_datetime(now_dt),
                                "completion_round_id": req.round_id,
                                "completion_evidence_id": req.client_event_id,
                                "status": "completed",
                            },
                        )
            else:
                # 尝试匹配当日同词同类的唯一未完成任务项
                local_date, _ = _local_date_str(now_dt, req.timezone)
                match_rows = self._pb.list_records(
                    "daily_plan_items_v3",
                    filter_expr=f'owner = "{_quote(user_id)}" && local_date = "{_quote(local_date)}" && word_item = "{_quote(word_item_id)}" && kind = "{kind}" && completed = false && status = "pending"',
                    per_page=1,
                )
                if match_rows and kind in ("review", "transfer", "recheck"):
                    self._pb.update_record(
                        "daily_plan_items_v3",
                        str(match_rows[0]["id"]),
                        {
                            "completed": True,
                            "completed_at": format_pb_datetime(now_dt),
                            "completion_round_id": req.round_id,
                            "completion_evidence_id": req.client_event_id,
                            "status": "completed",
                        },
                    )
                    task_id = str(match_rows[0]["task_id"])

            self.invalidate_user_cache(user_id)

        local_date, clean_tz = _local_date_str(now_dt, req.timezone)
        summary, _, _ = self._compute_and_save_summary(
            user_id,
            local_date=local_date,
            timezone_name=clean_tz,
            bump_version=(not duplicate),
        )

        snapshot = FeatureSnapshot.model_validate(rd.get("feature_snapshot") or {})
        return ReviewSubmitResponseV3(
            round_id=req.round_id,
            task_id=task_id,
            decision_id=decision_id,
            word=word_text,
            is_independent=is_independent,
            first_answer_wrong=first_wrong,
            selected_index=selected_idx,
            correct_index=correct_idx,
            explanation=str(question["explanation"]),
            contrast_hint=str(question.get("contrast_hint") or ""),
            decision_source=decision_source,  # type: ignore[arg-type]
            fallback_reason=str(rd.get("fallback_reason") or ""),
            model_version=str(rd.get("model_version") or "") or None,
            policy_version=POLICY_VERSION,
            p_error=p_error,
            threshold=threshold,
            branch_code=policy.branch_code,
            recommended_action=policy.recommended_action,
            feedback_mode=policy.feedback_mode,
            feedback_title=policy.feedback_title,
            feedback_message=policy.feedback_message,
            evidence_codes=policy.evidence_codes,
            evidence_texts=policy.evidence_texts,
            alternative_actions=policy.alternative_actions,
            next_task=next_q,
            recheck_scheduled=recheck_scheduled,
            recheck_window_start=rc_ws,
            recheck_window_end=rc_we,
            features_used=snapshot,
            duplicate_submit=duplicate,
            summary_version=summary.summary_version,
            summary=summary,
        )

    def followup_review_v3(self, user_id: str, req: ReviewFollowupRequestV3) -> ReviewFollowupResponseV3:
        rounds = self._pb.list_records(
            "review_rounds",
            filter_expr=f'round_id = "{_quote(req.round_id)}"',
            per_page=1,
        )
        if not rounds:
            raise HTTPException(status_code=404, detail="复习轮次不存在")
        rd = rounds[0]
        if str(rd.get("owner")) != user_id:
            raise HTTPException(status_code=403, detail="无权更新其他用户的复习轮次")

        word_text = str(rd["word"]).strip().lower()
        word_item_id = str(rd["word_item"])
        now_dt = self.now_utc()

        followup_answered = False
        followup_correct: bool | None = None
        followup_explanation: str | None = None

        if req.followup_selected_index is not None and req.followup_stage and req.followup_item_version:
            q_list = self._pb.list_records(
                "course_questions",
                filter_expr=f'word = "{_quote(word_text)}" && stage = "{req.followup_stage}" && item_version = "{_quote(req.followup_item_version)}"',
                per_page=1,
            )
            if q_list:
                fq = q_list[0]
                followup_answered = True
                followup_correct = req.followup_selected_index == int(fq["answer_index"])
                followup_explanation = str(fq["explanation"])
                try:
                    self._pb.create_record(
                        "review_attempts_v3",
                        {
                            "owner": user_id,
                            "round_id": req.round_id,
                            "word_item": word_item_id,
                            "word": word_text,
                            "question_id": str(fq["id"]),
                            "item_version": req.followup_item_version,
                            "format": str(fq.get("format") or "meaning_mcq"),
                            "context_id": str(fq.get("context_id") or ""),
                            "stage": req.followup_stage,
                            "attempt_no": 2,
                            "is_first_attempt": False,
                            "used_hint": req.replay_succeeded,
                            "is_independent": req.followup_stage == "transfer" and not req.replay_succeeded,
                            "is_correct": followup_correct,
                            "selected_index": req.followup_selected_index,
                            "self_rating": req.self_rating,
                            "client_event_id": req.client_event_id or f"fu_{req.round_id}",
                            "occurred_at": format_pb_datetime(now_dt),
                        },
                    )
                except RuntimeError:
                    pass

        self._pb.update_record(
            "review_rounds",
            str(rd["id"]),
            {
                "action_taken": req.actual_action,
                "replay_succeeded": req.replay_succeeded,
                "followup_answered": followup_answered,
                "followup_correct": bool(followup_correct) if followup_correct is not None else False,
                "self_rating": req.self_rating,
            },
        )
        self._pb.create_record(
            "review_events",
            {
                "owner": user_id,
                "word_item": word_item_id,
                "rating": req.self_rating,
                "reviewed_at": format_pb_datetime(now_dt),
            },
        )

        # 更新干预日志中的实际动作
        dec_id = req.decision_id or f"dec_{req.round_id}"
        ilogs = self._pb.list_records(
            "intervention_logs_v3",
            filter_expr=f'owner = "{_quote(user_id)}" && decision_id = "{_quote(dec_id)}"',
            per_page=1,
        )
        if ilogs:
            self._pb.update_record(
                "intervention_logs_v3",
                str(ilogs[0]["id"]),
                {
                    "actual_action": req.actual_action,
                    "alt_reason": req.alt_reason,
                    "completed_at": format_pb_datetime(now_dt),
                },
            )

        # 若完成了语境巩固或迁移后续练习，核销当日对应未完成计划项
        local_date, clean_tz = _local_date_str(now_dt, req.timezone)
        if followup_answered and req.followup_stage in ("consolidation", "transfer"):
            seg_kind: SegmentKind = "context" if req.followup_stage == "consolidation" else "transfer"
            pend = self._pb.list_records(
                "daily_plan_items_v3",
                filter_expr=f'owner = "{_quote(user_id)}" && local_date = "{_quote(local_date)}" && word_item = "{_quote(word_item_id)}" && kind = "{seg_kind}" && completed = false && status = "pending"',
                per_page=1,
            )
            if pend:
                self._pb.update_record(
                    "daily_plan_items_v3",
                    str(pend[0]["id"]),
                    {
                        "completed": True,
                        "completed_at": format_pb_datetime(now_dt),
                        "completion_round_id": req.round_id,
                        "completion_evidence_id": req.client_event_id or f"fu_{req.round_id}",
                        "status": "completed",
                    },
                )

        # 额外回听或再练使同一词的开放 24h 锚点标记为再暴露（若本次刚建的锚点又立刻回听/巩固则遵循规则）
        anchor_invalidated = False
        if req.replay_succeeded and req.followup_stage == "consolidation":
            open_ancs = self._pb.list_records(
                "recheck_anchors_v3",
                filter_expr=f'owner = "{_quote(user_id)}" && word_item = "{_quote(word_item_id)}" && status = "open" && source_round_id != "{_quote(req.round_id)}"',
                per_page=3,
            )
            for anc in open_ancs:
                self._pb.update_record(
                    "recheck_anchors_v3",
                    str(anc["id"]),
                    {"reexposed": True, "status": "reexposed", "unavailable_reason": "reexposed_by_followup_replay"},
                )
                anchor_invalidated = True

        self.invalidate_user_cache(user_id)
        summary, _, _ = self._compute_and_save_summary(user_id, local_date=local_date, timezone_name=clean_tz, bump_version=True)
        return ReviewFollowupResponseV3(
            round_id=req.round_id,
            actual_action=req.actual_action,
            replay_succeeded=req.replay_succeeded,
            followup_answered=followup_answered,
            followup_correct=followup_correct,
            followup_explanation=followup_explanation,
            self_rating=req.self_rating,
            anchor_invalidated=anchor_invalidated,
            summary_version=summary.summary_version,
            summary=summary,
        )

    # ==================== 批量学习事件上报 ====================

    def ingest_event_batch(self, user_id: str, req: EventBatchRequestV3) -> EventBatchResponseV3:
        pref = self.get_or_create_preferences(user_id)
        allow_research = bool(pref.get("allow_research_events", True))
        now_dt = self.now_utc()
        receipts: list[EventReceiptV3] = []
        accepted = duplicates = rejected = 0

        for evt in req.events:
            # 拒绝客户端企图伪造判分或预测的载荷键
            forbidden_keys = {"first_answer_wrong", "is_correct", "p_error", "probability", "owner"}
            if any(k in evt.payload for k in forbidden_keys):
                rejected += 1
                receipts.append(EventReceiptV3(client_event_id=evt.client_event_id, status="rejected", reason="forbidden_client_field"))
                continue

            # 若用户关闭了可选研究事件采集，静默接受但不落可选研究事件（不阻断基础学习）
            optional_types = {"hint_opened", "exercise_skipped", "recommendation_selected"}
            if not allow_research and evt.event_type in optional_types:
                accepted += 1
                receipts.append(EventReceiptV3(client_event_id=evt.client_event_id, status="accepted", reason="skipped_by_user_consent"))
                continue

            occ = parse_pb_datetime(evt.occurred_at)
            if occ is None:
                rejected += 1
                receipts.append(EventReceiptV3(client_event_id=evt.client_event_id, status="rejected", reason="invalid_occurred_at"))
                continue

            body: dict[str, Any] = {
                "owner": user_id,
                "word": evt.word.strip().lower(),
                "round_id": evt.round_id,
                "task_id": evt.task_id,
                "event_type": evt.event_type,
                "duration_ms": evt.duration_ms,
                "payload": evt.payload,
                "client_event_id": evt.client_event_id,
                "occurred_at": format_pb_datetime(occ),
                "received_at": format_pb_datetime(now_dt),
                "event_version": 3,
            }
            if evt.word_item_id:
                body["word_item"] = evt.word_item_id

            try:
                self._pb.create_record("learning_events_v3", body)
                accepted += 1
                receipts.append(EventReceiptV3(client_event_id=evt.client_event_id, status="accepted"))
                # 若提前打开提示或回听原句，标记该词开放 24h 锚点已再暴露
                if evt.word_item_id and evt.event_type in ("hint_opened", "context_replay", "context_replay_completed"):
                    open_ancs = self._pb.list_records(
                        "recheck_anchors_v3",
                        filter_expr=f'owner = "{_quote(user_id)}" && word_item = "{_quote(evt.word_item_id)}" && status = "open"',
                        per_page=3,
                    )
                    for anc in open_ancs:
                        self._pb.update_record(
                            "recheck_anchors_v3",
                            str(anc["id"]),
                            {"reexposed": True, "status": "reexposed", "unavailable_reason": f"reexposed_by_{evt.event_type}"},
                        )
            except RuntimeError as exc:
                msg = str(exc).lower()
                if "unique" in msg or "validation_not_unique" in msg:
                    duplicates += 1
                    receipts.append(EventReceiptV3(client_event_id=evt.client_event_id, status="duplicate"))
                else:
                    rejected += 1
                    receipts.append(EventReceiptV3(client_event_id=evt.client_event_id, status="rejected", reason=str(exc)[:120]))

        return EventBatchResponseV3(accepted=accepted, duplicates=duplicates, rejected=rejected, receipts=receipts)
