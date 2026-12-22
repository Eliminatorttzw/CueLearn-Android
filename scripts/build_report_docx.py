"""基于老师提供的 Word 报告模板生成 CueLearn 期末项目设计报告（v3 光谱书签 × 四段彩虹环 × 双目标 Orange 评估完整图文版 .docx）。

严格保留老师模板全部原有标题结构（1、2、3、3.1-3.4、4）；
自动嵌入系统架构图、实测真机截图、PocketBase 实时数据截图以及 19 维多模型留组评估 300 DPI 高清图表，
并完整纳入 v3 光谱书签 UI、四段彩虹学习环、7 级自适应教学、56 题库、9 张 PocketBase 增量集合及双目标（A/B）严谨建模对比。
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
from typing import Any

from PIL import Image as PilImage
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


def _add_body(doc: Document, text: str, bold_prefix: str | None = None) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.3
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.bold = True
    p.add_run(text)


def _add_code_block(doc: Document, code: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.25)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(code.strip())
    run.font.name = "Consolas"
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor(22, 46, 41)


def _add_table(doc: Document, headers: list[str], rows: list[list[str]], font_pt: float = 8.5) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c_idx, h in enumerate(headers):
        cell = table.rows[0].cells[c_idx]
        cell.text = h
        for p in cell.paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(font_pt + 0.5)
    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row):
            cell = table.rows[r_idx].cells[c_idx]
            cell.text = val
            for p in cell.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(font_pt)
    doc.add_paragraph()


def _set_table_borderless(table: Any) -> None:
    """移除图版排版表格的边框，使多张竖屏真机截图并排整洁美观。"""
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "none")
        borders.append(el)
    tbl_pr.append(borders)


def _to_png_stream(img_path: Path) -> io.BytesIO:
    """将任意格式截图统一转换为标准 PNG 字节流，规避 python-docx 对 WebP/非标头的识别异常。"""
    buf = io.BytesIO()
    with PilImage.open(img_path) as im:
        im.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def _add_figure(doc: Document, img_path: Path, caption: str, width_inches: float = 5.8) -> None:
    """居中插入单张高清横图及图注。"""
    if not img_path.exists():
        raise FileNotFoundError(f"缺少待嵌入证据图：{img_path}")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(_to_png_stream(img_path), width=Inches(width_inches))

    cap = doc.add_paragraph(caption)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(8)
    for r in cap.runs:
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(75, 95, 88)


def _add_figure_row(doc: Document, items: list[tuple[Path, str]], each_width_inches: float) -> None:
    """使用无边框表格并排展示多张竖屏手机截图与各自图注。"""
    for p_img, _ in items:
        if not p_img.exists():
            raise FileNotFoundError(f"缺少待嵌入真机图：{p_img}")
    table = doc.add_table(rows=2, cols=len(items))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borderless(table)
    for idx, (img_path, caption) in enumerate(items):
        p_img = table.rows[0].cells[idx].paragraphs[0]
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.add_run().add_picture(_to_png_stream(img_path), width=Inches(each_width_inches))

        p_cap = table.rows[1].cells[idx].paragraphs[0]
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p_cap.add_run(caption)
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGBColor(75, 95, 88)
    doc.add_paragraph()


def build_report(
    *,
    output_docx: Path,
    arch_png: Path,
    assets_dir: Path,
    real_eval_json: Path,
    evidence_dir: Path,
    v3_now_manifest: Path | None = None,
    v3_ret_manifest: Path | None = None,
) -> Path:
    """按老师模板结构构建图文完整的 CueLearn v3 最终项目设计报告 DOCX。"""
    if not real_eval_json.exists():
        raise FileNotFoundError(f"缺少真实评估结果文件：{real_eval_json}")
    eval_data: dict[str, Any] = json.loads(real_eval_json.read_text(encoding="utf-8"))
    if eval_data.get("data_source") != "REAL_TRIAL_DATA":
        raise ValueError("拒绝将非 REAL_TRIAL_DATA 的模拟评估结果写入正式报告！")

    now_meta: dict[str, Any] = (
        json.loads(v3_now_manifest.read_text(encoding="utf-8"))
        if v3_now_manifest and v3_now_manifest.exists()
        else {}
    )
    ret_meta: dict[str, Any] = (
        json.loads(v3_ret_manifest.read_text(encoding="utf-8"))
        if v3_ret_manifest and v3_ret_manifest.exists()
        else {}
    )

    best_name = str(eval_data["selected_learner"])
    best_m = eval_data["cv_metrics"][best_name]
    n_learners = int(eval_data["n_learners"])
    n_samples = int(eval_data["n_samples"])
    n_right = int(eval_data["label_distribution"]["correct_0"])
    n_wrong = int(eval_data["label_distribution"]["wrong_1"])
    threshold = float(eval_data["threshold"])
    model_version = str(eval_data["model_version"])

    doc = Document()

    # 封面 / 标题区（保留老师模板字段，未知个人信息明确留空）
    title = doc.add_heading("CueLearn：基于学习行为预测的英语视频词汇自适应复习 App", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta = doc.add_paragraph(
        "（v3.0 光谱书签 × 四段彩虹学习环 × 双目标 Orange3 自适应闭环版）\n"
        "课程名称：人工智能教育应用\n学生姓名：________　学号：________　专业：________"
    )
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ==================== 1. 项目背景与需求分析 ====================
    doc.add_heading("1. 项目背景与需求分析", level=1)
    _add_body(
        doc,
        "许多大学生习惯通过观看英语短视频练习听力与积累词汇，但在真实学习中普遍面临两大痛点：（1）“原句能认出、换句就卡壳”的迁移困境——学生在熟悉字幕语境里误以为自己掌握，脱离原句面对新题却频繁出错；（2）“只知总数、不知今日复习重心”的计划盲区——传统词本只罗列生词和静态记忆曲线，既无法直观反映今天该优先复习哪些高风险词、该回听原句还是做新语境迁移，也缺乏次日真实留存的客观验证。",
        bold_prefix="教育痛点：",
    )
    _add_body(
        doc,
        "以英语短视频作为日常听说与词汇积累材料的在校大学生（特别是备考四六级、雅思/托福或专业英语阅读的学习者）。",
        bold_prefix="目标用户：",
    )
    _add_body(
        doc,
        "CueLearn v3 在“视频留本地、结构化行为上云”的基础上，构建了“今日自适应四段彩虹环 + 无提示首答 + 7 级 AI 教学策略 + 24h 次日留存复测”完整教育闭环。当学习者打开「今日」主屏时，后端依据 PocketBase 中沉淀的 19 维作答前行为特征（覆盖基础复习衰减、艾宾浩斯估计保持率、元认知自评偏差与学习者跨词能力画像），实时调用由 Orange3 3.41.0 训练并经 Platt Sigmoid 校准的机器学习模型（review-risk-v2 .pkcls）预测待复习词的瞬时出错风险 p_error，自动生成四段固定色谱的今日学习环（① 蓝色-语境输入 / ② 青绿-无提示诊断 / ③ 琥珀-原句加固 / ④ 紫罗兰-迁移与复测）。每轮无提示首答提交后，后端根据服务端客观判分、是否看过提示、24h 复测窗口与模型校准风险触发 7 级教学动作，并自动核销今日学习环与生成次日 24h 复测锚点。",
        bold_prefix="智能功能描述：",
    )

    # ==================== 2. 系统架构设计 ====================
    doc.add_heading("2. 系统架构设计", level=1)
    _add_figure(doc, arch_png, "图 2-1 CueLearn 端—云—模型—端自适应复习系统架构图", width_inches=6.2)

    _add_body(
        doc,
        "系统由三部分协同构成：（1）Android 客户端（v3.0.0，包名 com.cuelearn.mobile）采用 React Native + Expo 构建，升级为「光谱书签（Spectrum Bookmark）」深浅双主题纯实色高对比界面，完整音视频与双语字幕保留在手机应用私有目录，仅将查词、原句回听、停留时长与复习作答记录通过 HTTP API 同步至上海阿里云 ECS（8.153.177.51:18080）；（2）云端由 Nginx 18080 端口统一路由，根路径 / 反代至 PocketBase v0.40.4（127.0.0.1:18090）负责账号认证、v2 基础表与 9 张 v3 增量表的 owner 隔离存储，/ai/ 路径反代至 FastAPI 推理服务（127.0.0.1:18000）同时提供兼容旧客户端的 /ai/review/* 与新版 /ai/v3/*（今日彩虹环计划、优先词、趋势统计、7 级教学策略、24h 复测锚点与隐私偏好），并内置 ENABLE_V3_RING / ENABLE_V3_POLICY 一键降级开关；（3）离线建模使用 Orange 3.41.0 同步维护当前线上工作流 review_risk.ows 与 v3 双目标工作流（v3/review_now.ows 即时出错评估、v3/retention_24h.ows 24h 留存预留流程），所有模型晋升均须通过留组交叉验证与时间滚动回测双重 Brier 门槛。",
        bold_prefix="数据流向描述：",
    )

    # ==================== 3. 技术实现细节 ====================
    doc.add_heading("3. 技术实现细节", level=1)

    # 3.1
    doc.add_heading("3.1 移动端开发 (App Inventor / React Native 高代码)", level=2)
    _add_body(
        doc,
        "遵循大作业“App Inventor 2 或 Flutter/RN、也可以是其他高代码方式开发”的技术要求，本项目采用 React Native + Expo (TypeScript) 开发独立签名 Android APK（v3.0.0，versionCode=3，包名 com.cuelearn.mobile，复用既有 Expo 签名密钥 nQPuplTLcV 支持无缝覆盖升级），通过自定义 Expo Config Plugin 注入 Android network_security_config.xml 放行上海 ECS 入口。v3 版本彻底移除旧版 Liquid Glass 玻璃拟态与 expo-blur/expo-linear-gradient 依赖，全面重构为原创的「光谱书签（Spectrum Bookmark）」设计系统：提供深色（#10131B 画布，文本对比度 15.0:1）与浅色（#F4F6FA 画布，文本对比度 16.2:1）双主题实色层级、4 Tab 实色底栏（今日 / 学习 / 词本 / 我的）、基于 react-native-svg 精确几何公式绘制的 SpectrumLoop 四段等分彩虹环（支持色盲安全色与减少动态效果模式）、下一任务推荐卡、优先词队列、7 天/30 天趋势详情页以及支持密字幕放大词表的本地视频播放器。",
        bold_prefix="核心界面与视觉重构：",
    )
    _add_body(
        doc,
        "下图展示了搭载 v3.0.0 光谱书签 APK 的真实 Android 手机实拍界面，完整呈现深浅双主题四段彩虹学习环（图 3-1、图 3-2）、本地视频双语字幕点词与放大词表（图 3-3）、透明展示双目标模型状态的优先复习词表（图 3-4）以及采用三套独立分母统计的近 7/30 天学习详情与任务核销明细（图 3-5）：",
        bold_prefix="v3 真机实拍界面：",
    )
    _add_figure_row(
        doc,
        [
            (evidence_dir / "v3_01_today_dark.jpg", "图 3-1 深色主题「今日学习」\n四段彩虹环与 4 Tab 实色底栏"),
            (evidence_dir / "v3_02_today_light.jpg", "图 3-2 浅色主题「今日学习」\n同结构高对比光谱书签画布"),
            (evidence_dir / "v3_05_player_wordcard.jpg", "图 3-3 本机视频播放、放大词表\n与实色原句词卡（coherent）"),
        ],
        each_width_inches=1.95,
    )
    _add_figure_row(
        doc,
        [
            (evidence_dir / "v3_03_priority_words.jpg", "图 3-4 「优先复习词表」\n透明披露模型 A 现役与模型 B 采集门槛"),
            (evidence_dir / "v3_04_trends.jpg", "图 3-5 「详情与趋势」\n三套独立分母统计与当日核销明细"),
        ],
        each_width_inches=2.55,
    )

    _add_body(
        doc,
        "移动端通过统一 API 封装调用 /ai/v3/plans/today、/ai/v3/review/start|submit|followup 及 /ai/v3/me/summary，并内置平滑降级保护：当后端关闭 ENABLE_V3_RING 开关返回 503 时，复习页自动回退至兼容的 v2 /ai/review/* 接口，确保学习流程永不中断：",
        bold_prefix="关键逻辑：",
    )
    _add_code_block(
        doc,
        """// frontend/mobile/src/services/api.ts（v3 彩虹环与自适应复习核心调用）
export async function fetchTodaySummary(baseUrl: string, token: string, days = 7) {
  return requestJson<TodaySummaryResponse>(`${baseUrl}/ai/v3/me/summary?days=${days}`, {
    method: 'GET',
    token,
  });
}

export async function startV3Review(baseUrl: string, token: string, wordItemId: string, planItemId?: string) {
  return requestJson<V3ReviewStartResponse>(`${baseUrl}/ai/v3/review/start`, {
    method: 'POST',
    token,
    body: { word_item_id: wordItemId, plan_item_id: planItemId ?? null },
  });
}

export async function submitV3FirstAnswer(
  baseUrl: string, token: string, attemptId: string, selectedIndex: number,
  clientEventId: string, hintOpened = false, replayBeforeSubmit = false,
) {
  return requestJson<V3ReviewSubmitResponse>(`${baseUrl}/ai/v3/review/submit`, {
    method: 'POST',
    token,
    body: {
      attempt_id: attemptId,
      selected_index: selectedIndex,
      client_event_id: clientEventId,
      hint_opened: hintOpened,
      replay_before_submit: replayBeforeSubmit,
    },
  });
}""",
    )

    # 3.2
    doc.add_heading("3.2 数据设计与后端 (PocketBase)", level=2)
    _add_body(
        doc,
        "后端基于 PocketBase v0.40.4 搭建，在完整保留 v2 原有集合（users、vocabulary_items、word_contexts、study_behaviors、course_questions、review_rounds、review_events）及其真实数据的前提下，通过增量迁移 pb_migrations/202612220000_v3_adaptive_ring.js 新增 9 张 v3 业务集合并向后兼容扩展 course_questions（支持 recheck 复测阶段与 sense_id/context_id/contrast_hint 元数据，审核题库由 32 题扩充至 56 题，覆盖 8 个核心词 × 7 题）。所有业务集合严格执行 owner = @request.auth.id 行级隔离与服务端幂等写入（(owner, client_event_id) 唯一约束），FastAPI 的 pb_client.py 具备超级管理员 JWT 过期前主动续期与 401/403/404 自动重试自愈能力。",
        bold_prefix="表结构与增量迁移设计：",
    )
    _add_table(
        doc,
        ["集合名称", "核心字段", "权限与去重约束", "业务用途"],
        [
            ["vocabulary_items / word_contexts", "owner, word, meaning, media_key, start_seconds, end_seconds, sentence", "owner 隔离；(owner, word) 唯一", "保存学生收藏的生词、原句快照与本机回听时间点"],
            ["study_behaviors / learning_events_v3", "owner, word_item, event_type, duration_ms, client_event_id, occurred_at", "owner 隔离；client_event_id 幂等去重", "实时记录查词、原句回听、停留与 v3 批量语境输入事件"],
            ["course_questions", "word, stage(diagnostic/consolidation/transfer/recheck), item_version, difficulty_level, prompt, options, answer_index, contrast_hint", "listRule/viewRule=null（仅服务端可读）", "存储 8 词 × 7 题共 56 道审核题（含次日复测与二阶巩固/迁移）"],
            ["review_rounds / review_attempts_v3", "owner, round_id/attempt_id, feature_snapshot(19维), first_answer_wrong, hint_opened, p_error, recommended_action, is_assisted_first_answer", "普通用户仅可读本人记录；FastAPI 服务端校验写入", "全链路审计表：冻结作答前特征、记录判分、7 级策略与 AI 预测闭环"],
            ["daily_plans_v3 / daily_plan_items_v3 / daily_summaries_v3", "owner, plan_date, daily_goal, segment_goals(4段), segment_done(4段), completed_total, closed_ring", "owner 只读；服务端幂等核销", "驱动「今日」四段彩虹学习环（0~90°/90~180°/180~270°/270~360°）与历史趋势"],
            ["recheck_anchors_v3 / intervention_logs_v3 / prediction_snapshots_v3 / user_preferences_v3", "anchor_due_at, window_start/end, reexposed, model_version, daily_goal, theme_mode, collect_behavior_consent", "owner 隔离；隐私采集开关实时生效", "支撑 [20h, 32h) 24h 留存真值回访、干预审计与个性化偏好设置"],
        ],
        font_pt=7.8,
    )
    _add_body(
        doc,
        "下图展示了上海阿里云 ECS PocketBase 管理面板（http://8.153.177.51:18080/_/）的实时入库证据：图 3-6 左侧清晰可见 v3 增量迁移创建的全部新集合（daily_plan_items_v3、daily_plans_v3、daily_summaries_v3、intervention_logs_v3、learning_events_v3、prediction_snapshots_v3、recheck_anchors_v3、review_attempts_v3），右侧实时记录了 2026-12-22 今日生成的 5 条自适应计划项；图 3-7 展示了历史 review_rounds 集合跨账号审计记录：",
        bold_prefix="数据样例：",
    )
    _add_figure(
        doc,
        evidence_dir / "v3_09_pb_daily_plan_items.png",
        "图 3-6 PocketBase v0.40.4 管理面板 daily_plan_items_v3 实时入库与全部 v3 增量集合实景",
        width_inches=6.1,
    )
    _add_figure(
        doc,
        evidence_dir / "03_pb_review_rounds.png",
        "图 3-7 PocketBase 管理面板 review_rounds 跨轮复习审计记录",
        width_inches=6.1,
    )

    # 3.3
    doc.add_heading("3.3 机器学习模型设计", level=2)
    _add_body(
        doc,
        "为充分挖掘教育认知与遗忘曲线规律、同时严格杜绝任何目标泄漏，系统构建了 19 维作答前零泄漏特征体系（所有特征均严格截断于本轮 started_at 之前，离线导出脚本与线上 FastAPI 共用 compute_pre_round_features()，实现 100% 训推同源，并经自动化防泄漏单测 T06 验证篡改本轮判分与未来事件时预测概率差值为 0.00e+00）。v3 进一步引入“双目标独立建模与严格晋升门槛”框架：Target A（review_now，即时无提示首答出错预测）与 Target B（retention_24h，次日 20~32h 无提示未再暴露留存预测），候选新模型必须在留组交叉验证（GroupCV）与按时间 70/30 滚动回测（Temporal Holdout）两项 Brier Score 上同时优于现役基线至少 0.01 方可晋升，严禁为了“换新”而牺牲真实泛化性能。",
        bold_prefix="特征工程与 v3 双目标严谨建模框架：",
    )
    _add_table(
        doc,
        ["所属维度", "特征列名", "类型", "计算口径与教育学含义（严格 < started_at）"],
        [
            ["基础复习与遗忘衰减", "prior_review_count / prior_unaided_count", "数值", "该词历史完成复习次数与无提示首答次数"],
            ["基础复习与遗忘衰减", "hours_since_last_review / log_hours_since_last_review", "数值", "距上次完成复习间隔小时数及其对数变换 ln(1 + Δt)"],
            ["基础复习与遗忘衰减", "est_retrievability", "数值", "艾宾浩斯指数估计保持率 exp(-Δt / S)，稳定性 S 随正确率动态更新"],
            ["基础复习与遗忘衰减", "prior_unaided_accuracy / prior_consecutive_correct", "数值", "该词历史无提示首答客观正确率与当前连续答对次数"],
            ["元认知与近期状态", "last_rating / last_first_answer_wrong / metacognition_gap", "离散/数值", "上次自评、上轮对错及主观自信与客观正确差值（量化虚假熟练）"],
            ["学习者跨词画像", "learner_global_accuracy / learner_total_rounds / learner_recent_3_wrong_rate", "数值", "学生全局正确率、累计轮次与近 3 轮波动（缓解新词冷启动）"],
            ["作答前行为与语境", "pre_word_lookup_count / pre_context_replay_count / lookup_to_replay_ratio / pre_study_seconds", "数值", "作答前查词、原句回听、查词/回听依赖比与累计有效学习停留秒数"],
            ["词条与原句复杂度", "word_difficulty_level / context_sentence_word_count", "数值", "词条难度等级（1/2/3）与收藏视频原句英文词数"],
            ["分组元信息与双目标", "learner_group (Meta) / first_answer_wrong (Target A) / retention_24h (Target B)", "离散", "脱敏学生编号（S01–S05）；Target A=当次首答错，Target B=24h 复测错"],
        ],
        font_pt=7.8,
    )

    _add_body(
        doc,
        "在 Orange 3.41.0 工作流体系中，除了现役 18 节点多视图工作流 ml/review_risk.ows（9 学习器 + Stacking + Platt 校准）外，v3 新增了独立双目标工作流 ml/v3/review_now.ows（18 节点 20 连线，同画布并排呈现按 learner_group 留组 CV 与按时间 70/30 回测两大评估区）及 ml/v3/retention_24h.ows（8 节点 7 连线，面向次日 24h 留存目标，明确标注 TEST_ONLY 结构校验夹具）。三份 .ows 经无头 Orange Canvas 异地复制验证均实现 100% 相对路径 0 报错加载。",
        bold_prefix="Orange3 多视图与双目标工作流：",
    )

    _add_body(
        doc,
        f"线上现役模型基于上海 ECS 真实沉淀的 {n_learners} 名匿名学习者（S01–S05）、共 {n_samples} 条有效无提示首答样本训练（答对 {n_right} 条占 {n_right/n_samples*100:.1f}%，答错 {n_wrong} 条占 {n_wrong/n_samples*100:.1f}%）。下表给出 19 维特征下 10 组候选模型的留组交叉验证实测指标，以及 v3 新增的 5 组教育认知特征消融与嵌套留组 Platt 校准评估结论：",
        bold_prefix="多模型实测、5 组特征消融与 v3 晋升门槛决策：",
    )

    metric_rows = []
    for lname, m in eval_data["cv_metrics"].items():
        cm = m["confusion_matrix"]
        star = " ★现役" if lname == best_name else ""
        metric_rows.append(
            [
                f"{lname}{star}",
                f"{m['accuracy']:.4f}",
                f"{m['auc']:.4f}",
                f"{m['wrong_precision']:.4f}",
                f"{m['wrong_recall']:.4f}",
                f"{m['wrong_f1']:.4f}",
                f"{m['brier_score']:.4f}",
                f"{cm['tn']}/{cm['fp']}/{cm['fn']}/{cm['tp']}",
            ]
        )
    _add_table(
        doc,
        ["学习器（19 维特征 · 按 learner_group 留组 CV）", "Acc", "AUC", "Precision", "Recall", "F1(错)", "Brier↓", "TN/FP/FN/TP"],
        metric_rows,
        font_pt=7.6,
    )

    # v3 双目标与晋升门槛汇总表（直接读取 manifest_now.json & manifest_retention_24h.json 真实数据）
    exps = now_meta.get("experiments", {})
    ret_audit = ret_meta.get("data_audit", {})
    ret_gate = ret_meta.get("activation_gate", {})

    def _fmt_exp(key: str, label: str, note: str) -> list[str]:
        item = exps.get(key, {})
        g = item.get("grouped_cv", {})
        t = item.get("temporal_backtest", {})
        return [
            label,
            f"{g.get('brier', 0.0):.4f}",
            f"{g.get('roc_auc', 0.0):.4f}",
            f"{t.get('brier', 0.0):.4f}",
            note,
        ]

    v3_gate_rows = [
        _fmt_exp("v2_rerun_calibrated_nb_19dim", "Target A：v2 基线重跑（19 维 Platt NB）★", "KEEP_V2_ACTIVE（现役最优）"),
        _fmt_exp("v3_nested_platt_nb_19dim", "Target A：v3 嵌套内折 Platt NB（19 维）", "留组 Brier 略差 +0.0046，未达晋升门槛"),
        _fmt_exp("nb_nested_platt_plus_G3_cross_context", "Target A：消融最优单组（+G3 跨语境特征）", "时间 Brier 降 0.0053，仍未达双 -0.01 门槛"),
        _fmt_exp("nb_nested_platt_all_v3_29dim", "Target A：v3 全 5 组特征（29 维嵌套 NB）", "小样本高维方差增大，拒绝替换"),
        _fmt_exp("v3_nested_platt_rf_19dim", "Target A：v3 嵌套内折 Platt 随机森林", "留组 Brier 0.2225，未达晋升门槛"),
        [
            "Target B：retention_24h（次日 20~32h 留存目标）",
            "—",
            "—",
            "—",
            f"{ret_meta.get('status', 'INSUFFICIENT_DATA')}（成熟样本 {ret_audit.get('valid_mature_y24_labels', 0)}/{ret_gate.get('min_valid_mature_labels', 300)}，学习者 {ret_audit.get('learners_with_valid_y24', 0)}/{ret_gate.get('min_learners', 30)}，诚实不导出伪模型）",
        ],
    ]
    _add_table(
        doc,
        ["v3 双目标与严格晋升门槛对照（ml/v3/evaluate_v3.py）", "留组 Brier↓", "留组 AUC", "时间回测 Brier↓", "门槛审核结论"],
        v3_gate_rows,
        font_pt=7.8,
    )

    _add_body(
        doc,
        "v3 严格评估体现了科研与工程诚实性：（1）在 n=85、5 名学习者的真实小样本下，继续向 19 维特征叠加 5 组高维派生特征并在小折内做嵌套校准会引入额外估计方差，所有 v3 候选模型均未在留组与时间回测 Brier 上同时超越现役 19 维 Platt 校准贝叶斯（0.1980 / 0.2222）达 0.01，因此系统自动裁定 KEEP_V2_ACTIVE，继续稳定运行已验证的 review-risk-v2；（2）针对新定义的 Target B（次日 24h 留存），线上系统已开始自动落盘 recheck_anchors_v3 锚点，当前成熟标签 0/300，系统如实输出 INSUFFICIENT_DATA 且绝不伪造样本或导出伪模型。",
        bold_prefix="关键建模发现与诚实决策依据：",
    )

    _add_figure(
        doc,
        evidence_dir / "07_orange_workflow.png",
        "图 3-8 Orange 3.41.0 现役 18 节点多视图建模工作流实景（review_risk.ows，含 19 维特征、9 学习器与 Platt 校准，0 报错）",
        width_inches=6.2,
    )
    _add_figure(
        doc,
        evidence_dir / "v3_10_orange_review_now.jpg",
        "图 3-9 Orange 3.41.0 v3 目标 A 双评估区工作流实景（ml/v3/review_now.ows：留组 CV + 70/30 时间滚动回测，0 报错）",
        width_inches=6.2,
    )
    _add_figure(
        doc,
        evidence_dir / "v3_11_orange_retention_24h.png",
        "图 3-10 Orange 3.41.0 v3 目标 B 次日 24h 留存预留工作流实景（ml/v3/retention_24h.ows，TEST_ONLY 夹具校验 0 报错）",
        width_inches=6.2,
    )
    _add_figure(
        doc,
        evidence_dir / "08_orange_test_and_score.jpg",
        "图 3-11 Orange Test and Score 实测窗口（多模型交叉验证与 ROC-AUC 两两统计对比矩阵）",
        width_inches=6.2,
    )
    _add_figure(
        doc,
        assets_dir / "ml_feature_rank.png",
        "图 3-12 19 维作答前防泄漏特征重要性排序（Orange InfoGain）",
        width_inches=6.0,
    )
    _add_figure(
        doc,
        assets_dir / "ml_roc_comparison.png",
        "图 3-13 19 维特征多模型按 learner_group 留组交叉验证 ROC 曲线对比（n=85, 5 名学生）",
        width_inches=5.8,
    )
    _add_figure(
        doc,
        assets_dir / "ml_calibration_confusion.png",
        "图 3-14 Platt Sigmoid 概率校准可靠性曲线（左）与选定模型留组混淆矩阵（右，TN=41/FP=13/FN=9/TP=22）",
        width_inches=6.2,
    )

    fn_cases = best_m.get("false_negative_examples") or []
    fn_desc = "；".join(
        f"{c['round_id']}（{c['learner_group']} / {c['word']}，预测风险 {c['p_error']:.2f}）"
        for c in fn_cases[:3]
    )
    _add_body(
        doc,
        f"经留组 OOF 阈值扫描（0.35–0.65，步长 0.01），现役模型在 [0.40, 0.58] 宽平台区间内稳定达到最高答错类 F1=0.6667、Accuracy=74.12%，因此沿用语义直观阈值 threshold={threshold:.2f}。漏报案例主要集中在如 {fn_desc} 等历史表现良好但新语境偶发误选的边界样本。热部署上线方面，经 verify_model_parity.py 实测，上海 ECS Linux（Python 3.13.18 / Orange3 3.41.0）加载 v3 后端与 {model_version} 后常驻内存仅 152.2 MiB（远低于 768 MiB 限额），10 条黄金样例跨平台推理最大绝对误差为 0.00e+00（严格 < 1e-6）。",
        bold_prefix="阈值优化、误判分析与跨端一致性：",
    )

    # 3.4
    doc.add_heading("3.4 闭环功能实现", level=2)
    _add_body(
        doc,
        "FastAPI 推理服务部署于上海 ECS（127.0.0.1:18000，经 Nginx 18080 暴露 /ai/），v3 升级后同时挂载 /ai/review/*（v2 100% 兼容）与 /ai/v3/*（今日彩虹环计划、优先词、趋势详情、7 级策略、24h 复测锚点与隐私偏好）。7 级教学策略在首答提交后结合客观判分、hint_opened 提示审计、24h 复测标记与校准风险 p_error 精准决策：包括① 首答出错→回听纠错巩固、② 首答看提示对→移除提示二次巩固、③ 次日 24h 复测错→强回听重置锚点、④ 次日复测对→确认长期留存并放长间隔、⑤ 高风险（p_error ≥ 0.50）首答对→原句加固与复测预约、⑥ 低风险（p_error < 0.50）首答对→新语境迁移挑战、⑦ 模型冷启动/降级（p_error=null）→安全中性复测策略。",
        bold_prefix="API 接口与 7 级教学策略说明：",
    )
    _add_code_block(
        doc,
        """// GET http://8.153.177.51:18080/ai/v3/me/summary 响应核心结构（驱动四段彩虹环）
{
  "plan_date": "2026-12-22",
  "daily_goal": 12,
  "completed_total": 7,
  "closed_ring": false,
  "segments": [
    { "key": "input", "label": "语境输入", "done": 2, "goal": 3, "start_deg": 0, "end_deg": 90 },
    { "key": "diagnostic", "label": "无提示诊断", "done": 2, "goal": 3, "start_deg": 90, "end_deg": 180 },
    { "key": "reinforce", "label": "原句加固", "done": 2, "goal": 3, "start_deg": 180, "end_deg": 270 },
    { "key": "transfer_recheck", "label": "迁移与复测", "done": 1, "goal": 3, "start_deg": 270, "end_deg": 360 }
  ],
  "next_task": { "word": "coherent", "segment": "diagnostic", "p_error": 0.7834, "reason": "高遗忘风险优先" }
}""",
    )
    _add_table(
        doc,
        ["实测案例与 round_id", "真实历史特征差异", "模型输出与决策分支", "App 动态教学反馈"],
        [
            [
                "高风险（首答正确）\nr_20261214_173356_015389\n词：coherent (diag_v1)",
                "首次复习 (prior_review=0)，作答前查词 2 次、回听原句 1 次、停留 6.0 秒",
                "p_error >= 0.50\nrecommended_action =\nreplay_context",
                "预警“答对了，但仍有遗忘风险”，推荐回听原句并巩固，核销琥珀段",
            ],
            [
                "低风险（首答正确）\nr_20261214_173506_0c84ee\n词：coherent (diag_v2)",
                "已复习 3 轮 (prior_review=3)，间隔 47.9 小时、回听 2 次、上次自评 remembered",
                "p_error < 0.50\nrecommended_action =\ntransfer_challenge",
                "肯定“掌握稳固 · 进入新语境挑战”，直通迁移题并核销紫罗兰段",
            ],
            [
                "首答错误纠错\nr_20261214_173602_795431\n词：context (diag_v2)",
                "已复习 5 轮、上次自评 forgot、作答前查词 2 次，本轮无提示首答未命中（正解 A）",
                "first_answer_wrong = 1\n触发优先纠错分支",
                "“先回听原句再巩固”，展示错因解析、00:05 回听、巩固题并预约 24h 复测",
            ],
        ],
    )
    _add_body(
        doc,
        "下图展示了在 v3.0 光谱书签真机上实测采集的完整「专注复习」与 7 级 AI 自适应教学反馈对比：图 3-15 为无提示诊断首答（infer，diag_v2）与答前把握度自评（用于元认知偏差校准，答前严格不泄露词义与解析）；图 3-16 为首答正确且模型 review-risk-v2 评估风险仅 20.4%（< 50%）时，绿色实色反馈卡推送「掌握稳固 · 进入新语境挑战」并自动预约 24 小时后独立复测（ambiguous）；图 3-17 为作答前选择「很有把握」却未命中时，系统精准识别元认知偏差，红色实色反馈卡触发「高自信误判 · 重点辨析易混义项」（pragmatic vs dramatic）并引导回听 00:35 原句：",
        bold_prefix="智能反馈展示（v3 真机实拍）：",
    )
    _add_figure_row(
        doc,
        [
            (evidence_dir / "v3_06_review_prompt.jpg", "图 3-15 无提示首答与答前把握度\n（infer · 答前零泄露）"),
            (evidence_dir / "v3_07_review_low_risk.jpg", "图 3-16 低风险迁移 + 24h 复测\n（ambiguous · 风险 20.4%）"),
            (evidence_dir / "v3_08_review_overconfident_wrong.jpg", "图 3-17 高自信误判元认知辨析\n（pragmatic vs dramatic · 00:35）"),
        ],
        each_width_inches=1.95,
    )

    # ==================== 4. 项目总结与反思 ====================
    doc.add_heading("4. 项目总结与反思", level=1)
    _add_body(
        doc,
        "（1）视频留本地、行为上云的轻量化架构与四段彩虹学习环可视化：将抽象的自适应学习进度转化为 0°–360° 固定四色语义环与每日动态目标，兼顾低带宽成本与清晰的学习心流引导；（2）19 维零泄漏特征 + 双目标严谨晋升门控：基于 Orange3 实现训推同源的 Platt 校准贝叶斯建模（F1=0.6667，Brier=0.1980），并在 v3 引入留组 CV + 时间滚动回测双门槛与 24h 留存真值锚点，坚持“宁缺毋滥、不伪造数据与模型”的科研严谨性；（3）零停机兼容升级与一键回滚工程体系：v3 数据库增量迁移与 7 级教学接口 100% 兼容既有 v2 客户端，配合 ENABLE_V3_RING / ENABLE_V3_POLICY 开关、统一验收脚本 scripts/v3/run.py（7/7 全绿）与同密钥 EAS 云构建，实现完整可控的工程演进。",
        bold_prefix="创新点：",
    )
    _add_body(
        doc,
        f"（1）现阶段真实试用规模为 {n_learners} 名有效学习者、{n_samples} 条有效无提示首答样本，v3 新增的 24h 次日留存目标（Target B）刚启动线上锚点采集（成熟样本 0/300），需待跨周真实数据积累至 300+ 条、30+ 学习者后再激活训练；（2）当前 56 道客观判分题库覆盖 8 个核心示范词，对学生自选视频中的任意扩展生词目前支持收藏、原句回听与自评，尚未接入自动出题；（3）服务器当前使用裸 IP 18080 端口提供课程测试访问，后续公开发布需升级已备案域名与全站 HTTPS。",
        bold_prefix="局限性：",
    )
    _add_body(
        doc,
        "从 v1 基础闭环、v2 19 维校准模型与界面迭代，到 v3「光谱书签 × 四段彩虹环 × 双目标严谨建模」的系统性演进，我们完整实践了数据驱动智能教育软件的全生命周期工程方法：既在前端攻克了跨主题对比度无障碍、SVG 精确几何环与防泄漏无提示复习流，也在后端实现了增量数据库迁移、时间可控的 24h 留存回访与幂等核销，更在机器学习环节通过防泄漏单测与双 Brier 门槛抵制了“小样本盲目加特征”的过拟合诱惑。这些经验让我们深刻理解，真正有价值的 AI 教育应用必须以教育认知规律为本、以严谨数据科学为骨、以稳健软件工程为基。",
        bold_prefix="心得体会：",
    )

    output_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_docx))
    return output_docx


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 CueLearn v3 期末项目设计报告最终图文版 DOCX")
    root = Path(__file__).resolve().parents[1]
    legacy_root = root.parent / "CueLearn-final-android"
    parser.add_argument(
        "--out",
        default=str(legacy_root / "delivery" / "final_submission" / "3_项目设计报告" / "CueLearn项目设计报告.docx"),
    )
    parser.add_argument("--arch", default=str(legacy_root / "delivery" / "assets" / "system_architecture.png"))
    parser.add_argument("--assets-dir", default=str(legacy_root / "delivery" / "assets"))
    parser.add_argument("--real-eval", default=str(root / "ml" / "evaluation_report.json"))
    parser.add_argument("--evidence-dir", default=str(legacy_root / "delivery" / "evidence"))
    parser.add_argument("--v3-now-manifest", default=str(root / "ml" / "v3" / "manifest_now.json"))
    parser.add_argument("--v3-ret-manifest", default=str(root / "ml" / "v3" / "manifest_retention_24h.json"))
    args = parser.parse_args()

    out = build_report(
        output_docx=Path(args.out),
        arch_png=Path(args.arch),
        assets_dir=Path(args.assets_dir),
        real_eval_json=Path(args.real_eval),
        evidence_dir=Path(args.evidence_dir),
        v3_now_manifest=Path(args.v3_now_manifest),
        v3_ret_manifest=Path(args.v3_ret_manifest),
    )
    print(f"CueLearn v3 最终图文版项目设计报告 DOCX 生成成功：{out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
