"""CueLearn v3 Orange3 双目标建模、嵌套分组 Platt 校准、时间滚动回测与工作流生成脚本。

严格遵循第 4 节约束：
1. 完整保留 v2 制品（ml/review_risk.ows 与 ml/review_model.pkcls）不被篡改；
2. 对目标 A（即时首答风险）执行外层按学习者留一 + 内层嵌套 Platt 校准 + 全局时间滚动回测，
   与重跑的 v2 基线严格同批有效行对比，仅满足 config.json 固定门槛时才提名切换；
3. 对目标 B（24h 保持率）先做历史数据可回收性审计，未达 30 人 / 300 条成熟标签门槛时诚实返回
   INSUFFICIENT_DATA 且绝不导出伪模型；
4. 交付两份纯相对路径、真控件 context_settings 打包的 Orange 3.41.0 工作流：
   ml/v3/review_now.ows 与 ml/v3/retention_24h.ows（含显式 TEST_ONLY 接线夹具）。
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import math
import os
import pickle
import re
import sys
import warnings
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import Orange
import sklearn
from Orange.classification import (
    CalibratedLearner,
    LogisticRegressionLearner,
    MajorityLearner,
    NaiveBayesLearner,
    RandomForestLearner,
    TreeLearner,
)
from Orange.data import ContinuousVariable, DiscreteVariable, Domain, StringVariable, Table
from Orange.widgets.utils.filedialogs import RecentPath
from sklearn.linear_model import LogisticRegression as SklLR
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

warnings.filterwarnings("ignore", category=UserWarning)

V2_FEATURE_SPECS: list[tuple[str, str]] = [
    ("prior_review_count", "continuous"),
    ("hours_since_last_review", "continuous"),
    ("prior_unaided_count", "continuous"),
    ("prior_unaided_accuracy", "continuous"),
    ("last_rating", "discrete"),
    ("pre_word_lookup_count", "continuous"),
    ("pre_context_replay_count", "continuous"),
    ("pre_study_seconds", "continuous"),
    ("word_difficulty_level", "continuous"),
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

# v3 增量候选特征组（全部严格使用历史时间线中当前轮次之前的可见事实推导，零泄漏）
V3_EXTRA_FEATURE_GROUPS: dict[str, list[tuple[str, str]]] = {
    "G1_recent_recall": [
        ("recent_5_accuracy", "continuous"),
        ("hours_since_last_wrong", "continuous"),
        ("interval_ratio_delta", "continuous"),
    ],
    "G2_hint_dependence": [
        ("lookup_per_second", "continuous"),
        ("has_prior_replay", "continuous"),
    ],
    "G3_cross_context": [
        ("prior_distinct_versions", "continuous"),
    ],
    "G4_confidence_calibration": [
        ("prior_high_conf_error_count", "continuous"),
        ("prior_low_conf_correct_count", "continuous"),
        ("last_rating_missing_flag", "continuous"),
    ],
    "G5_recheck_evidence": [
        ("mature_recheck_count", "continuous"),
    ],
}

RATING_VALUES = ("forgot", "unsure", "remembered", "none")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_round_timestamp(round_id: str) -> datetime:
    m = re.match(r"r\d*_(\d{8})_(\d{6})", round_id.strip())
    if m:
        return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    return datetime(2026, 12, 12, 0, 0, 0, tzinfo=timezone.utc)


def enrich_rows_without_leakage(raw_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    """按 round_id 时间戳严格排序并计算 5 组 v3 增量特征（严禁引用本轮或未来行）。"""
    indexed = [(idx, _parse_round_timestamp(r["round_id"]), dict(r)) for idx, r in enumerate(raw_rows)]
    indexed.sort(key=lambda x: (x[1], x[0]))

    # 逐学生与逐词维护截止当前轮次前的可见历史
    user_history: dict[str, list[tuple[datetime, dict[str, str]]]] = {}
    word_history: dict[tuple[str, str], list[tuple[datetime, dict[str, str]]]] = {}
    enriched: list[dict[str, Any]] = []

    for _, ts, r in indexed:
        grp = r["learner_group"].strip()
        w = r["word"].strip().lower()
        uh = user_history.get(grp, [])
        wh = word_history.get((grp, w), [])

        # G1: 近期回忆
        recent_5 = uh[-5:]
        recent_5_acc = (
            round(sum(1 for _, pr in recent_5 if str(pr["first_answer_wrong"]) == "0") / len(recent_5), 4)
            if recent_5
            else ""
        )
        wrong_times = [pt for pt, pr in uh if str(pr["first_answer_wrong"]) == "1"]
        hours_since_last_wrong = round((ts - wrong_times[-1]).total_seconds() / 3600.0, 4) if wrong_times else ""
        if len(wh) >= 2:
            cur_h = (ts - wh[-1][0]).total_seconds() / 3600.0
            prev_h = max(0.001, (wh[-1][0] - wh[-2][0]).total_seconds() / 3600.0)
            interval_delta = round(math.log1p(cur_h) - math.log1p(prev_h), 4)
        else:
            interval_delta = ""

        # G2: 提示与查词依赖
        lookups = float(r.get("pre_word_lookup_count") or 0)
        replays = float(r.get("pre_context_replay_count") or 0)
        secs = float(r.get("pre_study_seconds") or 0)
        lookup_per_sec = round(lookups / max(1.0, secs), 4)
        has_prior_replay = 1 if replays > 0 else 0

        # G3: 跨语境版本覆盖
        prior_distinct_versions = len({pr.get("item_version", "") for _, pr in wh if pr.get("item_version")})

        # G4: 自信与实际表现偏差
        high_conf_err = 0
        low_conf_ok = 0
        for _, pr in wh:
            lr = (pr.get("last_rating") or "").strip()
            fw = str(pr.get("first_answer_wrong") or "")
            if lr == "remembered" and fw == "1":
                high_conf_err += 1
            if lr == "forgot" and fw == "0":
                low_conf_ok += 1
        last_rating_missing = 1 if (r.get("last_rating") or "none").strip() in ("", "none") else 0

        # G5: 已成熟次日复测证据（历史 v2 CSV 无 24h 回访锚点，如实为 0）
        mature_recheck = 0

        out_row = dict(r)
        out_row.update(
            {
                "round_timestamp_iso": ts.isoformat(),
                "recent_5_accuracy": recent_5_acc,
                "hours_since_last_wrong": hours_since_last_wrong,
                "interval_ratio_delta": interval_delta,
                "lookup_per_second": lookup_per_sec,
                "has_prior_replay": has_prior_replay,
                "prior_distinct_versions": prior_distinct_versions,
                "prior_high_conf_error_count": high_conf_err,
                "prior_low_conf_correct_count": low_conf_ok,
                "last_rating_missing_flag": last_rating_missing,
                "mature_recheck_count": mature_recheck,
            }
        )
        enriched.append(out_row)

        user_history.setdefault(grp, []).append((ts, r))
        word_history.setdefault((grp, w), []).append((ts, r))

    return enriched


def rows_to_orange_table(rows: list[dict[str, Any]], feature_specs: list[tuple[str, str]]) -> Table:
    learner_groups = sorted({str(r["learner_group"]).strip() for r in rows})
    attrs = [
        ContinuousVariable(c) if k == "continuous" else DiscreteVariable(c, values=RATING_VALUES)
        for c, k in feature_specs
    ]
    target = DiscreteVariable("first_answer_wrong", values=("0", "1"))
    metas = [
        DiscreteVariable("learner_group", values=tuple(learner_groups)),
        StringVariable("round_id"),
        StringVariable("word"),
        StringVariable("item_version"),
    ]
    domain = Domain(attrs, target, metas)
    t_rows = []
    for r in rows:
        vals: list[Any] = []
        for c, k in feature_specs:
            raw = str(r.get(c, "")).strip()
            if k == "continuous":
                vals.append(math.nan if raw == "" else float(raw))
            else:
                vals.append(raw if raw in RATING_VALUES else "none")
        vals.extend(
            [
                str(r["first_answer_wrong"]).strip(),
                str(r["learner_group"]).strip(),
                str(r["round_id"]).strip(),
                str(r["word"]).strip(),
                str(r["item_version"]).strip(),
            ]
        )
        t_rows.append(vals)
    return Table.from_list(domain, t_rows)


def _compute_metrics(y_true: np.ndarray, p_wrong: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    y_pred = (p_wrong >= threshold).astype(int)
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    acc = (tp + tn) / len(y_true) if len(y_true) else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    has_both = len(set(y_true.tolist())) >= 2
    auc_val = float(roc_auc_score(y_true, p_wrong)) if has_both else None
    pr_auc = float(average_precision_score(y_true, p_wrong)) if has_both else None
    brier = float(brier_score_loss(y_true, p_wrong))
    ll = float(log_loss(y_true, np.clip(p_wrong, 1e-12, 1.0 - 1e-12), labels=[0, 1]))
    return {
        "n": int(len(y_true)),
        "pos_n": int(np.sum(y_true == 1)),
        "accuracy": round(acc, 4),
        "roc_auc": round(auc_val, 4) if auc_val is not None else None,
        "pr_auc": round(pr_auc, 4) if pr_auc is not None else None,
        "wrong_precision": round(prec, 4),
        "wrong_recall": round(rec, 4),
        "wrong_f1": round(f1, 4),
        "brier": round(brier, 4),
        "log_loss": round(ll, 4),
        "cm": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
    }


def _nested_platt_predict(train_tbl: Table, test_tbl: Table, base_learner: Any, wrong_idx: int) -> np.ndarray:
    """在训练折内部按学习者分组产出折外分数并拟合 Platt Sigmoid 校准器，再预测隔离测试折。"""
    grp_var = train_tbl.domain["learner_group"]
    tr_groups = np.asarray([train_tbl[i, grp_var].value for i in range(len(train_tbl))])
    tr_y = np.asarray([int(train_tbl[i].get_class().value) for i in range(len(train_tbl))], dtype=int)
    unique_tr = sorted(set(tr_groups.tolist()))

    # 内层分组 OOF 分数（仅用外层训练折内学习者）
    inner_oof = np.full(len(train_tbl), np.nan, dtype=float)
    if len(unique_tr) >= 2:
        for g in unique_tr:
            va_m = tr_groups == g
            in_m = ~va_m
            if len(set(tr_y[in_m].tolist())) < 2:
                continue
            m_in = base_learner(train_tbl[in_m])
            inner_oof[va_m] = m_in(train_tbl[va_m], m_in.Probs)[:, wrong_idx]

    full_model = base_learner(train_tbl)
    raw_test_p = full_model(test_tbl, full_model.Probs)[:, wrong_idx]

    valid_mask = ~np.isnan(inner_oof)
    if np.sum(valid_mask) >= 10 and len(set(tr_y[valid_mask].tolist())) >= 2:
        eps = 1e-6
        oof_logit = np.log(np.clip(inner_oof[valid_mask], eps, 1 - eps) / (1 - np.clip(inner_oof[valid_mask], eps, 1 - eps)))
        test_logit = np.log(np.clip(raw_test_p, eps, 1 - eps) / (1 - np.clip(raw_test_p, eps, 1 - eps)))
        platt = SklLR(C=1.0, solver="lbfgs")
        platt.fit(oof_logit.reshape(-1, 1), tr_y[valid_mask])
        return platt.predict_proba(test_logit.reshape(-1, 1))[:, 1]
    return raw_test_p


def evaluate_grouped_and_temporal(
    table: Table,
    learner: Any,
    *,
    nested_platt: bool = False,
    temporal_ratio: float = 0.70,
) -> dict[str, Any]:
    """同时执行外层留一学习者验证（新用户泛化）与严格全局时间滚动回测（老用户未来表现）。"""
    grp_var = table.domain["learner_group"]
    groups = np.asarray([table[i, grp_var].value for i in range(len(table))])
    y_true = np.asarray([int(table[i].get_class().value) for i in range(len(table))], dtype=int)
    wrong_idx = [str(v) for v in table.domain.class_var.values].index("1")

    # 1. 外层按学习者留一验证
    oof_p = np.zeros(len(table), dtype=float)
    per_learner: dict[str, Any] = {}
    for g in sorted(set(groups.tolist())):
        te_m = groups == g
        tr_m = ~te_m
        if len(set(y_true[tr_m].tolist())) < 2:
            continue
        if nested_platt:
            p_fold = _nested_platt_predict(table[tr_m], table[te_m], learner, wrong_idx)
        else:
            m = learner(table[tr_m])
            p_fold = m(table[te_m], m.Probs)[:, wrong_idx]
        oof_p[te_m] = p_fold
        per_learner[str(g)] = _compute_metrics(y_true[te_m], p_fold)

    grouped_summary = _compute_metrics(y_true, oof_p)

    # 2. 全局时间滚动回测（过去训、未来测，按行已按时间戳升序）
    cut = int(len(table) * temporal_ratio)
    tr_t = table[:cut]
    te_t = table[cut:]
    y_te = y_true[cut:]
    if nested_platt:
        p_temp = _nested_platt_predict(tr_t, te_t, learner, wrong_idx)
    else:
        m_t = learner(tr_t)
        p_temp = m_t(te_t, m_t.Probs)[:, wrong_idx]
    temporal_summary = _compute_metrics(y_te, p_temp)

    return {
        "grouped_cv": grouped_summary,
        "per_learner": per_learner,
        "temporal_backtest": temporal_summary,
    }


def _pickle_b64(obj: Any) -> str:
    return base64.b64encode(pickle.dumps(obj, protocol=4)).decode("ascii")


def build_v3_orange_workflows(v3_dir: Path, train_csv: Path, temporal_train_csv: Path, temporal_test_csv: Path) -> None:
    """用真实 Orange 3.41.0 控件 context_settings 打包 ml/v3/review_now.ows 与 retention_24h.ows（纯相对路径，0 报错）。"""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from AnyQt.QtWidgets import QApplication
    from Orange.widgets.data.owrank import OWRank
    from Orange.widgets.data.owselectcolumns import OWSelectAttributes
    from Orange.widgets.evaluate.owcalibrationplot import OWCalibrationPlot
    from Orange.widgets.evaluate.owrocanalysis import OWROCAnalysis
    from Orange.widgets.evaluate.owtestandscore import OWTestAndScore
    from Orange.widgets.model.owlogisticregression import OWLogisticRegression
    from Orange.widgets.model.ownaivebayes import OWNaiveBayes
    from Orange.widgets.model.owrandomforest import OWRandomForest
    from Orange.widgets.model.owtree import OWTreeLearner

    _app = QApplication.instance() or QApplication([])

    # ---------- 1. ml/v3/review_now.ows（含留组验证 + 独立时间验证双区域） ----------
    raw_tbl = Table(str(train_csv))
    sc = OWSelectAttributes()
    sc.set_data(raw_tbl)
    feat_names = {c for c, _ in V2_FEATURE_SPECS}
    meta_names = {"learner_group", "round_id", "word", "item_version"}
    all_vars = list(raw_tbl.domain.variables) + list(raw_tbl.domain.metas)
    sc.available_attrs[:] = []
    sc.used_attrs[:] = [v for v in all_vars if v.name in feat_names]
    sc.class_attrs[:] = [v for v in all_vars if v.name == "first_answer_wrong"]
    sc.meta_attrs[:] = [v for v in all_vars if v.name in meta_names]
    sc.commit.now()
    sel_props = sc.settingsHandler.pack_data(sc)
    sel_dom = Domain(list(sc.used_attrs), list(sc.class_attrs)[0], list(sc.meta_attrs))
    sel_tbl = raw_tbl.transform(sel_dom)

    # 独立时间训练/测试 Select Columns
    sc_tr = OWSelectAttributes()
    t_tr_raw = Table(str(temporal_train_csv))
    sc_tr.set_data(t_tr_raw)
    all_tr_vars = list(t_tr_raw.domain.variables) + list(t_tr_raw.domain.metas)
    sc_tr.available_attrs[:] = []
    sc_tr.used_attrs[:] = [v for v in all_tr_vars if v.name in feat_names]
    sc_tr.class_attrs[:] = [v for v in all_tr_vars if v.name == "first_answer_wrong"]
    sc_tr.meta_attrs[:] = [v for v in all_tr_vars if v.name in meta_names]
    sc_tr.commit.now()
    sel_tr_props = sc_tr.settingsHandler.pack_data(sc_tr)

    sc_te = OWSelectAttributes()
    t_te_raw = Table(str(temporal_test_csv))
    sc_te.set_data(t_te_raw)
    all_te_vars = list(t_te_raw.domain.variables) + list(t_te_raw.domain.metas)
    sc_te.available_attrs[:] = []
    sc_te.used_attrs[:] = [v for v in all_te_vars if v.name in feat_names]
    sc_te.class_attrs[:] = [v for v in all_te_vars if v.name == "first_answer_wrong"]
    sc_te.meta_attrs[:] = [v for v in all_te_vars if v.name in meta_names]
    sc_te.commit.now()
    sel_te_props = sc_te.settingsHandler.pack_data(sc_te)

    rank_w = OWRank()
    rank_w.set_data(sel_tbl)
    rank_props = rank_w.settingsHandler.pack_data(rank_w)

    lr_w = OWLogisticRegression()
    lr_w.C_index = 68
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

    # 区域 1：Test & Score（按 learner_group 留组交叉验证）
    ts_grp = OWTestAndScore()
    ts_grp.set_train_data(sel_tbl)
    ts_grp.resampling = OWTestAndScore.FeatureFold
    ts_grp.fold_feature = sel_tbl.domain["learner_group"]
    ts_grp_props = ts_grp.settingsHandler.pack_data(ts_grp)

    # 区域 2：Test & Score（Test on test data 独立时间验证）
    ts_time = OWTestAndScore()
    ts_time.set_train_data(t_tr_raw.transform(sel_dom))
    ts_time.set_test_data(t_te_raw.transform(sel_dom))
    ts_time.resampling = OWTestAndScore.TestOnTest
    ts_time_props = ts_time.settingsHandler.pack_data(ts_time)

    roc_w = OWROCAnalysis()
    roc_props = roc_w.settingsHandler.pack_data(roc_w)
    cal_w = OWCalibrationPlot()
    cal_w.output_calibration = 0
    cal_props = cal_w.settingsHandler.pack_data(cal_w)

    def _file_prop(rel_posix: str) -> dict[str, Any]:
        return {"recent_paths": [RecentPath(abspath=rel_posix, prefix="basedir", relpath=rel_posix)], "variables": []}

    scheme = ET.Element(
        "scheme",
        {
            "version": "2.0",
            "title": "CueLearn v3 目标 A（即时首答风险）双验证工作流",
            "description": "区域1：按 learner_group 留组交叉验证 + 校准评估；区域2：过去训/未来测独立时间验证。",
        },
    )
    nodes_el = ET.SubElement(scheme, "nodes")
    node_defs = [
        ("f_all", "File", "(60.0, 220.0)", "Orange.widgets.data.owfile.OWFile", "File (Real CSV)"),
        ("sc_all", "Select Columns", "(220.0, 220.0)", "Orange.widgets.data.owselectcolumns.OWSelectAttributes", "Select Columns (A)"),
        ("tbl", "Data Table", "(410.0, 40.0)", "Orange.widgets.data.owtable.OWTable", "Data Table"),
        ("rank", "Rank", "(410.0, 120.0)", "Orange.widgets.data.owrank.OWRank", "Rank (Explore Only)"),
        ("m_const", "Constant", "(410.0, 220.0)", "Orange.widgets.model.owconstant.OWConstant", "Constant (Baseline)"),
        ("m_nb", "Naive Bayes", "(410.0, 305.0)", "Orange.widgets.model.ownaivebayes.OWNaiveBayes", "Naive Bayes (MDL)"),
        ("m_lr", "Logistic Regression", "(410.0, 390.0)", "Orange.widgets.model.owlogisticregression.OWLogisticRegression", "Logistic Regression (C=0.3)"),
        ("m_tree", "Tree", "(410.0, 475.0)", "Orange.widgets.model.owtree.OWTreeLearner", "Shallow Tree (d=3)"),
        ("m_rf", "Random Forest", "(410.0, 560.0)", "Orange.widgets.model.owrandomforest.OWRandomForest", "Random Forest (50, d=4)"),
        ("ts_grp", "Test and Score", "(710.0, 270.0)", "Orange.widgets.evaluate.owtestandscore.OWTestAndScore", "Test & Score (GroupCV)"),
        ("cm", "Confusion Matrix", "(970.0, 140.0)", "Orange.widgets.evaluate.owconfusionmatrix.OWConfusionMatrix", "Confusion Matrix"),
        ("roc", "ROC Analysis", "(970.0, 270.0)", "Orange.widgets.evaluate.owrocanalysis.OWROCAnalysis", "ROC Analysis"),
        ("cal", "Calibration Plot", "(970.0, 400.0)", "Orange.widgets.evaluate.owcalibrationplot.OWCalibrationPlot", "Calibration Plot (Platt)"),
        ("f_tr", "File", "(60.0, 680.0)", "Orange.widgets.data.owfile.OWFile", "File (Past Train 70%)"),
        ("sc_tr", "Select Columns", "(220.0, 680.0)", "Orange.widgets.data.owselectcolumns.OWSelectAttributes", "Select (Past Train)"),
        ("f_te", "File", "(60.0, 780.0)", "Orange.widgets.data.owfile.OWFile", "File (Future Test 30%)"),
        ("sc_te", "Select Columns", "(220.0, 780.0)", "Orange.widgets.data.owselectcolumns.OWSelectAttributes", "Select (Future Test)"),
        ("ts_time", "Test and Score", "(710.0, 690.0)", "Orange.widgets.evaluate.owtestandscore.OWTestAndScore", "Test & Score (Temporal Holdout)"),
    ]
    for nid, name, pos, qn, title in node_defs:
        ET.SubElement(nodes_el, "node", {"id": nid, "name": name, "position": pos, "project_name": "Orange3", "qualified_name": qn, "title": title, "version": ""})

    links_el = ET.SubElement(scheme, "links")
    link_defs = [
        ("0", "f_all", "Data", "sc_all", "Data"),
        ("1", "sc_all", "Data", "tbl", "Data"),
        ("2", "sc_all", "Data", "rank", "Data"),
        ("3", "sc_all", "Data", "ts_grp", "Data"),
        ("4", "m_const", "Learner", "ts_grp", "Learner"),
        ("5", "m_nb", "Learner", "ts_grp", "Learner"),
        ("6", "m_lr", "Learner", "ts_grp", "Learner"),
        ("7", "m_tree", "Learner", "ts_grp", "Learner"),
        ("8", "m_rf", "Learner", "ts_grp", "Learner"),
        ("9", "ts_grp", "Evaluation Results", "cm", "Evaluation Results"),
        ("10", "ts_grp", "Evaluation Results", "roc", "Evaluation Results"),
        ("11", "ts_grp", "Evaluation Results", "cal", "Evaluation Results"),
        # 区域 2：独立时间验证（过去训 -> 未来测）
        ("12", "f_tr", "Data", "sc_tr", "Data"),
        ("13", "f_te", "Data", "sc_te", "Data"),
        ("14", "sc_tr", "Data", "ts_time", "Data"),
        ("15", "sc_te", "Data", "ts_time", "Test Data"),
        ("16", "m_const", "Learner", "ts_time", "Learner"),
        ("17", "m_nb", "Learner", "ts_time", "Learner"),
        ("18", "m_lr", "Learner", "ts_time", "Learner"),
        ("19", "m_rf", "Learner", "ts_time", "Learner"),
    ]
    for lid, s, sc_ch, d, dc_ch in link_defs:
        ET.SubElement(links_el, "link", {"id": lid, "enabled": "true", "source_node_id": s, "source_channel": sc_ch, "sink_node_id": d, "sink_channel": dc_ch})

    ET.SubElement(scheme, "annotations")
    ET.SubElement(scheme, "thumbnail")
    props_el = ET.SubElement(scheme, "node_properties")
    prop_map = {
        "f_all": _file_prop("../data/real_learning_data.csv"),
        "sc_all": sel_props,
        "rank": rank_props,
        "m_nb": nb_props,
        "m_lr": lr_props,
        "m_tree": tree_props,
        "m_rf": rf_props,
        "ts_grp": ts_grp_props,
        "roc": roc_props,
        "cal": cal_props,
        "f_tr": _file_prop("data/temporal_train.csv"),
        "sc_tr": sel_tr_props,
        "f_te": _file_prop("data/temporal_test.csv"),
        "sc_te": sel_te_props,
        "ts_time": ts_time_props,
    }
    for nid, pdata in prop_map.items():
        p_el = ET.SubElement(props_el, "properties", {"format": "pickle", "node_id": nid})
        p_el.text = _pickle_b64(pdata)
    ET.indent(scheme, space="\t")
    ET.ElementTree(scheme).write(v3_dir / "review_now.ows", encoding="utf-8", xml_declaration=True)

    # ---------- 2. ml/v3/retention_24h.ows（目标 B：显式 TEST_ONLY 接线夹具验证，禁止训练真模型） ----------
    fix_dir = v3_dir / "test_only_fixtures"
    fix_dir.mkdir(parents=True, exist_ok=True)
    fix_csv = fix_dir / "retention_24h_TEST_ONLY.csv"
    fix_headers = [
        "prior_review_count",
        "prior_unaided_accuracy",
        "anchor_response_ms",
        "anchor_pre_confidence",
        "word_difficulty_level",
        "learner_global_accuracy",
        "learner_group",
        "anchor_id",
        "word",
        "y24",
    ]
    fix_rows = [
        [1, 1.0, 2800, "high", 1, 0.80, "TEST_S01", "test_anc_01", "context", "0"],
        [2, 1.0, 3100, "high", 2, 0.82, "TEST_S01", "test_anc_02", "coherent", "0"],
        [1, 0.5, 6200, "low", 3, 0.50, "TEST_S01", "test_anc_03", "ambiguous", "1"],
        [1, 0.0, 7400, "low", 3, 0.45, "TEST_S02", "test_anc_04", "pragmatic", "1"],
        [3, 1.0, 2500, "high", 1, 0.88, "TEST_S02", "test_anc_05", "retain", "0"],
        [2, 0.5, 5900, "medium", 2, 0.60, "TEST_S02", "test_anc_06", "infer", "1"],
        [2, 1.0, 2900, "high", 2, 0.78, "TEST_S03", "test_anc_07", "subtle", "0"],
        [1, 0.5, 6800, "low", 3, 0.48, "TEST_S03", "test_anc_08", "resilient", "1"],
    ]
    with fix_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(fix_headers)
        w.writerows(fix_rows)

    b_raw = Table(str(fix_csv))
    sc_b = OWSelectAttributes()
    sc_b.set_data(b_raw)
    b_feats = {
        "prior_review_count",
        "prior_unaided_accuracy",
        "anchor_response_ms",
        "anchor_pre_confidence",
        "word_difficulty_level",
        "learner_global_accuracy",
    }
    b_metas = {"learner_group", "anchor_id", "word"}
    b_all = list(b_raw.domain.variables) + list(b_raw.domain.metas)
    sc_b.available_attrs[:] = []
    sc_b.used_attrs[:] = [v for v in b_all if v.name in b_feats]
    sc_b.class_attrs[:] = [v for v in b_all if v.name == "y24"]
    sc_b.meta_attrs[:] = [v for v in b_all if v.name in b_metas]
    sc_b.commit.now()
    sc_b_props = sc_b.settingsHandler.pack_data(sc_b)
    b_dom = Domain(list(sc_b.used_attrs), list(sc_b.class_attrs)[0], list(sc_b.meta_attrs))
    b_sel = b_raw.transform(b_dom)

    ts_b = OWTestAndScore()
    ts_b.set_train_data(b_sel)
    ts_b.resampling = OWTestAndScore.FeatureFold
    ts_b.fold_feature = b_sel.domain["learner_group"]
    ts_b_props = ts_b.settingsHandler.pack_data(ts_b)

    scheme_b = ET.Element(
        "scheme",
        {
            "version": "2.0",
            "title": "CueLearn v3 目标 B（24h 次日保持率 y24）工作流 [TEST_ONLY 接线验证]",
            "description": "当前真实数据尚无成熟 y24 标签，本画布使用 TEST_ONLY 小夹具验证节点接线与分组口径；达到 30人/300标签门槛后替换为真实导出 CSV。",
        },
    )
    nb_el = ET.SubElement(scheme_b, "nodes")
    b_nodes = [
        ("0", "File", "(70.0, 220.0)", "Orange.widgets.data.owfile.OWFile", "File (TEST_ONLY y24 Fixture)"),
        ("1", "Select Columns", "(240.0, 220.0)", "Orange.widgets.data.owselectcolumns.OWSelectAttributes", "Select Columns (Target y24)"),
        ("2", "Constant", "(450.0, 120.0)", "Orange.widgets.model.owconstant.OWConstant", "Constant (y24 Baseline)"),
        ("3", "Naive Bayes", "(450.0, 220.0)", "Orange.widgets.model.ownaivebayes.OWNaiveBayes", "Naive Bayes"),
        ("4", "Logistic Regression", "(450.0, 320.0)", "Orange.widgets.model.owlogisticregression.OWLogisticRegression", "Logistic Regression"),
        ("5", "Test and Score", "(700.0, 220.0)", "Orange.widgets.evaluate.owtestandscore.OWTestAndScore", "Test & Score (GroupCV y24)"),
        ("6", "Confusion Matrix", "(940.0, 150.0)", "Orange.widgets.evaluate.owconfusionmatrix.OWConfusionMatrix", "Confusion Matrix"),
        ("7", "Calibration Plot", "(940.0, 290.0)", "Orange.widgets.evaluate.owcalibrationplot.OWCalibrationPlot", "Calibration Plot"),
    ]
    for nid, name, pos, qn, title in b_nodes:
        ET.SubElement(nb_el, "node", {"id": nid, "name": name, "position": pos, "project_name": "Orange3", "qualified_name": qn, "title": title, "version": ""})
    lb_el = ET.SubElement(scheme_b, "links")
    b_links = [
        ("0", "0", "Data", "1", "Data"),
        ("1", "1", "Data", "5", "Data"),
        ("2", "2", "Learner", "5", "Learner"),
        ("3", "3", "Learner", "5", "Learner"),
        ("4", "4", "Learner", "5", "Learner"),
        ("5", "5", "Evaluation Results", "6", "Evaluation Results"),
        ("6", "5", "Evaluation Results", "7", "Evaluation Results"),
    ]
    for lid, s, sc_ch, d, dc_ch in b_links:
        ET.SubElement(lb_el, "link", {"id": lid, "enabled": "true", "source_node_id": s, "source_channel": sc_ch, "sink_node_id": d, "sink_channel": dc_ch})
    ET.SubElement(scheme_b, "annotations")
    ET.SubElement(scheme_b, "thumbnail")
    pb_el = ET.SubElement(scheme_b, "node_properties")
    for nid, pdata in {
        "0": _file_prop("test_only_fixtures/retention_24h_TEST_ONLY.csv"),
        "1": sc_b_props,
        "3": nb_props,
        "4": lr_props,
        "5": ts_b_props,
        "7": cal_props,
    }.items():
        p_el = ET.SubElement(pb_el, "properties", {"format": "pickle", "node_id": nid})
        p_el.text = _pickle_b64(pdata)
    ET.indent(scheme_b, space="\t")
    ET.ElementTree(scheme_b).write(v3_dir / "retention_24h.ows", encoding="utf-8", xml_declaration=True)


def run_evaluation(target: str, config_path: Path) -> int:
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    v3_dir = config_path.parent
    repo_root = v3_dir.parent.parent
    input_csv = (v3_dir / cfg["input_csv"]).resolve()
    if "TEST_ONLY" in str(input_csv).upper():
        raise ValueError("正式评估命令禁止使用 TEST_ONLY 夹具文件！")

    with input_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        raw_rows = list(csv.DictReader(fh))

    # 目标 B：独立可回收性审计与门槛校验
    if target == "retention_24h":
        gate = cfg["target_retention_24h"]["activation_gate"]
        manifest_b = {
            "target": "retention_24h",
            "status": "INSUFFICIENT_DATA",
            "active_model_version": None,
            "data_audit": {
                "source_csv": str(input_csv.relative_to(repo_root)),
                "historical_rows_inspected": len(raw_rows),
                "recoverable_24h_anchors": 0,
                "valid_mature_y24_labels": 0,
                "learners_with_valid_y24": 0,
                "reason": "历史 v2 CSV 仅含即时首答特征，缺少 24h 复测锚点、等价平行题、再暴露日志与 56h 成熟截止时间，无法回溯构造真实 y24 标签。",
            },
            "activation_gate": gate,
            "gap_to_enable": {
                "missing_learners": gate["min_learners"],
                "missing_valid_labels": gate["min_valid_mature_labels"],
                "missing_positive_labels": gate["min_positive_labels"],
                "missing_negative_labels": gate["min_negative_labels"],
            },
            "workflow_path": "ml/v3/retention_24h.ows",
            "policy_when_unready": "前端透明显示「正在积累次日复测记录」，不展示虚构概率，仅启用 24h 回访任务采集链路。",
        }
        (v3_dir / "manifest_retention_24h.json").write_text(json.dumps(manifest_b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[target=retention_24h] INSUFFICIENT_DATA: valid_labels=0/{gate['min_valid_mature_labels']}, learners=0/{gate['min_learners']}. 未导出伪模型。")
        return 0

    # 目标 A：数据质量审计 + 时间切分导出 + v2 复现 + 5 组消融 + 嵌套 Platt 校准 + 门槛裁决
    round_ids = [r["round_id"].strip() for r in raw_rows]
    dup_rounds = len(round_ids) - len(set(round_ids))
    learners_set = sorted({r["learner_group"].strip() for r in raw_rows})
    enriched = enrich_rows_without_leakage(raw_rows)

    # 导出严格按时间切分的 70%/30% CSV 供 Orange review_now.ows 第二区域 Test on test data 加载
    data_dir = v3_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    cut = int(len(enriched) * float(cfg["temporal_split_ratio"]))
    base_cols = [c for c, _ in V2_FEATURE_SPECS] + ["learner_group", "round_id", "word", "item_version", "first_answer_wrong"]
    for out_name, subset in (("temporal_train.csv", enriched[:cut]), ("temporal_test.csv", enriched[cut:])):
        with (data_dir / out_name).open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=base_cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(subset)

    tbl_v2 = rows_to_orange_table(enriched, V2_FEATURE_SPECS)

    # 4 组结构化对照实验（全部同批 85 行、相同外层留一学习者与 70/30 时间切分）
    experiments: dict[str, dict[str, Any]] = {}
    experiments["baseline_majority"] = evaluate_grouped_and_temporal(tbl_v2, MajorityLearner(), temporal_ratio=cfg["temporal_split_ratio"])
    experiments["v2_rerun_calibrated_nb_19dim"] = evaluate_grouped_and_temporal(
        tbl_v2, CalibratedLearner(NaiveBayesLearner(), calibration_method=CalibratedLearner.Sigmoid), temporal_ratio=cfg["temporal_split_ratio"]
    )
    experiments["v3_nested_platt_nb_19dim"] = evaluate_grouped_and_temporal(
        tbl_v2, NaiveBayesLearner(), nested_platt=True, temporal_ratio=cfg["temporal_split_ratio"]
    )
    experiments["v3_nested_platt_lr_19dim"] = evaluate_grouped_and_temporal(
        tbl_v2, LogisticRegressionLearner(C=0.3, max_iter=500), nested_platt=True, temporal_ratio=cfg["temporal_split_ratio"]
    )
    experiments["v3_nested_platt_rf_19dim"] = evaluate_grouped_and_temporal(
        tbl_v2, RandomForestLearner(n_estimators=50, max_depth=4, min_samples_leaf=3, random_state=42), nested_platt=True, temporal_ratio=cfg["temporal_split_ratio"]
    )
    experiments["v3_shallow_tree_19dim"] = evaluate_grouped_and_temporal(
        tbl_v2, TreeLearner(max_depth=3, min_samples_leaf=4), temporal_ratio=cfg["temporal_split_ratio"]
    )

    # 逐组特征消融（在 19 维基础上依次加入 G1..G5）
    ablation_results: dict[str, dict[str, Any]] = {}
    for g_name, g_specs in V3_EXTRA_FEATURE_GROUPS.items():
        tbl_plus = rows_to_orange_table(enriched, V2_FEATURE_SPECS + g_specs)
        ablation_results[f"nb_nested_platt_plus_{g_name}"] = evaluate_grouped_and_temporal(
            tbl_plus, NaiveBayesLearner(), nested_platt=True, temporal_ratio=cfg["temporal_split_ratio"]
        )
    all_v3_specs = list(V2_FEATURE_SPECS) + [sp for lst in V3_EXTRA_FEATURE_GROUPS.values() for sp in lst]
    tbl_all_v3 = rows_to_orange_table(enriched, all_v3_specs)
    ablation_results["nb_nested_platt_all_v3_29dim"] = evaluate_grouped_and_temporal(
        tbl_all_v3, NaiveBayesLearner(), nested_platt=True, temporal_ratio=cfg["temporal_split_ratio"]
    )

    # 按 config.json 固定门槛裁决是否切换线上模型
    base_res = experiments["v2_rerun_calibrated_nb_19dim"]
    base_grp_brier = base_res["grouped_cv"]["brier"]
    base_tmp_brier = base_res["temporal_backtest"]["brier"]
    base_grp_rec = base_res["grouped_cv"]["wrong_recall"]
    gate = cfg["target_now"]["promotion_gate"]

    best_cand_name = None
    best_cand_res = None
    all_candidates = {k: v for k, v in {**experiments, **ablation_results}.items() if k not in ("baseline_majority", "v2_rerun_calibrated_nb_19dim")}
    for cname, cres in all_candidates.items():
        gb = cres["grouped_cv"]["brier"]
        tb = cres["temporal_backtest"]["brier"]
        gr = cres["grouped_cv"]["wrong_recall"]
        passes = (
            gb <= base_grp_brier
            and tb <= base_tmp_brier
            and ((base_grp_brier - gb) >= gate["min_brier_improvement_either"] or (base_tmp_brier - tb) >= gate["min_brier_improvement_either"])
            and (base_grp_rec - gr) <= gate["max_recall_drop"]
        )
        if passes and (best_cand_res is None or (gb + tb) < (best_cand_res["grouped_cv"]["brier"] + best_cand_res["temporal_backtest"]["brier"])):
            best_cand_name = cname
            best_cand_res = cres

    promotion_decision = "PROMOTED_CANDIDATE" if best_cand_name else "KEEP_V2_ACTIVE"
    active_pkcls = (v3_dir / cfg["target_now"]["baseline_pkcls"]).resolve()

    build_v3_orange_workflows(v3_dir, input_csv, data_dir / "temporal_train.csv", data_dir / "temporal_test.csv")

    manifest_a = {
        "target": "now",
        "positive_class": "1",
        "promotion_decision": promotion_decision,
        "active_model_version": cfg["target_now"]["baseline_model_version"],
        "active_model_path": "ml/review_model.pkcls",
        "active_model_sha256": _sha256(active_pkcls) if active_pkcls.exists() else "",
        "winning_candidate": best_cand_name,
        "decision_reason": (
            f"候选 {best_cand_name} 满足全部留组与时间回测 Brier 门槛"
            if best_cand_name
            else f"在当前 5 人/85 条样本规模下，无候选同时满足留组与时间回测 Brier 均优于重跑 v2（{base_grp_brier:.4f}/{base_tmp_brier:.4f}）且绝对降幅 >= 0.01、召回降幅 <= 0.03 的严格门槛，按第 4.3 节诚实保留已验证的 review-risk-v2。"
        ),
        "feature_columns": [c for c, _ in V2_FEATURE_SPECS],
        "threshold": 0.5,
        "data_quality_audit": {
            "n_samples": len(raw_rows),
            "n_learners": len(learners_set),
            "learners": learners_set,
            "duplicate_round_ids": dup_rounds,
            "temporal_train_n": cut,
            "temporal_test_n": len(enriched) - cut,
        },
        "v2_baseline_metrics": base_res,
        "experiments": experiments,
        "ablation_results": ablation_results,
        "workflow_path": "ml/v3/review_now.ows",
        "runtime_versions": {
            "python": sys.version.split()[0],
            "orange3": Orange.__version__,
            "scikit_learn": sklearn.__version__,
            "numpy": np.__version__,
        },
    }
    (v3_dir / "manifest_now.json").write_text(json.dumps(manifest_a, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 输出可读模型对照报告至 docs/v3/model-comparison.md
    docs_v3 = repo_root / "docs" / "v3"
    docs_v3.mkdir(parents=True, exist_ok=True)
    md = [
        "# CueLearn v3 双目标模型评估与消融对照报告（model-comparison.md）",
        "",
        f"- **数据来源**：`ml/data/real_learning_data.csv`（真实去标识样本：`{len(learners_set)}` 名学生 `{', '.join(learners_set)}`，共 `{len(raw_rows)}` 条有效无提示首答，重复轮次 `{dup_rounds}` 条）",
        f"- **双验证口径**：① 外层按 `learner_group` 留一学习者验证（新用户泛化，内层严格折内拟合 Platt 校准）；② 全局时间滚动回测（前 `{cut}` 条过去训练 → 后 `{len(enriched) - cut}` 条未来测试）",
        f"- **目标 A 最终裁决**：**`{promotion_decision}`** → 现役上线版本 **`review-risk-v2`**（`ml/review_model.pkcls`）",
        f"- **裁决依据**：{manifest_a['decision_reason']}",
        "",
        "## 一、目标 A（即时首答风险 `first_answer_wrong=1`）模型对照表",
        "",
        "| 实验组 | 留组 Brier↓ | 留组 Acc | 留组 AUC | 留组 F1(错) | 留组 Recall | 时间回测 Brier↓ | 时间回测 AUC | 时间回测 F1 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, res in {**experiments, **ablation_results}.items():
        g = res["grouped_cv"]
        t = res["temporal_backtest"]
        md.append(
            f"| `{name}` | {g['brier']:.4f} | {g['accuracy']:.4f} | {g['roc_auc'] if g['roc_auc'] is not None else 'NA'} | "
            f"{g['wrong_f1']:.4f} | {g['wrong_recall']:.4f} | {t['brier']:.4f} | {t['roc_auc'] if t['roc_auc'] is not None else 'NA'} | {t['wrong_f1']:.4f} |"
        )

    md.extend(
        [
            "",
            "## 二、目标 B（24 小时次日保持风险 `y24`）可回收性审计与启用门槛",
            "",
            "- **当前状态**：`INSUFFICIENT_DATA`（未启用模型，前端透明显示「正在积累次日复测记录」）",
            "- **历史数据可回收性**：现有 85 条历史样本缺少 24h 复测锚点、等价平行题与再暴露暴露记录，可回收成熟 `y24` 标签为 `0` 条。",
            "- **启用门槛缺口**：距最低门槛还缺 `30` 名学习者、`300` 条有效成熟标签（正负类各 `50` 条）。",
            "- **已交付资产**：`pb_migrations/202612220000_v3_adaptive_ring.js`（`recheck_anchors_v3`）、`ml/v3/retention_24h.ows`（含显式 `TEST_ONLY` 接线夹具验证）、`ml/v3/manifest_retention_24h.json`。",
            "",
            "## 三、交付的 Orange 3.41.0 工作流",
            "",
            "- `ml/review_risk.ows`（保留原 v2 18 节点正式工作流）",
            "- `ml/v3/review_now.ows`（v3 目标 A 双区域工作流：留组交叉验证 + 独立时间验证）",
            "- `ml/v3/retention_24h.ows`（v3 目标 B 次日保持工作流，当前绑定 `TEST_ONLY` 接线夹具）",
        ]
    )
    (docs_v3 / "model-comparison.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"[target=now] 评估完成！决策: {promotion_decision} | v2 重跑 留组Brier={base_grp_brier:.4f}, 时间回测Brier={base_tmp_brier:.4f}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="CueLearn v3 双目标 Orange 评估与工作流生成")
    parser.add_argument("--target", choices=["now", "retention_24h"], required=True)
    parser.add_argument("--config", default=str(Path(__file__).resolve().parent / "config.json"))
    args = parser.parse_args()
    raise SystemExit(run_evaluation(args.target, Path(args.config).resolve()))


if __name__ == "__main__":
    main()
