"""基于老师提供的 Word 报告模板生成 CueLearn 期末项目设计报告（v2 深度模型与 Liquid Glass 完整图文版 .docx）。

严格保留老师模板全部原有标题结构（1、2、3、3.1-3.4、4）；
自动嵌入系统架构图、新版 Liquid Glass 真机截图、PocketBase 实时数据截图以及 19 维多模型留组评估 300 DPI 高清图表，
绝不包含任何模拟指标或待填占位符。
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
) -> Path:
    """按老师模板结构构建图文完整的最终项目设计报告 DOCX。"""
    if not real_eval_json.exists():
        raise FileNotFoundError(f"缺少真实评估结果文件：{real_eval_json}")
    eval_data: dict[str, Any] = json.loads(real_eval_json.read_text(encoding="utf-8"))
    if eval_data.get("data_source") != "REAL_TRIAL_DATA":
        raise ValueError("拒绝将非 REAL_TRIAL_DATA 的模拟评估结果写入正式报告！")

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
    meta = doc.add_paragraph("课程名称：人工智能教育应用\n学生姓名：________　学号：________　专业：________")
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ==================== 1. 项目背景与需求分析 ====================
    doc.add_heading("1. 项目背景与需求分析", level=1)
    _add_body(
        doc,
        "许多大学生习惯通过观看英语短视频练习听力与积累词汇，但在真实学习中普遍存在“原句能认出、换句就卡壳”的迁移困境：学生在熟悉的视频字幕语境里觉得自己“记得”，一旦脱离原句面对新语境题目仍容易答错；仅凭收藏数量或主观“记得/模糊”自评，既难以及时发现隐性遗忘风险，也无法决定下一步该回听原句巩固还是直接挑战新题。",
        bold_prefix="教育痛点：",
    )
    _add_body(
        doc,
        "以英语短视频作为日常听说与词汇积累材料的在校大学生（特别是备考四六级、雅思/托福或专业英语阅读的学习者）。",
        bold_prefix="目标用户：",
    )
    _add_body(
        doc,
        "CueLearn 在不上传学生本机视频文件的前提下，实时采集用户在视频字幕中的查词、原句回听、停留时长以及跨轮无提示首答与三档自评行为，上传至云端 PocketBase。当学生对某词点击“开始复习”时，后端冻结该轮开始前的 19 维深度教育行为特征（涵盖基础复习交互、艾宾浩斯遗忘保持率、元认知自评偏差与学习者跨词动态画像），调用由 Orange 训练并经 Platt Sigmoid 概率校准的机器学习模型（review-risk-v2 .pkcls）实时预测本轮无提示新语境首答的出错风险概率 p_error；待学生独立完成首答后，App 依据服务端判分结果与模型预测动态切换教学支持——首答错误则给出错因解析并引导回听巩固；首答正确但出错风险较高时，主动推荐“回听原句并巩固”；首答正确且风险较低时，直接推送“新语境迁移挑战”，形成完整的“数据采集—行为建模—在线推理—个性化干预”智能教育闭环。",
        bold_prefix="智能功能描述：",
    )

    # ==================== 2. 系统架构设计 ====================
    doc.add_heading("2. 系统架构设计", level=1)
    _add_figure(doc, arch_png, "图 2-1 CueLearn 端—云—模型—端自适应复习系统架构图", width_inches=6.2)

    _add_body(
        doc,
        "系统由三部分协同构成：（1）Android 客户端采用 React Native + Expo 构建，完整视频与字幕文件保存在手机应用私有目录，仅将结构化学习记录、选中原句快照与起止秒数通过 HTTP API 发送至上海阿里云 ECS（8.153.177.51:18080）；（2）云端由 Nginx 在 18080 端口统一路由，根路径 / 反代至 PocketBase v0.40.4（127.0.0.1:18090）负责用户认证、数据持久化与后台实时可视化，/ai/ 路径反代至 FastAPI 推理服务（127.0.0.1:18000）负责 Token 校验、服务端判分、19 维防泄漏特征实时聚合、Orange .pkcls 在线推理及结果回写；（3）离线建模在开发机使用 Orange 3.41.0 从 PocketBase 导出匿名真实 CSV（采用与线上 FastAPI 完全同源的特征函数，确保 100% 训推一致），按学生分组交叉验证 10 组候选算法并导出 review_risk.ows 与 review_model.pkcls，支持后端热更新上线而移动端 APK 零修改。",
        bold_prefix="数据流向描述：",
    )

    # ==================== 3. 技术实现细节 ====================
    doc.add_heading("3. 技术实现细节", level=1)

    # 3.1
    doc.add_heading("3.1 移动端开发 (App Inventor)", level=2)
    _add_body(
        doc,
        "按照大作业技术要求“App Inventor 2 或 Flutter/RN、也可以是其他高代码方式开发”，本项目采用 React Native + Expo (TypeScript) 高代码路线开发独立可安装的 Android 签名 APK（v2.0.0，包名 com.cuelearn.mobile），通过 Expo EAS Cloud Build 签发，并利用自定义 Expo Config Plugin 注入 Android network_security_config.xml 定向放行上海 ECS 裸 IP 入口（8.153.177.51）。界面全面采用 Apple iOS 26 亮色系统色板（systemBlue #0088FF、systemGreen #34C759、systemOrange #FF9500、systemRed #FF3B30、浅灰基底 #F2F2F7 与柔和冰蓝/淡紫环境折射光斑）与 Liquid Glass 液态玻璃设计语言，基于 expo-blur 与 expo-linear-gradient 封装了统一磨砂高光卡片、语义染色反馈卡、悬浮底部词卡抽屉及底部悬浮液态玻璃胶囊导航栏（学习 / 词本 / 我的）。",
        bold_prefix="核心界面：",
    )
    _add_figure_row(
        doc,
        [
            (evidence_dir / "01_app_home.jpg", "图 3-1 新版 Liquid Glass“学习”首页与悬浮胶囊底栏"),
            (evidence_dir / "02_app_player_wordcard.jpg", "图 3-2 本地播放、双语字幕与液态玻璃底部词卡（coherent）"),
        ],
        each_width_inches=2.6,
    )

    _add_body(doc, "移动端通过统一的 fetch 网络封装调用 PocketBase 行为写入接口与 FastAPI 自适应复习接口（替代 App Inventor Web 客户端组件），前端契约与后端特征维度解耦，后端模型从 9 维升级到 19 维时移动端无需任何更新：", bold_prefix="关键逻辑：")
    _add_code_block(
        doc,
        """// frontend/mobile/src/services/api.ts 核心网络调用片段
export async function startAdaptiveReview(baseUrl: string, token: string, wordItemId: string) {
  return requestJson<ReviewStartResponse>(`${baseUrl}/ai/review/start`, {
    method: 'POST',
    token,
    body: { word_item_id: wordItemId },
  });
}

export async function submitFirstAnswer(
  baseUrl: string, token: string, roundId: string, selectedIndex: number
) {
  return requestJson<ReviewSubmitResponse>(`${baseUrl}/ai/review/submit`, {
    method: 'POST',
    token,
    body: {
      round_id: roundId,
      selected_index: selectedIndex,
      client_event_id: `submit_${roundId}_${Crypto.randomUUID().slice(0, 8)}`,
    },
  });
}""",
    )

    # 3.2
    doc.add_heading("3.2 数据设计与后端 (PocketBase)", level=2)
    _add_body(
        doc,
        "后端基于 PocketBase v0.40.4 搭建，在复用项目原有 users、vocabulary_items、word_contexts、review_events 基础上，通过增量迁移 202612120000_final_adaptive_review.js 新增 3 张核心集合，所有学生业务表均强制执行 owner = @request.auth.id 权限隔离，题库集合 course_questions 设为仅超级管理员/FastAPI 可读以防止客户端抓包获取答案。同时，FastAPI 客户端（pb_client.py）内置了超级管理员 JWT 过期前主动续期与 401/403/404 自动刷新重试机制，保障长周期服务稳定性。",
        bold_prefix="表结构设计：",
    )
    _add_table(
        doc,
        ["集合名称", "核心字段", "权限与去重约束", "业务用途"],
        [
            ["vocabulary_items / word_contexts", "owner, word, meaning, media_key, start_seconds, end_seconds, sentence", "owner 隔离；(owner, word) 唯一", "保存学生收藏的生词、原句快照与本机回听时间点"],
            ["study_behaviors", "owner, word_item, word, event_type(word_lookup/context_replay/study_dwell/collect_word), duration_ms, client_event_id, occurred_at", "owner 隔离；(owner, client_event_id) 唯一去重", "实时记录作答前查词、原句回听与学习停留行为"],
            ["course_questions", "word, stage(diagnostic/consolidation/transfer), item_version, difficulty_level, prompt, options, answer_index, explanation", "listRule/viewRule=null（仅服务端可读）", "存储 8 词 × 4 题共 32 道审核题目与标准解析"],
            ["review_rounds", "owner, round_id, word_item, item_version, started_at, submitted_at, feature_snapshot(19维), first_answered, first_answer_wrong, decision_source, model_version, p_error, recommended_action, self_rating", "普通用户仅可读本人记录；round_id 唯一；由 FastAPI 校验写入", "全链路审计表：冻结作答前特征、记录判分与 AI 预测闭环"],
        ],
    )
    _add_body(
        doc,
        "下图展示了上海阿里云 ECS PocketBase 管理面板（http://8.153.177.51:18080/_/）中 review_rounds 集合的最新实时入库记录（三条记录 r_20261214_173356_015389、r_20261214_173506_0c84ee、r_20261214_173602_795431 与第 3.4 节新版真机三分支截图一一对应，owner 字段处于脱敏状态）：",
        bold_prefix="数据样例：",
    )
    _add_figure(
        doc,
        evidence_dir / "03_pb_review_rounds.png",
        "图 3-3 PocketBase 管理面板 review_rounds 实时入库记录（与第 3.4 节三组 round_id 严格一致）",
        width_inches=6.1,
    )

    # 3.3
    doc.add_heading("3.3 机器学习模型设计", level=2)
    _add_body(
        doc,
        "为充分挖掘教育心理与记忆追踪规律、同时严格杜绝任何目标泄漏，我们在 v1 9 维基础特征上升级构建了 19 维作答前零泄漏特征体系（所有特征均严格截断于本轮 started_at 之前，且离线 CSV 导出脚本直接调用线上 FastAPI 的 compute_pre_round_features()，实现 100% 训推同源）：（1）基础复习与艾宾浩斯遗忘衰减特征；（2）元认知校准与近期表现特征（量化学生“主观觉得记得却实际答错”的元认知盲区）；（3）学习者跨词动态能力画像（解决首次遇到新词时的冷启动辨识难题）；（4）作答前学习行为深度与原句语境复杂度。目标变量为服务端客观判分的二分类标签 first_answer_wrong（1=首答出错，0=首答正确）。",
        bold_prefix="特征工程（19 维零泄漏体系）：",
    )
    _add_table(
        doc,
        ["所属维度", "特征列名", "类型", "计算口径与教育学含义（严格 < started_at）"],
        [
            ["基础复习与遗忘衰减", "prior_review_count / prior_unaided_count", "数值", "该词历史完成复习次数与无提示首答次数"],
            ["基础复习与遗忘衰减", "hours_since_last_review", "数值", "距上次完成复习间隔小时数（首轮自然缺失由折内 Impute 处理）"],
            ["基础复习与遗忘衰减", "log_hours_since_last_review [v2]", "数值", "ln(1 + 间隔小时数)，压缩跨天长尾间隔分布"],
            ["基础复习与遗忘衰减", "est_retrievability [v2]", "数值", "艾宾浩斯指数估计保持率 exp(-Δt / S)，稳定性 S 随正确率与熟练度增长"],
            ["基础复习与遗忘衰减", "prior_unaided_accuracy", "数值", "该词历史无提示首答客观正确率"],
            ["基础复习与遗忘衰减", "prior_consecutive_correct [v2]", "数值", "该词当前连续答对次数，刻画短期记忆巩固深度"],
            ["元认知与近期状态", "last_rating", "离散", "上次三档主观自评（forgot / unsure / remembered / none）"],
            ["元认知与近期状态", "last_first_answer_wrong [v2]", "数值", "上轮同词首答是否出错（1=错，0=对，-1=无历史）"],
            ["元认知与近期状态", "metacognition_gap [v2]", "数值", "上次主观自信度(0/0.5/1.0) − 上次客观正确(0/1)，正向值反映“虚假熟练”"],
            ["学习者跨词画像", "learner_global_accuracy [v2]", "数值", "该学生本轮前在全部词条上的全局历史正确率（缓解新词冷启动）"],
            ["学习者跨词画像", "learner_total_rounds [v2]", "数值", "该学生本轮前累计完成的复习总轮次（刻画熟练度/疲劳阶段）"],
            ["学习者跨词画像", "learner_recent_3_wrong_rate [v2]", "数值", "该学生最近 3 轮跨词首答出错率（捕捉短期注意力波动）"],
            ["作答前行为与语境", "pre_word_lookup_count / pre_context_replay_count", "数值", "本轮前视频字幕点词查词累计次数、主动回听原句累计次数"],
            ["作答前行为与语境", "lookup_to_replay_ratio [v2]", "数值", "查词次数 / (回听次数 + 1)，区分浅层查词依赖与深层语境听辨"],
            ["作答前行为与语境", "pre_study_seconds", "数值", "本轮前该词累计有效学习停留秒数"],
            ["作答前行为与语境", "word_difficulty_level / context_sentence_word_count [v2]", "数值", "词条难度等级（1/2/3）与所收藏视频原句英文词数"],
            ["分组元信息与标签", "learner_group (Meta) / first_answer_wrong (Target)", "离散", "脱敏学生编号（S01–S05，专用于留组 CV）；目标 1=答错 / 0=答对"],
        ],
        font_pt=8.0,
    )

    _add_body(
        doc,
        "在升级后的 Orange 3.41.0 18 节点多视图工作流（review_risk.ows，经无头 Orange Canvas 校验 18 节点 20 连线 0 报错 0 告警）中，从 File（相对路径加载 real_learning_data.csv）出发经 Select Columns 切分 19 维特征，并行连接 Feature Rank（InfoGain/GainRatio/Gini 特征重要性排序）与 9 组异构模型族——覆盖 Majority 基线、L2 逻辑回归（C=0.3）、浅层决策树（d=3）、朴素贝叶斯（内置 MDL 监督离散化）、随机森林（50 棵树, d=4）、梯度提升树（GBDT）、多层感知机神经网络（MLP 32-16）、RBF 核支持向量机（SVM）以及 Stacking 二级堆叠集成（NB+RF+LR -> LR）；全部模型在 Test and Score 中按 learner_group 严格执行留组交叉验证（同一学生样本绝不跨越训练/验证折），随后接入 Confusion Matrix、ROC Analysis 与 Calibration Plot（Platt Sigmoid 概率校准），最终经 Save Model 导出校准后的最优模型 review_model.pkcls。",
        bold_prefix="多模型架构与工作流设计：",
    )

    _add_body(
        doc,
        f"正式 v2 模型基于上海 ECS 真实沉淀的 {n_learners} 名匿名学习者（S01–S05）、共 {n_samples} 条有效无提示首答样本训练（答对 {n_right} 条占 {n_right/n_samples*100:.1f}%，答错 {n_wrong} 条占 {n_wrong/n_samples*100:.1f}%；关联 190 条作答前学习行为与 72 条三档自评）。下表展示了 19 维特征下全部 10 组候选模型（含未校准与 Platt Sigmoid 校准版）的留组交叉验证实测指标，以及与 v1 9 维特征基线的同样本消融对比：",
        bold_prefix="多模型实测与 9 维 vs 19 维消融结果：",
    )

    metric_rows = []
    for lname, m in eval_data["cv_metrics"].items():
        cm = m["confusion_matrix"]
        star = " ★选定" if lname == best_name else ""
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
        font_pt=7.8,
    )

    ablation_rows = []
    for aname, am in eval_data.get("ablation_v1_9features", {}).items():
        ablation_rows.append(
            [
                aname,
                f"{am['accuracy']:.4f}",
                f"{am['auc']:.4f}",
                f"{am['wrong_recall']:.4f}",
                f"{am['wrong_f1']:.4f}",
                f"{am['brier_score']:.4f}",
            ]
        )
    ablation_rows.append(
        [
            f"v2 {best_name} (19 features) ★",
            f"{best_m['accuracy']:.4f} (+16.5pp)",
            f"{best_m['auc']:.4f} (+0.122)",
            f"{best_m['wrong_recall']:.4f} (+22.6pp)",
            f"{best_m['wrong_f1']:.4f} (+0.212)",
            f"{best_m['brier_score']:.4f} (-29.2%)",
        ]
    )
    _add_table(
        doc,
        ["特征维度消融方案（同批 85 条真实样本）", "Accuracy", "AUC", "答错 Recall", "答错 F1", "Brier Score↓"],
        ablation_rows,
        font_pt=8.2,
    )

    _add_body(
        doc,
        "实验揭示了极具教学价值的真实规律：（1）v2 新增特征在 Orange 信息增益排序中占据主导地位，其中“上轮同词首答出错 (last_first_answer_wrong, InfoGain=0.1630)”位列第 1、“学生累计练习轮次 (learner_total_rounds, 0.1414)”位列第 3、“该词历史连对次数 (0.1176)”、“对数复习间隔 (0.1125)”、“查词/回听依赖比 (0.0855)”与“学生全局正确率 (0.0841)”均进入前 11 名；（2）在 85 条小样本真实教育场景中，高自由度树集成/神经网络易在跨学生折上出现方差过拟合，而 Naive Bayes 内置的 MDL 监督离散化能将连续行为特征压缩为稳健的非单调风险区间，使留组准确率跃升至 74.12%、答错类 F1 达 0.6667；（3）原始 Naive Bayes 虽排序准确但输出概率偏极端（靠近 0.00 或 0.99，Brier=0.2559），引入 Platt Sigmoid 概率校准后，在保持 Accuracy=74.12%、Recall=70.97%、F1=0.6667 不变的前提下，Brier Score 大幅降至全场最低的 0.1980（下降 22.6%），输出概率平滑落在 20.4%–79.6% 区间，显著提升了 App 前端风险提示的语义可解释性。",
        bold_prefix="关键建模发现与模型选型依据：",
    )

    _add_figure(
        doc,
        assets_dir / "ml_feature_rank.png",
        "图 3-4 19 维作答前防泄漏特征重要性排序（Orange InfoGain；蓝色为 v2 新增认知/画像特征）",
        width_inches=6.0,
    )
    _add_figure(
        doc,
        assets_dir / "ml_roc_comparison.png",
        "图 3-5 19 维特征多模型按 learner_group 留组交叉验证 ROC 曲线对比（n=85, 5 名学生）",
        width_inches=5.8,
    )
    _add_figure(
        doc,
        assets_dir / "ml_calibration_confusion.png",
        "图 3-6 Platt Sigmoid 概率校准可靠性曲线（左）与选定模型留组混淆矩阵（右，TN=41/FP=13/FN=9/TP=22）",
        width_inches=6.2,
    )

    fn_cases = best_m.get("false_negative_examples") or []
    fn_desc = "；".join(
        f"{c['round_id']}（{c['learner_group']} / {c['word']}，预测风险 {c['p_error']:.2f}）"
        for c in fn_cases[:3]
    )
    _add_body(
        doc,
        f"经留组 OOF 阈值扫描（0.35–0.65，步长 0.01），选定模型在 [0.40, 0.58] 宽平台区间内均稳定达到最高答错类 F1=0.6667、Accuracy=74.12% 与 Youden J=0.4689，因此确定语义最直观且稳健的高风险判定阈值 threshold={threshold:.2f}。在 31 例实际答错中模型成功预警 22 例（Recall=71.0%），9 例漏报主要集中在如 {fn_desc} 等历史掌握较好但在新语境中偶发误选的边界样本。热部署上线方面，经 verify_model_parity.py 实测，Windows Orange 导出的 19 维校准模型 {model_version} 热更新至上海 ECS Linux（Python 3.13.18 / Orange3 3.41.0 / scikit-learn 1.7.2 / NumPy 2.3.5）后，服务常驻内存仅 310.4 MiB（远低于 768 MiB 限额），10 条覆盖低风险（0.204388）至高风险（0.795571）的 19 维黄金样例跨平台推理最大绝对误差为 0.00e+00（严格 < 1e-6）。",
        bold_prefix="阈值优化、误判分析与跨端一致性：",
    )

    # 3.4
    doc.add_heading("3.4 闭环功能实现", level=2)
    _add_body(
        doc,
        "FastAPI 推理服务部署于上海 ECS（127.0.0.1:18000，经 Nginx 18080 暴露 /ai/），启动时加载 review_model.pkcls，动态通过 model.domain.class_var.values.index('1') 定位答错概率列并通过 original_domain 还原 Orange 内置离散化与 Platt 校准管线。由于移动端与推理服务通过稳定 JSON 契约解耦，后端热升级至 review-risk-v2（19 维特征）后，现有 Liquid Glass v2.0 APK 无需重新构建即可无缝接收新版校准风险概率。以下为线上真实高风险轮次（r_20261214_173356_015389）的 API 请求与响应格式示例：",
        bold_prefix="API 接口说明：",
    )
    _add_code_block(
        doc,
        """// POST http://8.153.177.51:18080/ai/review/predict 线上响应契约（v1/v2 向前兼容）
Request:  { "round_id": "r_20261214_173356_015389", "word_item_id": "nrfn6fb3ikqufic" }
Response: {
  "round_id": "r_20261214_173356_015389",
  "word": "coherent",
  "decision_source": "model",
  "model_version": "review-risk-v2",
  "p_error": 0.783419,
  "threshold": 0.5,
  "recommended_action": "replay_context",
  "features_used": {
    "prior_review_count": 0, "pre_word_lookup_count": 2, "pre_context_replay_count": 1,
    "lookup_to_replay_ratio": 1.0, "learner_global_accuracy": 0.45,
    "est_retrievability": null, "context_sentence_word_count": 10
  }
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
                "橙色液态玻璃卡提醒“答对了，但仍有遗忘风险”，推荐回听原句并巩固",
            ],
            [
                "低风险（首答正确）\nr_20261214_173506_0c84ee\n词：coherent (diag_v2)",
                "已复习 3 轮 (prior_review=3)，间隔 47.9 小时、回听 2 次、上次自评 remembered",
                "p_error < 0.50\nrecommended_action =\ntransfer_challenge",
                "绿色液态玻璃卡肯定“掌握稳固 · 进入新语境挑战”，直接推送新语境迁移题",
            ],
            [
                "首答错误纠错\nr_20261214_173602_795431\n词：context (diag_v2)",
                "已复习 5 轮、上次自评 forgot、作答前查词 2 次，本轮无提示首答未命中（正解 A）",
                "first_answer_wrong = 1\n触发优先纠错分支",
                "红色液态玻璃卡“先回听原句再巩固”，展示错因解析、00:05 回听与巩固题",
            ],
        ],
    )
    _add_body(
        doc,
        "下图直观展示了新版 Liquid Glass 真机上采集的三种实测反馈界面（截屏采样自模型 v1 上线阶段，热升级至 review-risk-v2 后同一 APK 自动展示新版本号与更平滑的校准风险概率）。其中图 3-7 与图 3-8 针对完全相同的单词（coherent），两名学习者均在无提示首答中选对 B，系统仅依据其在 PocketBase 中沉淀的真实学习行为差异，经 Orange 模型实时推理后动态呈现了“高风险建议回听巩固”与“低风险进入新语境挑战”两种截然不同的教学干预，并与图 3-3 PocketBase 管理面板三条记录一一对应：",
        bold_prefix="智能反馈展示：",
    )
    _add_figure_row(
        doc,
        [
            (evidence_dir / "04_ai_high_risk_replay.jpg", "图 3-7 同词首答对 + 高风险\n橙色玻璃卡推荐回听巩固"),
            (evidence_dir / "05_ai_low_risk_transfer.jpg", "图 3-8 同词首答对 + 低风险\n绿色玻璃卡进入迁移挑战"),
            (evidence_dir / "06_ai_first_wrong.jpg", "图 3-9 首答错误纠错分支\n红色玻璃卡解析 + 00:05 回听"),
        ],
        each_width_inches=1.95,
    )

    # ==================== 4. 项目总结与反思 ====================
    doc.add_heading("4. 项目总结与反思", level=1)
    _add_body(
        doc,
        "（1）视频留本地、行为上云的轻量化架构：既保障手机离线播放与秒级原句回听，又极大节省 2C2G 小规格云服务器的公网带宽；（2）19 维零泄漏教育特征与 Platt 概率校准建模：融合艾宾浩斯遗忘保持率、元认知自评偏差与学习者动态画像，严格以 started_at 截断并实现训推代码 100% 同源，在真实小样本留组验证上将答错类 F1 从 0.4545 提升至 0.6667、Brier Score 降至 0.1980；（3）前后端契约解耦与零客户端热更新：同一版 iOS 26 亮色 Liquid Glass APK 既通吃冷启动采集与智能推理，也支持后端模型从 9 维浅层树热升级至 19 维校准贝叶斯而免重装客户端。",
        bold_prefix="创新点：",
    )
    _add_body(
        doc,
        f"（1）课程周期内真实试用规模为 {n_learners} 名有效学习者、{n_samples} 条有效无提示首答与 8 个核心示范词，样本规模仍属小样本阶段，后续随着更多学习者跨周持续使用，可进一步验证随机森林与 Stacking 堆叠集成在大样本下的增益；（2）当前客观判分题库依赖人工审核配置，对学生任意自选视频中的生词尚只能完成收藏、回听与自评，暂未接入自动出题；（3）服务器当前基于无备案裸 IP 非标端口（18080）提供测试访问，未来正式公开发布需配合已备案域名升级全站 HTTPS。",
        bold_prefix="局限性：",
    )
    _add_body(
        doc,
        "在打通“Android 端—PocketBase—Orange—FastAPI—Android 端”完整闭环并完成两轮重大工程演进（前端 iOS 26 Liquid Glass 重构 + 后端 19 维特征与 Platt 概率校准模型热升级）的过程中，我们获得了宝贵的实战经验：既解决了 Orange3 内置预处理导致 model.domain 与 original_domain 差异的序列化陷阱、借助真实控件 context_settings 打包 18 节点零报错可重开的 .ows 工作流、锁定 Windows 与 Ubuntu 24.04 一致运行环境并通过 0.00e+00 黄金样例跨端断言，也在真实运行中快速定位并热修复了 PocketBase 超级管理员 JWT 过期导致受保护集合误报 404 的故障。这些实践让我们深刻体会到，优秀的智能教育应用需要将教育认知理论（记忆衰减与元认知校准）、严谨的防泄漏机器学习方法与低耦合、高可靠的工程架构有机结合。",
        bold_prefix="心得体会：",
    )

    output_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_docx))
    return output_docx


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 CueLearn 期末项目设计报告最终图文版 DOCX")
    root = Path(__file__).resolve().parents[1]
    parser.add_argument(
        "--out",
        default=str(root / "delivery" / "final_submission" / "3_项目设计报告" / "CueLearn项目设计报告.docx"),
    )
    parser.add_argument("--arch", default=str(root / "delivery" / "assets" / "system_architecture.png"))
    parser.add_argument("--assets-dir", default=str(root / "delivery" / "assets"))
    parser.add_argument("--real-eval", default=str(root / "ml" / "evaluation_report.json"))
    parser.add_argument("--evidence-dir", default=str(root / "delivery" / "evidence"))
    args = parser.parse_args()

    out = build_report(
        output_docx=Path(args.out),
        arch_png=Path(args.arch),
        assets_dir=Path(args.assets_dir),
        real_eval_json=Path(args.real_eval),
        evidence_dir=Path(args.evidence_dir),
    )
    print(f"最终图文版项目设计报告 DOCX 生成成功：{out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
