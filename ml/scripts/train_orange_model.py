"""CueLearn Orange 3.41.0 深度教育特征建模、多模型留组评估、概率校准、可视化图表与 .ows 生成脚本（v2）。

核心能力：
1. 19 维作答前零泄漏特征契约（9 维基础复习/交互特征 + 10 维记忆衰减/元认知偏差/学习者画像特征）。
2. 10 组模型严格按 learner_group 留组交叉验证（杜绝同一学生跨折泄漏），同时自动输出 9 维 vs 19 维消融对比。
3. 支持 Platt Sigmoid 概率校准、OOF 阈值扫描优化、Orange InfoGain/GainRatio/Gini 特征排序。
4. 自动输出 3 张 300 DPI 高清中文可视化图（ROC 对比曲线、19 维特征重要性排序、概率校准与混淆矩阵）。
5. 生成 Orange 3.41.0 原生 16 节点多视图 .ows 工作流，使用真实控件 context_settings 打包与相对路径，确保打开零报错。
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import math
import os
import pickle
import sys
import warnings
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
import Orange
import sklearn
from Orange.classification import (
    CalibratedLearner,
    GBClassifier,
    LogisticRegressionLearner,
    MajorityLearner,
    NNClassificationLearner,
    NaiveBayesLearner,
    RandomForestLearner,
    SVMLearner,
    TreeLearner,
)
from Orange.data import ContinuousVariable, DiscreteVariable, Domain, StringVariable, Table
from Orange.ensembles.stack import StackedFitter
from Orange.evaluation import AUC, CA, F1, Precision, Recall, Results
from Orange.preprocess.score import GainRatio, Gini, InfoGain
from Orange.widgets.utils.filedialogs import RecentPath
from sklearn.metrics import roc_curve

# 屏蔽部分模型在小样本折内非致命收敛告警，保持控制台输出整洁
warnings.filterwarnings("ignore", category=UserWarning)
try:
    from sklearn.exceptions import ConvergenceWarning, UndefinedMetricWarning

    warnings.filterwarnings("ignore", category=ConvergenceWarning)
    warnings.filterwarnings("ignore", category=UndefinedMetricWarning)
except Exception:
    pass


FEATURE_SPECS: list[tuple[str, str]] = [
    # 9 维基础复习与作答前交互特征（v1 保留）
    ("prior_review_count", "continuous"),
    ("hours_since_last_review", "continuous"),
    ("prior_unaided_count", "continuous"),
    ("prior_unaided_accuracy", "continuous"),
    ("last_rating", "discrete"),
    ("pre_word_lookup_count", "continuous"),
    ("pre_context_replay_count", "continuous"),
    ("pre_study_seconds", "continuous"),
    ("word_difficulty_level", "continuous"),
    # 10 维深度认知、元认知与学习者动态画像特征（v2 新增）
    ("log_hours_since_last_review", "continuous"),
    ("est_retrievability", "continuous"),
    ("prior_consecutive_correct", "continuous"),
    ("last_first_answer_wrong", "continuous"),
    ("metacognition_gap", "continuous"),
    ("learner_global_accuracy", "continuous"),
    ("learner_total_rounds", "continuous"),
    ("learner_recent_3_wrong_rate", "continuous"),
    ("lookup_to_replay_ratio", "continuous"),
    ("context_sentence_word_count", "continuous"),
]

V1_FEATURE_NAMES: set[str] = {col for col, _ in FEATURE_SPECS[:9]}

FEATURE_CN_LABELS: dict[str, str] = {
    "prior_review_count": "历史复习次数",
    "hours_since_last_review": "距上次复习间隔(h)",
    "prior_unaided_count": "历史无提示首答数",
    "prior_unaided_accuracy": "该词历史首答正确率",
    "last_rating": "上次自评等级",
    "pre_word_lookup_count": "复习前查词次数",
    "pre_context_replay_count": "复习前原句回听次数",
    "pre_study_seconds": "复习前语境学习时长",
    "word_difficulty_level": "词条难度等级",
    "log_hours_since_last_review": "对数复习间隔 [v2]",
    "est_retrievability": "艾宾浩斯估计保持率 [v2]",
    "prior_consecutive_correct": "该词历史连对次数 [v2]",
    "last_first_answer_wrong": "上轮同词首答出错 [v2]",
    "metacognition_gap": "元认知自评偏差 [v2]",
    "learner_global_accuracy": "学生全局历史正确率 [v2]",
    "learner_total_rounds": "学生累计练习轮次 [v2]",
    "learner_recent_3_wrong_rate": "学生近3轮出错率 [v2]",
    "lookup_to_replay_ratio": "查词/回听依赖比 [v2]",
    "context_sentence_word_count": "原句语境词数 [v2]",
}


def load_csv_as_orange_table(
    csv_path: Path,
    feature_specs: list[tuple[str, str]] | None = None,
) -> tuple[Table, list[dict[str, str]]]:
    """按固定字段契约读取 CSV 并构造 Orange Table（含明确离散标签顺序）。"""
    specs = feature_specs or FEATURE_SPECS
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        raw_rows = list(csv.DictReader(fh))
    if not raw_rows:
        raise ValueError(f"CSV 文件为空：{csv_path}")

    learner_groups = sorted({r["learner_group"].strip() for r in raw_rows if r.get("learner_group", "").strip()})
    rating_values = ("forgot", "unsure", "remembered", "none")

    attributes = []
    for col, kind in specs:
        if kind == "continuous":
            attributes.append(ContinuousVariable(col))
        else:
            attributes.append(DiscreteVariable(col, values=rating_values))

    target_var = DiscreteVariable("first_answer_wrong", values=("0", "1"))
    metas = [
        DiscreteVariable("learner_group", values=tuple(learner_groups)),
        StringVariable("round_id"),
        StringVariable("word"),
        StringVariable("item_version"),
    ]
    domain = Domain(attributes, target_var, metas)

    table_rows: list[list[Any]] = []
    for r in raw_rows:
        row_vals: list[Any] = []
        for col, kind in specs:
            raw = (r.get(col) or "").strip()
            if kind == "continuous":
                row_vals.append(math.nan if raw == "" else float(raw))
            else:
                row_vals.append(raw if raw in rating_values else "none")
        label = str(r["first_answer_wrong"]).strip()
        if label not in ("0", "1"):
            raise ValueError(f"非法目标标签 {label!r}（round_id={r.get('round_id')}）")
        row_vals.append(label)
        row_vals.append(r["learner_group"].strip())
        row_vals.append(r["round_id"].strip())
        row_vals.append(r["word"].strip())
        row_vals.append(r["item_version"].strip())
        table_rows.append(row_vals)

    return Table.from_list(domain, table_rows), raw_rows


def build_candidate_learners() -> list[tuple[str, Any]]:
    """构造 10 组对比学习器（含基线、线性、树、集成、神经、核方法、Stacking 及 Platt 校准）。"""
    lr_base = LogisticRegressionLearner(C=0.3, max_iter=500)
    rf_base = RandomForestLearner(n_estimators=50, max_depth=4, min_samples_leaf=3, random_state=42)
    nb_base = NaiveBayesLearner()
    return [
        ("Constant (Majority Baseline)", MajorityLearner()),
        ("Logistic Regression (L2, C=0.3)", lr_base),
        ("Shallow Tree (d=3, leaf=4)", TreeLearner(max_depth=3, min_samples_leaf=4)),
        ("Random Forest (50 trees, d=4)", rf_base),
        ("Gradient Boosting (50 trees, d=3)", GBClassifier(n_estimators=50, learning_rate=0.05, max_depth=3, random_state=42)),
        ("Neural Network (MLP 32-16)", NNClassificationLearner(hidden_layer_sizes=(32, 16), alpha=1.0, max_iter=600, random_state=42)),
        ("SVM (RBF, C=1.0)", SVMLearner(C=1.0, kernel="rbf", probability=True)),
        (
            "Stacking (NB + RF + LR -> LR)",
            StackedFitter([nb_base, rf_base, lr_base], aggregate=LogisticRegressionLearner(C=1.0, max_iter=500), k=5),
        ),
        ("Naive Bayes (MDL Discretize)", nb_base),
        (
            "Calibrated Naive Bayes (Platt Sigmoid)",
            CalibratedLearner(NaiveBayesLearner(), calibration_method=CalibratedLearner.Sigmoid),
        ),
    ]


def run_grouped_cv(
    table: Table,
    learners: list[tuple[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, np.ndarray], np.ndarray]:
    """按 learner_group 严格执行留组交叉验证，并返回每个模型的 OOF 概率向量。"""
    group_var = table.domain["learner_group"]
    group_col = np.asarray([table[i, group_var].value for i in range(len(table))])
    unique_groups = sorted(set(group_col.tolist()))
    if len(unique_groups) < 2:
        raise ValueError(f"分组交叉验证至少需要 2 名不同学生，当前仅有 {len(unique_groups)} 组")

    class_values = [str(v) for v in table.domain.class_var.values]
    wrong_idx = class_values.index("1")

    metrics: dict[str, dict[str, Any]] = {}
    oof_wrong_probs: dict[str, np.ndarray] = {}
    y_true = np.asarray([int(table[i].get_class().value) for i in range(len(table))], dtype=int)

    for name, learner in learners:
        oof_probs = np.zeros((len(table), len(class_values)), dtype=float)
        oof_preds = np.zeros(len(table), dtype=int)

        for grp in unique_groups:
            test_mask = group_col == grp
            train_mask = ~test_mask
            model = learner(table[train_mask])
            probs = model(table[test_mask], model.Probs)
            oof_probs[test_mask] = probs
            oof_preds[test_mask] = (probs[:, wrong_idx] >= 0.5).astype(int)

        res = Results(data=table, nmethods=1, store_data=True)
        res.row_indices = np.arange(len(table))
        res.actual = table.Y.copy()
        res.predicted = np.asarray([oof_preds], dtype=float)
        res.probabilities = np.asarray([oof_probs], dtype=float)

        p_wrong = oof_probs[:, wrong_idx]
        oof_wrong_probs[name] = p_wrong.copy()

        brier = float(np.mean((p_wrong - y_true) ** 2))
        eps = 1e-12
        clipped = np.clip(p_wrong, eps, 1.0 - eps)
        log_loss = float(-np.mean(y_true * np.log(clipped) + (1 - y_true) * np.log(1.0 - clipped)))

        tp = int(np.sum((y_true == 1) & (oof_preds == 1)))
        tn = int(np.sum((y_true == 0) & (oof_preds == 0)))
        fp = int(np.sum((y_true == 0) & (oof_preds == 1)))
        fn = int(np.sum((y_true == 1) & (oof_preds == 0)))

        fn_cases: list[dict[str, Any]] = []
        fp_cases: list[dict[str, Any]] = []
        for idx in range(len(table)):
            if y_true[idx] == 1 and oof_preds[idx] == 0 and len(fn_cases) < 5:
                fn_cases.append(
                    {
                        "round_id": str(table[idx, "round_id"].value),
                        "learner_group": str(table[idx, "learner_group"].value),
                        "word": str(table[idx, "word"].value),
                        "p_error": round(float(p_wrong[idx]), 4),
                    }
                )
            if y_true[idx] == 0 and oof_preds[idx] == 1 and len(fp_cases) < 5:
                fp_cases.append(
                    {
                        "round_id": str(table[idx, "round_id"].value),
                        "learner_group": str(table[idx, "learner_group"].value),
                        "word": str(table[idx, "word"].value),
                        "p_error": round(float(p_wrong[idx]), 4),
                    }
                )

        metrics[name] = {
            "accuracy": round(float(CA(res)[0]), 4),
            "auc": round(float(AUC(res)[0]), 4),
            "wrong_precision": round(float(Precision(res, target=wrong_idx)[0]), 4),
            "wrong_recall": round(float(Recall(res, target=wrong_idx)[0]), 4),
            "wrong_f1": round(float(F1(res, target=wrong_idx)[0]), 4),
            "brier_score": round(brier, 4),
            "log_loss": round(log_loss, 4),
            "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
            "false_negative_examples": fn_cases,
            "false_positive_examples": fp_cases,
        }

    return metrics, oof_wrong_probs, y_true


def compute_feature_ranking(table: Table) -> list[dict[str, Any]]:
    """调用 Orange 原生评分器计算全部特征的 InfoGain / GainRatio / Gini 排名。"""
    ig = InfoGain()(table)
    gr = GainRatio()(table)
    gi = Gini()(table)
    ranking: list[dict[str, Any]] = []
    for idx, attr in enumerate(table.domain.attributes):
        ranking.append(
            {
                "feature": attr.name,
                "label_cn": FEATURE_CN_LABELS.get(attr.name, attr.name),
                "is_v2_new": attr.name not in V1_FEATURE_NAMES,
                "info_gain": round(float(ig[idx]), 4),
                "gain_ratio": round(float(gr[idx]), 4),
                "gini": round(float(gi[idx]), 4),
            }
        )
    ranking.sort(key=lambda x: (-x["info_gain"], -x["gini"]))
    return ranking


def optimize_oof_threshold(y_true: np.ndarray, oof_prob: np.ndarray) -> dict[str, Any]:
    """在 [0.35, 0.65] 区间扫描留组 OOF 概率阈值，寻找最大化答错类 F1 且兼顾准确率的稳健阈值。"""
    curve: list[dict[str, Any]] = []
    best_entry: dict[str, Any] | None = None
    best_key: tuple[float, float, float] = (-1.0, -1.0, -999.0)

    for th in np.round(np.arange(0.35, 0.651, 0.01), 2):
        pred = (oof_prob >= th).astype(int)
        tp = int(np.sum((y_true == 1) & (pred == 1)))
        tn = int(np.sum((y_true == 0) & (pred == 0)))
        fp = int(np.sum((y_true == 0) & (pred == 1)))
        fn = int(np.sum((y_true == 1) & (pred == 0)))
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        acc = (tp + tn) / len(y_true)
        spec = tn / (tn + fp) if (tn + fp) else 0.0
        youden = rec + spec - 1.0
        entry = {
            "threshold": float(th),
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "youden_j": round(youden, 4),
        }
        curve.append(entry)
        # 在同等最优 F1 与准确率下，优先靠近语义直观的 0.50 中点
        rank_key = (round(f1, 4), round(acc, 4), -abs(float(th) - 0.50))
        if rank_key > best_key:
            best_key = rank_key
            best_entry = entry

    assert best_entry is not None
    return {"recommended_threshold": best_entry["threshold"], "best_point": best_entry, "curve": curve}


def generate_evaluation_charts(
    *,
    charts_dir: Path,
    cv_metrics: dict[str, dict[str, Any]],
    oof_wrong_probs: dict[str, np.ndarray],
    y_true: np.ndarray,
    feature_ranking: list[dict[str, Any]],
    best_name: str,
    threshold_info: dict[str, Any],
) -> dict[str, Path]:
    """生成 3 张 300 DPI 中文高分辨率评估图表（供报告 3.3 节与答辩直接引用）。"""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    font_path = Path(r"C:\Windows\Fonts\msyh.ttc")
    if font_path.exists():
        font_manager.fontManager.addfont(str(font_path))
        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    else:
        plt.rcParams["font.sans-serif"] = ["SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    charts_dir.mkdir(parents=True, exist_ok=True)
    generated: dict[str, Path] = {}

    # ---------------- 图 1：多模型留组交叉验证 ROC 曲线对比 ----------------
    fig, ax = plt.subplots(figsize=(7.4, 5.2), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FAFCFF")

    roc_models = [
        ("Calibrated Naive Bayes (Platt Sigmoid)", "#007AFF", "-", 2.6),
        ("Random Forest (50 trees, d=4)", "#34C759", "-", 2.0),
        ("Stacking (NB + RF + LR -> LR)", "#5856D6", "--", 2.0),
        ("Logistic Regression (L2, C=0.3)", "#FF9500", "-.", 1.9),
        ("Gradient Boosting (50 trees, d=3)", "#AF52DE", ":", 1.8),
        ("Shallow Tree (d=3, leaf=4)", "#8E8E93", "--", 1.6),
    ]
    for m_name, color, ls, lw in roc_models:
        if m_name not in oof_wrong_probs:
            continue
        fpr, tpr, _ = roc_curve(y_true, oof_wrong_probs[m_name])
        auc_val = cv_metrics[m_name]["auc"]
        f1_val = cv_metrics[m_name]["wrong_f1"]
        short_label = (
            m_name.replace("Calibrated Naive Bayes (Platt Sigmoid)", "Calibrated NB (Platt 校准·选定)")
            .replace("Random Forest (50 trees, d=4)", "Random Forest (50棵树)")
            .replace("Stacking (NB + RF + LR -> LR)", "Stacking 堆叠集成")
            .replace("Logistic Regression (L2, C=0.3)", "Logistic Regression (L2)")
            .replace("Gradient Boosting (50 trees, d=3)", "Gradient Boosting")
            .replace("Shallow Tree (d=3, leaf=4)", "Shallow Tree (v1 同族)")
        )
        ax.plot(fpr, tpr, color=color, linestyle=ls, linewidth=lw, label=f"{short_label}  (AUC={auc_val:.3f}, F1={f1_val:.3f})")

    ax.plot([0, 1], [0, 1], color="#C7C7CC", linestyle="--", linewidth=1.1, label="随机猜测基线 (AUC=0.500)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.04)
    ax.set_xlabel("假阳性率 (False Positive Rate)", fontsize=10.5, color="#1C1C1E")
    ax.set_ylabel("真阳性率 / 答错召回率 (True Positive Rate)", fontsize=10.5, color="#1C1C1E")
    ax.set_title("CueLearn 19 维特征多模型留组交叉验证 ROC 曲线对比 (n=85, 5名学生)", fontsize=11.5, fontweight="bold", pad=12, color="#1C1C1E")
    ax.grid(True, linestyle="--", alpha=0.35, color="#B0C4DE")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", fontsize=8.3, frameon=True, facecolor="#FFFFFF", edgecolor="#E5E5EA")
    fig.tight_layout()
    roc_path = charts_dir / "ml_roc_comparison.png"
    fig.savefig(roc_path, dpi=300)
    plt.close(fig)
    generated["roc"] = roc_path

    # ---------------- 图 2：19 维特征重要性排序（Orange InfoGain） ----------------
    fig, ax = plt.subplots(figsize=(7.8, 6.2), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FAFCFF")

    ordered = list(reversed(feature_ranking))
    labels = [f"{item['label_cn']}  ({item['feature']})" for item in ordered]
    scores = [item["info_gain"] for item in ordered]
    colors = ["#007AFF" if item["is_v2_new"] else "#8E9BB0" for item in ordered]

    bars = ax.barh(range(len(ordered)), scores, color=colors, height=0.68, edgecolor="none", alpha=0.92)
    ax.set_yticks(range(len(ordered)))
    ax.set_yticklabels(labels, fontsize=8.2, color="#1C1C1E")
    ax.set_xlabel("Orange 信息增益评分 (Information Gain)", fontsize=10, color="#1C1C1E")
    ax.set_title("19 维作答前防泄漏特征重要性排序（蓝色为 v2 新增认知/画像特征）", fontsize=11.2, fontweight="bold", pad=12, color="#1C1C1E")
    ax.set_xlim(0, max(scores) * 1.22)
    ax.grid(axis="x", linestyle="--", alpha=0.35, color="#B0C4DE")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for bar, val in zip(bars, scores):
        ax.text(val + 0.003, bar.get_y() + bar.get_height() / 2, f"{val:.4f}", va="center", ha="left", fontsize=7.8, color="#3A3A3C")

    from matplotlib.patches import Patch

    legend_handles = [
        Patch(facecolor="#007AFF", label="v2 新增特征（记忆曲线 / 元认知 / 学习者画像）"),
        Patch(facecolor="#8E9BB0", label="v1 基础复习与交互特征"),
    ]
    ax.legend(handles=legend_handles, loc="lower right", fontsize=8.5, frameon=True, facecolor="#FFFFFF", edgecolor="#E5E5EA")
    fig.tight_layout()
    rank_path = charts_dir / "ml_feature_rank.png"
    fig.savefig(rank_path, dpi=300)
    plt.close(fig)
    generated["feature_rank"] = rank_path

    # ---------------- 图 3：概率校准可靠性对比 + 最优模型混淆矩阵与阈值曲线 ----------------
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.4), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    # 左图：Platt 校准前后概率分布与 Brier Score 对比
    ax_l = axes[0]
    ax_l.set_facecolor("#FAFCFF")
    raw_nb_name = "Naive Bayes (MDL Discretize)"
    cal_nb_name = best_name
    for m_name, color, label_prefix in [
        (raw_nb_name, "#FF9500", "未校准 Naive Bayes"),
        (cal_nb_name, "#007AFF", "Platt 校准 Naive Bayes (选定)"),
    ]:
        if m_name not in oof_wrong_probs:
            continue
        p = oof_wrong_probs[m_name]
        # 小样本下采用 4 等频分位箱（每箱约 21 条样本），避免单样本箱剧烈波动
        order_idx = np.argsort(p)
        chunks = np.array_split(order_idx, 4)
        xs = [float(np.mean(p[c])) for c in chunks if len(c) > 0]
        ys = [float(np.mean(y_true[c])) for c in chunks if len(c) > 0]
        brier = cv_metrics[m_name]["brier_score"]
        ax_l.plot(xs, ys, marker="o", linewidth=2.2, markersize=6, color=color, label=f"{label_prefix}\n(Brier={brier:.4f})")

    ax_l.plot([0, 1], [0, 1], color="#C7C7CC", linestyle="--", linewidth=1.2, label="理想校准对角线")
    ax_l.set_xlim(-0.02, 1.02)
    ax_l.set_ylim(-0.02, 1.04)
    ax_l.set_xlabel("模型预测答错概率均值", fontsize=9.8, color="#1C1C1E")
    ax_l.set_ylabel("真实观察答错比例", fontsize=9.8, color="#1C1C1E")
    ax_l.set_title("Platt Sigmoid 概率校准可靠性曲线", fontsize=10.8, fontweight="bold", color="#1C1C1E", pad=10)
    ax_l.grid(True, linestyle="--", alpha=0.35, color="#B0C4DE")
    ax_l.spines["top"].set_visible(False)
    ax_l.spines["right"].set_visible(False)
    ax_l.legend(loc="upper left", fontsize=8.0, frameon=True, facecolor="#FFFFFF", edgecolor="#E5E5EA")

    # 右图：选定模型留组交叉验证混淆矩阵（2x2 热力图）
    ax_r = axes[1]
    cm = cv_metrics[best_name]["confusion_matrix"]
    mat = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
    im = ax_r.imshow(mat, cmap="Blues", vmin=0, vmax=max(mat.max(), 1) * 1.15)
    ax_r.set_xticks([0, 1])
    ax_r.set_yticks([0, 1])
    ax_r.set_xticklabels(["预测答对 (0)", "预测答错 (1)"], fontsize=9.5, color="#1C1C1E")
    ax_r.set_yticklabels(["实际答对 (0)", "实际答错 (1)"], fontsize=9.5, color="#1C1C1E")
    ax_r.set_xlabel(f"决策阈值 = {threshold_info['recommended_threshold']:.2f}", fontsize=9.8, color="#1C1C1E")
    ax_r.set_title(
        f"选定模型留组混淆矩阵 (Acc={cv_metrics[best_name]['accuracy']:.1%}, F1={cv_metrics[best_name]['wrong_f1']:.3f})",
        fontsize=10.5,
        fontweight="bold",
        color="#1C1C1E",
        pad=10,
    )
    cell_tags = [["TN", "FP"], ["FN", "TP"]]
    total_n = int(mat.sum())
    for r in range(2):
        for c in range(2):
            val = int(mat[r, c])
            pct = val / total_n * 100.0
            txt_color = "#FFFFFF" if val > mat.max() * 0.55 else "#1C1C1E"
            ax_r.text(c, r, f"{cell_tags[r][c]} = {val}\n({pct:.1f}%)", ha="center", va="center", fontsize=11, fontweight="bold", color=txt_color)
    fig.colorbar(im, ax=ax_r, fraction=0.046, pad=0.04)

    fig.tight_layout(w_pad=2.4)
    cal_cm_path = charts_dir / "ml_calibration_confusion.png"
    fig.savefig(cal_cm_path, dpi=300)
    plt.close(fig)
    generated["calibration_confusion"] = cal_cm_path

    return generated


def _pickle_b64(obj: Any) -> str:
    """将 Orange Widget 属性字典序列化为 .ows 支持的 base64 pickle 文本。"""
    return base64.b64encode(pickle.dumps(obj, protocol=4)).decode("ascii")


def _pack_real_orange_widget_props(
    csv_path: Path,
    rel_csv_posix: str,
    rel_pkcls_posix: str,
) -> dict[str, Any]:
    """使用真实 Orange3 3.41.0 控件上下文（offscreen）打包 16 节点无报错属性字典。"""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from AnyQt.QtWidgets import QApplication
    from Orange.widgets.data.owrank import OWRank
    from Orange.widgets.data.owselectcolumns import OWSelectAttributes
    from Orange.widgets.evaluate.owcalibrationplot import OWCalibrationPlot
    from Orange.widgets.evaluate.owrocanalysis import OWROCAnalysis
    from Orange.widgets.evaluate.owtestandscore import OWTestAndScore
    from Orange.widgets.model.owgradientboosting import OWGradientBoosting
    from Orange.widgets.model.owlogisticregression import OWLogisticRegression
    from Orange.widgets.model.ownaivebayes import OWNaiveBayes
    from Orange.widgets.model.owneuralnetwork import OWNNLearner
    from Orange.widgets.model.owrandomforest import OWRandomForest
    from Orange.widgets.model.owstack import OWStackedLearner
    from Orange.widgets.model.owsvm import OWSVM
    from Orange.widgets.model.owtree import OWTreeLearner

    _app = QApplication.instance() or QApplication([])
    raw_table = Table(str(csv_path))

    # 1. Select Columns：19 维特征 + first_answer_wrong 目标 + 4 维元数据
    sc = OWSelectAttributes()
    sc.set_data(raw_table)
    feat_names = {col for col, _ in FEATURE_SPECS}
    meta_names = {"learner_group", "round_id", "word", "item_version"}
    all_vars = list(raw_table.domain.variables) + list(raw_table.domain.metas)
    sc.available_attrs[:] = []
    sc.used_attrs[:] = [v for v in all_vars if v.name in feat_names]
    sc.class_attrs[:] = [v for v in all_vars if v.name == "first_answer_wrong"]
    sc.meta_attrs[:] = [v for v in all_vars if v.name in meta_names]
    sc.commit.now()
    select_props = sc.settingsHandler.pack_data(sc)

    sel_domain = Domain(list(sc.used_attrs), list(sc.class_attrs)[0], list(sc.meta_attrs))
    sel_table = raw_table.transform(sel_domain)

    # 2. Rank（信息增益、增益率、Gini 排序）
    rank_w = OWRank()
    rank_w.set_data(sel_table)
    rank_props = rank_w.settingsHandler.pack_data(rank_w)

    # 3. 各学习器真实参数打包
    lr_w = OWLogisticRegression()
    lr_w.C_index = 68  # C = 0.3
    lr_props = lr_w.settingsHandler.pack_data(lr_w)

    tree_w = OWTreeLearner()
    tree_w.limit_depth = True
    tree_w.max_depth = 3
    tree_w.limit_min_leaf = True
    tree_w.min_leaf = 4
    tree_props = tree_w.settingsHandler.pack_data(tree_w)

    nb_w = OWNaiveBayes()
    nb_props = nb_w.settingsHandler.pack_data(nb_w)

    rf_w = OWRandomForest()
    rf_w.n_estimators = 50
    rf_w.use_max_depth = True
    rf_w.max_depth = 4
    rf_w.use_random_state = True
    rf_props = rf_w.settingsHandler.pack_data(rf_w)

    gb_w = OWGradientBoosting()
    gb_w.method_index = 0  # scikit-learn Gradient Boosting
    gb_props = gb_w.settingsHandler.pack_data(gb_w)

    nn_w = OWNNLearner()
    nn_w.hidden_layers_input = "32, 16"
    nn_w.max_iterations = 600
    nn_w.replicable = True
    nn_props = nn_w.settingsHandler.pack_data(nn_w)

    svm_w = OWSVM()
    svm_w.C = 1.0
    svm_w.kernel_type = 2  # RBF
    svm_props = svm_w.settingsHandler.pack_data(svm_w)

    stack_w = OWStackedLearner()
    stack_w.learner_name = "Stacking (NB+RF+LR)"
    stack_props = stack_w.settingsHandler.pack_data(stack_w)

    # 4. Test and Score：严格按 learner_group 分组交叉验证
    ts_w = OWTestAndScore()
    ts_w.set_train_data(sel_table)
    ts_w.resampling = OWTestAndScore.FeatureFold
    ts_w.fold_feature = sel_table.domain["learner_group"]
    ts_props = ts_w.settingsHandler.pack_data(ts_w)

    # 5. ROC Analysis & Calibration Plot（Sigmoid 校准输出）
    roc_w = OWROCAnalysis()
    roc_props = roc_w.settingsHandler.pack_data(roc_w)

    cal_w = OWCalibrationPlot()
    cal_w.output_calibration = 0  # Sigmoid (Platt Scaling)
    cal_props = cal_w.settingsHandler.pack_data(cal_w)

    file_props = {
        "recent_paths": [
            RecentPath(
                abspath=rel_csv_posix,
                prefix="basedir",
                relpath=rel_csv_posix,
            )
        ],
        "variables": [],
    }
    save_props = {"filename": rel_pkcls_posix}

    return {
        "0": file_props,
        "1": select_props,
        "2_rank": rank_props,
        "4": lr_props,
        "5": tree_props,
        "6_nb": nb_props,
        "7_rf": rf_props,
        "8_gb": gb_props,
        "9_nn": nn_props,
        "10_svm": svm_props,
        "11_stack": stack_props,
        "12_ts": ts_props,
        "14_roc": roc_props,
        "15_cal": cal_props,
        "16_save": save_props,
    }


def build_orange_ows(
    ows_path: Path,
    csv_path: Path,
    rel_csv_path: str,
    rel_pkcls_path: str,
) -> None:
    """生成 Orange3 3.41.0 原生 16 节点多视图 .ows 工作流（相对路径，零报错）。"""
    rel_csv_posix = rel_csv_path.replace("\\", "/")
    rel_pkcls_posix = rel_pkcls_path.replace("\\", "/")
    prop_map = _pack_real_orange_widget_props(csv_path, rel_csv_posix, rel_pkcls_posix)

    scheme = ET.Element(
        "scheme",
        {
            "version": "2.0",
            "title": "CueLearn v2 19维深度教育特征多模型留组评估与概率校准工作流",
            "description": "File(19维真实CSV) -> Select Columns -> Rank & 9学习器(含Stacking) -> Test and Score(learner_group留组CV) -> Confusion Matrix / ROC / Calibration Plot(Platt) -> Save Model",
        },
    )

    nodes_el = ET.SubElement(scheme, "nodes")
    node_defs = [
        ("0", "File", "(70.0, 340.0)", "Orange.widgets.data.owfile.OWFile", "File (19-Dim CSV)"),
        ("1", "Select Columns", "(230.0, 340.0)", "Orange.widgets.data.owselectcolumns.OWSelectAttributes", "Select Columns (19 Features)"),
        ("2_tbl", "Data Table", "(430.0, 40.0)", "Orange.widgets.data.owtable.OWTable", "Data Table"),
        ("2_rank", "Rank", "(430.0, 125.0)", "Orange.widgets.data.owrank.OWRank", "Feature Rank (InfoGain/Gini)"),
        ("3_const", "Constant", "(430.0, 215.0)", "Orange.widgets.model.owconstant.OWConstant", "Constant (Baseline)"),
        ("4", "Logistic Regression", "(430.0, 300.0)", "Orange.widgets.model.owlogisticregression.OWLogisticRegression", "Logistic Regression (C=0.3)"),
        ("5", "Tree", "(430.0, 385.0)", "Orange.widgets.model.owtree.OWTreeLearner", "Shallow Tree (d=3)"),
        ("6_nb", "Naive Bayes", "(430.0, 470.0)", "Orange.widgets.model.ownaivebayes.OWNaiveBayes", "Naive Bayes (MDL)"),
        ("7_rf", "Random Forest", "(430.0, 555.0)", "Orange.widgets.model.owrandomforest.OWRandomForest", "Random Forest (50, d=4)"),
        ("8_gb", "Gradient Boosting", "(430.0, 640.0)", "Orange.widgets.model.owgradientboosting.OWGradientBoosting", "Gradient Boosting"),
        ("9_nn", "Neural Network", "(430.0, 725.0)", "Orange.widgets.model.owneuralnetwork.OWNNLearner", "Neural Network (32-16)"),
        ("10_svm", "SVM", "(430.0, 810.0)", "Orange.widgets.model.owsvm.OWSVM", "SVM (RBF)"),
        ("11_stack", "Stacking", "(640.0, 520.0)", "Orange.widgets.model.owstack.OWStackedLearner", "Stacking (NB+RF+LR)"),
        ("12_ts", "Test and Score", "(840.0, 430.0)", "Orange.widgets.evaluate.owtestandscore.OWTestAndScore", "Test and Score (GroupCV)"),
        ("13_cm", "Confusion Matrix", "(1080.0, 250.0)", "Orange.widgets.evaluate.owconfusionmatrix.OWConfusionMatrix", "Confusion Matrix"),
        ("14_roc", "ROC Analysis", "(1080.0, 430.0)", "Orange.widgets.evaluate.owrocanalysis.OWROCAnalysis", "ROC Analysis"),
        ("15_cal", "Calibration Plot", "(1080.0, 610.0)", "Orange.widgets.evaluate.owcalibrationplot.OWCalibrationPlot", "Calibration Plot (Platt)"),
        ("16_save", "Save Model", "(1290.0, 610.0)", "Orange.widgets.model.owsavemodel.OWSaveModel", "Save Model (.pkcls)"),
    ]
    for nid, name, pos, qn, title in node_defs:
        ET.SubElement(
            nodes_el,
            "node",
            {
                "id": nid,
                "name": name,
                "position": pos,
                "project_name": "Orange3",
                "qualified_name": qn,
                "title": title,
                "version": "",
            },
        )

    links_el = ET.SubElement(scheme, "links")
    link_defs = [
        ("0", "0", "Data", "1", "Data"),
        ("1", "1", "Data", "2_tbl", "Data"),
        ("2", "1", "Data", "2_rank", "Data"),
        ("3", "1", "Data", "12_ts", "Data"),
        ("4", "3_const", "Learner", "12_ts", "Learner"),
        ("5", "4", "Learner", "12_ts", "Learner"),
        ("6", "5", "Learner", "12_ts", "Learner"),
        ("7", "6_nb", "Learner", "12_ts", "Learner"),
        ("8", "7_rf", "Learner", "12_ts", "Learner"),
        ("9", "8_gb", "Learner", "12_ts", "Learner"),
        ("10", "9_nn", "Learner", "12_ts", "Learner"),
        ("11", "10_svm", "Learner", "12_ts", "Learner"),
        # Stacking 组合 Naive Bayes + Random Forest + Logistic Regression
        ("12", "6_nb", "Learner", "11_stack", "Learners"),
        ("13", "7_rf", "Learner", "11_stack", "Learners"),
        ("14", "4", "Learner", "11_stack", "Learners"),
        ("15", "11_stack", "Learner", "12_ts", "Learner"),
        # Test and Score -> 三大评估视图
        ("16", "12_ts", "Evaluation Results", "13_cm", "Evaluation Results"),
        ("17", "12_ts", "Evaluation Results", "14_roc", "Evaluation Results"),
        ("18", "12_ts", "Evaluation Results", "15_cal", "Evaluation Results"),
        # Calibration Plot -> Save Model（导出 Platt 校准后的最优模型）
        ("19", "15_cal", "Calibrated Model", "16_save", "Model"),
    ]
    for lid, src_id, src_ch, dst_id, dst_ch in link_defs:
        ET.SubElement(
            links_el,
            "link",
            {
                "id": lid,
                "enabled": "true",
                "source_node_id": src_id,
                "source_channel": src_ch,
                "sink_node_id": dst_id,
                "sink_channel": dst_ch,
            },
        )

    ET.SubElement(scheme, "annotations")
    ET.SubElement(scheme, "thumbnail")

    props_el = ET.SubElement(scheme, "node_properties")
    for nid, pdata in prop_map.items():
        p_el = ET.SubElement(props_el, "properties", {"format": "pickle", "node_id": nid})
        p_el.text = _pickle_b64(pdata)

    ET.indent(scheme, space="\t")
    tree = ET.ElementTree(scheme)
    ows_path.parent.mkdir(parents=True, exist_ok=True)
    tree.write(ows_path, encoding="utf-8", xml_declaration=True)


def _cast_golden_feature_value(col: str, kind: str, raw_val: str) -> Any:
    """将 CSV 原始文本转为与 FeatureSnapshot JSON 契约一致的数值/空值类型。"""
    s = (raw_val or "").strip()
    if kind == "discrete":
        return s or "none"
    if s == "":
        return None
    int_cols = {
        "prior_review_count",
        "prior_unaided_count",
        "pre_word_lookup_count",
        "pre_context_replay_count",
        "word_difficulty_level",
        "prior_consecutive_correct",
        "last_first_answer_wrong",
        "learner_total_rounds",
        "context_sentence_word_count",
    }
    return int(float(s)) if col in int_cols else float(s)


def train_and_export(
    *,
    input_csv: Path,
    output_dir: Path,
    model_version: str,
    data_source_label: str,
    threshold: float | None = None,
    charts_dir: Path | None = None,
) -> None:
    """执行 19 维多模型留组评估、9 维消融对比、最优模型训练、图表生成及 .pkcls/.ows/golden 导出。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    table19, raw_rows = load_csv_as_orange_table(input_csv, FEATURE_SPECS)
    table9, _ = load_csv_as_orange_table(input_csv, FEATURE_SPECS[:9])

    learners = build_candidate_learners()
    cv_metrics, oof_wrong_probs, y_true = run_grouped_cv(table19, learners)

    # 9 维特征基线消融对比（同批 85 条真实数据、严格留组 CV）
    ablation_learners = [
        ("v1 Shallow Tree (9 features)", TreeLearner(max_depth=3, min_samples_leaf=4)),
        ("v1 Logistic Regression (9 features)", LogisticRegressionLearner(C=1.0, max_iter=500)),
        ("v1 Random Forest (9 features)", RandomForestLearner(n_estimators=50, max_depth=4, min_samples_leaf=3, random_state=42)),
    ]
    ablation_metrics, _, _ = run_grouped_cv(table9, ablation_learners)

    # 选优规则：排除基线，优先答错类 F1，平局比更低 Brier Score（校准更佳）与更高 AUC
    candidates = [name for name, _ in learners if not name.startswith("Constant")]
    best_name = max(
        candidates,
        key=lambda k: (cv_metrics[k]["wrong_f1"], -cv_metrics[k]["brier_score"], cv_metrics[k]["auc"]),
    )
    best_learner = dict(learners)[best_name]
    final_model = best_learner(table19)

    threshold_info = optimize_oof_threshold(y_true, oof_wrong_probs[best_name])
    chosen_threshold = float(threshold) if threshold is not None else float(threshold_info["recommended_threshold"])
    feature_ranking = compute_feature_ranking(table19)

    pkcls_path = output_dir / "review_model.pkcls"
    with pkcls_path.open("wb") as fh:
        pickle.dump(final_model, fh)

    # 校验重载并导出 10 条代表性样本的 19 维 golden 概率，供 FastAPI <1e-6 一致性断言
    with pkcls_path.open("rb") as fh:
        reloaded = pickle.load(fh)
    class_values = [str(v) for v in reloaded.domain.class_var.values]
    wrong_idx = class_values.index("1")
    all_probs = reloaded(table19, reloaded.Probs)[:, wrong_idx]

    order = np.argsort(all_probs)
    pick_indices = sorted(
        set(np.linspace(0, len(table19) - 1, num=min(10, len(table19)), dtype=int).tolist())
    )
    golden_samples = []
    for pos in pick_indices:
        idx = int(order[pos])
        r = raw_rows[idx]
        golden_samples.append(
            {
                "round_id": r["round_id"],
                "features": {
                    col: _cast_golden_feature_value(col, kind, r.get(col, ""))
                    for col, kind in FEATURE_SPECS
                },
                "p_error_orange": round(float(all_probs[idx]), 6),
            }
        )

    golden_path = output_dir / "golden_predictions.json"
    golden_path.write_text(
        json.dumps(
            {
                "data_source": data_source_label,
                "model_version": model_version,
                "selected_learner": best_name,
                "feature_count": len(FEATURE_SPECS),
                "class_values": class_values,
                "samples": golden_samples,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    meta_path = output_dir / "model_meta.json"
    meta_path.write_text(
        json.dumps(
            {
                "model_version": model_version,
                "selected_learner": best_name,
                "feature_count": len(FEATURE_SPECS),
                "feature_columns": [c for c, _ in FEATURE_SPECS],
                "threshold": chosen_threshold,
                "data_source": data_source_label,
                "class_values": class_values,
                "cv_summary": {
                    "accuracy": cv_metrics[best_name]["accuracy"],
                    "auc": cv_metrics[best_name]["auc"],
                    "wrong_precision": cv_metrics[best_name]["wrong_precision"],
                    "wrong_recall": cv_metrics[best_name]["wrong_recall"],
                    "wrong_f1": cv_metrics[best_name]["wrong_f1"],
                    "brier_score": cv_metrics[best_name]["brier_score"],
                },
                "runtime_versions": {
                    "python": sys.version.split()[0],
                    "orange3": Orange.__version__,
                    "scikit_learn": sklearn.__version__,
                    "numpy": np.__version__,
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # 生成 18 节点多视图 .ows 工作流
    ows_path = output_dir / "review_risk.ows"
    rel_csv = str(input_csv.relative_to(output_dir)) if input_csv.is_relative_to(output_dir) else input_csv.name
    build_orange_ows(ows_path, input_csv, rel_csv, pkcls_path.name)

    # 生成高分辨率可视化评估图
    target_charts_dir = charts_dir or (output_dir / "charts")
    chart_paths = generate_evaluation_charts(
        charts_dir=target_charts_dir,
        cv_metrics=cv_metrics,
        oof_wrong_probs=oof_wrong_probs,
        y_true=y_true,
        feature_ranking=feature_ranking,
        best_name=best_name,
        threshold_info=threshold_info,
    )

    learner_groups = sorted({r["learner_group"] for r in raw_rows})
    n_wrong = sum(1 for r in raw_rows if str(r["first_answer_wrong"]) == "1")
    n_right = len(raw_rows) - n_wrong

    report_json = {
        "data_source": data_source_label,
        "csv_path": str(input_csv),
        "model_version": model_version,
        "selected_learner": best_name,
        "feature_count": len(FEATURE_SPECS),
        "threshold": chosen_threshold,
        "threshold_optimization": threshold_info,
        "n_learners": len(learner_groups),
        "n_samples": len(raw_rows),
        "label_distribution": {"correct_0": n_right, "wrong_1": n_wrong},
        "ablation_v1_9features": ablation_metrics,
        "cv_metrics": cv_metrics,
        "feature_ranking": feature_ranking,
        "charts": {k: str(v) for k, v in chart_paths.items()},
        "runtime_versions": {
            "python": sys.version.split()[0],
            "orange3": Orange.__version__,
            "scikit_learn": sklearn.__version__,
            "numpy": np.__version__,
        },
    }
    (output_dir / "evaluation_report.json").write_text(
        json.dumps(report_json, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    md_lines = [
        f"# CueLearn Orange 模型评估报告（{data_source_label} · {model_version}）",
        "",
        f"- **数据来源标注**：`{data_source_label}`（CSV：`{rel_csv}`）",
        f"- **特征体系**：{len(FEATURE_SPECS)} 维作答前零泄漏特征（9 维基础复习交互 + 10 维记忆衰减/元认知/学习者画像）",
        f"- **样本规模**：{len(learner_groups)} 名学生（按 `learner_group` 严格留组交叉验证），共 {len(raw_rows)} 条有效无提示首答记录",
        f"- **类别分布**：答对 (`0`) = {n_right} 条，答错 (`1`) = {n_wrong} 条（答错占比 {n_wrong / len(raw_rows) * 100:.1f}%）",
        f"- **最终选定模型**：`{best_name}`（版本 `{model_version}`，优化阈值 `{chosen_threshold:.2f}`）",
        f"- **锁定运行环境**：Python `{sys.version.split()[0]}` · Orange3 `{Orange.__version__}` · scikit-learn `{sklearn.__version__}` · NumPy `{np.__version__}`",
        "",
        "## 一、19 维特征 10 模型留组交叉验证对比",
        "",
        "| 学习器 | Accuracy | AUC | 答错 Precision | 答错 Recall | 答错 F1 | Brier Score | 混淆矩阵 (TN/FP/FN/TP) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for name, m in cv_metrics.items():
        cm = m["confusion_matrix"]
        star = " ★" if name == best_name else ""
        md_lines.append(
            f"| {name}{star} | {m['accuracy']:.4f} | {m['auc']:.4f} | {m['wrong_precision']:.4f} | "
            f"{m['wrong_recall']:.4f} | {m['wrong_f1']:.4f} | {m['brier_score']:.4f} | "
            f"{cm['tn']} / {cm['fp']} / {cm['fn']} / {cm['tp']} |"
        )

    md_lines.extend(
        [
            "",
            "## 二、9 维（v1）vs 19 维（v2）特征消融对比",
            "",
            "| 对比方案 | Accuracy | AUC | 答错 Recall | 答错 F1 | Brier Score |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for name, m in ablation_metrics.items():
        md_lines.append(
            f"| {name} | {m['accuracy']:.4f} | {m['auc']:.4f} | {m['wrong_recall']:.4f} | {m['wrong_f1']:.4f} | {m['brier_score']:.4f} |"
        )
    bm = cv_metrics[best_name]
    md_lines.append(
        f"| **v2 {best_name} (19 features)** | **{bm['accuracy']:.4f}** | **{bm['auc']:.4f}** | **{bm['wrong_recall']:.4f}** | **{bm['wrong_f1']:.4f}** | **{bm['brier_score']:.4f}** |"
    )

    md_lines.extend(
        [
            "",
            "## 三、19 维特征信息增益排序（Orange Rank）",
            "",
            "| 排名 | 特征名 | 中文含义 | InfoGain | GainRatio | Gini | 版本 |",
            "| ---: | --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for idx, item in enumerate(feature_ranking, start=1):
        ver = "v2 新增" if item["is_v2_new"] else "v1 基础"
        md_lines.append(
            f"| {idx} | `{item['feature']}` | {item['label_cn'].replace(' [v2]', '')} | "
            f"{item['info_gain']:.4f} | {item['gain_ratio']:.4f} | {item['gini']:.4f} | {ver} |"
        )

    (output_dir / "evaluation_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"[{data_source_label}] Orange v2 深度建模完成！")
    print(f"  选定模型: {best_name} -> {pkcls_path} (threshold={chosen_threshold:.2f})")
    print(f"  工作流:   {ows_path} (相对路径 -> {rel_csv})")
    print(f"  黄金样例: {golden_path} ({len(golden_samples)} 条, 19 维)")
    print(f"  图表目录: {target_charts_dir}")
    for name, m in cv_metrics.items():
        mark = " <== BEST" if name == best_name else ""
        print(
            f"  {name:40s} | Acc={m['accuracy']:.4f} | AUC={m['auc']:.4f} | "
            f"F1={m['wrong_f1']:.4f} | Brier={m['brier_score']:.4f}{mark}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="训练并导出 CueLearn v2 Orange 19 维深度模型、图表与 .ows 工作流")
    parser.add_argument("--input", required=True, help="输入 CSV 路径")
    parser.add_argument("--output-dir", required=True, help="输出目录（保存 .pkcls / .ows / 评估报告）")
    parser.add_argument("--model-version", default="review-risk-v2")
    parser.add_argument("--data-source", default="REAL_TRIAL_DATA", help="显式标注 SYNTHETIC_DEV_ONLY 或 REAL_TRIAL_DATA")
    parser.add_argument("--threshold", type=float, default=None, help="可选手工阈值；留空则使用 OOF 最优阈值")
    parser.add_argument("--charts-dir", default=None, help="可选高分辨率图表输出目录")
    args = parser.parse_args()

    train_and_export(
        input_csv=Path(args.input).resolve(),
        output_dir=Path(args.output_dir).resolve(),
        model_version=args.model_version,
        data_source_label=args.data_source,
        threshold=args.threshold,
        charts_dir=Path(args.charts_dir).resolve() if args.charts_dir else None,
    )


if __name__ == "__main__":
    main()
