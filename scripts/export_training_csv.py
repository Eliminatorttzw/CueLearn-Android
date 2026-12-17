"""从 PocketBase 导出真实匿名 19 维特征学习数据 CSV 及统计摘要（复用推理服务同源防泄漏特征计算引擎）。"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

# 直接复用服务端 features.py，确保离线训练特征与线上实时推理口径 100% 零漂移
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "services" / "inference"))
from src.features import FEATURE_COLUMNS, compute_pre_round_features, parse_pb_datetime  # noqa: E402


CSV_COLUMNS = [
    *FEATURE_COLUMNS,
    "learner_group",
    "round_id",
    "word",
    "item_version",
    "first_answer_wrong",
]


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """发起 PocketBase HTTP JSON 请求。"""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = token
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"PocketBase 请求失败 [{method} {url}] HTTP {err.code}: {detail}") from err


def _list_all(base: str, col: str, token: str, sort: str = "") -> list[dict[str, Any]]:
    """分页拉取指定集合全部记录。"""
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        params: dict[str, Any] = {"page": page, "perPage": 200}
        if sort:
            params["sort"] = sort
        q = urllib.parse.urlencode(params)
        data = _http_json(f"{base}/api/collections/{col}/records?{q}", token=token)
        batch = data.get("items", [])
        items.extend(batch)
        if page >= int(data.get("totalPages", 1)) or not batch:
            break
        page += 1
    return items


def export_real_csv(pb_url: str, email: str, password: str, output_csv: Path, summary_md: Path) -> int:
    """拉取全部有效首答记录，严格以各轮 started_at 回溯计算 19 维特征并导出脱敏 CSV。"""
    base = pb_url.rstrip("/")
    auth = _http_json(
        f"{base}/api/collections/_superusers/auth-with-password",
        method="POST",
        payload={"identity": email, "password": password},
    )
    token = str(auth["token"])

    rounds = _list_all(base, "review_rounds", token, sort="started_at")
    behaviors = _list_all(base, "study_behaviors", token, sort="occurred_at")
    review_events = _list_all(base, "review_events", token, sort="reviewed_at")
    contexts = _list_all(base, "word_contexts", token)
    questions = _list_all(base, "course_questions", token)

    # 预索引以加速严格时间截断回溯计算
    rounds_by_user: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rd in rounds:
        rounds_by_user[str(rd["owner"])].append(rd)

    behaviors_by_user_word: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for bh in behaviors:
        behaviors_by_user_word[(str(bh["owner"]), str(bh.get("word", "")).strip().lower())].append(bh)

    events_by_user_item: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for ev in review_events:
        events_by_user_item[(str(ev["owner"]), str(ev.get("word_item", "")))].append(ev)

    context_sentence_map: dict[tuple[str, str], str] = {}
    for ctx in contexts:
        key = (str(ctx["owner"]), str(ctx.get("word_item", "")))
        if key not in context_sentence_map and ctx.get("sentence"):
            context_sentence_map[key] = str(ctx["sentence"])

    diff_by_word_ver: dict[tuple[str, str], int] = {}
    for q in questions:
        if q.get("stage") == "diagnostic":
            diff_by_word_ver[(str(q["word"]).strip().lower(), str(q["item_version"]))] = int(q.get("difficulty_level") or 2)

    owner_map: dict[str, str] = {}
    exported_rows: list[dict[str, object]] = []
    excluded_count = 0
    label_counter: Counter[int] = Counter()
    missing_counter: Counter[str] = Counter()

    for rd in rounds:
        if not rd.get("first_answered") or not rd.get("is_valid_training_sample"):
            excluded_count += 1
            continue
        owner_id = str(rd["owner"])
        if owner_id not in owner_map:
            owner_map[owner_id] = f"S{len(owner_map) + 1:02d}"

        started_at = parse_pb_datetime(rd.get("started_at"))
        if started_at is None:
            excluded_count += 1
            continue

        word_item_id = str(rd["word_item"])
        word_text = str(rd["word"]).strip().lower()
        item_ver = str(rd["item_version"])
        orig_snap = rd.get("feature_snapshot") or {}
        word_diff = int(
            diff_by_word_ver.get((word_text, item_ver))
            or orig_snap.get("word_difficulty_level")
            or 2
        )

        user_all_rounds = rounds_by_user[owner_id]
        word_prior_rounds = [r for r in user_all_rounds if str(r.get("word_item")) == word_item_id]
        snap = compute_pre_round_features(
            started_at=started_at,
            word_difficulty_level=word_diff,
            prior_rounds=word_prior_rounds,
            prior_review_events=events_by_user_item[(owner_id, word_item_id)],
            prior_behaviors=behaviors_by_user_word[(owner_id, word_text)],
            all_user_rounds=user_all_rounds,
            context_sentence=context_sentence_map.get((owner_id, word_item_id), ""),
        )
        snap_dict = snap.model_dump()

        wrong_val = int(rd.get("first_answer_wrong", 0))
        label_counter[wrong_val] += 1

        row: dict[str, object] = {}
        for col in FEATURE_COLUMNS:
            val = snap_dict.get(col)
            if val is None:
                row[col] = ""
                missing_counter[col] += 1
            else:
                row[col] = val
        row["learner_group"] = owner_map[owner_id]
        row["round_id"] = rd["round_id"]
        row["word"] = word_text
        row["item_version"] = item_ver
        row["first_answer_wrong"] = wrong_val
        exported_rows.append(row)

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(exported_rows)

    missing_desc = "、".join(f"`{k}` ({v})" for k, v in sorted(missing_counter.items())) or "无"
    summary_lines = [
        "# 真实匿名学习数据集统计摘要（19 维深度教育特征版）",
        "",
        f"- **数据来源**：`{base}`（真实 PocketBase 全量 `review_rounds` / `study_behaviors` / `review_events` / `word_contexts` 严格按 `started_at` 回溯计算）",
        f"- **参与学生数（已脱敏）**：{len(owner_map)} 人（`S01`–`S{len(owner_map):02d}`）",
        f"- **有效无提示首答样本数**：{len(exported_rows)} 条",
        f"- **特征维度**：{len(FEATURE_COLUMNS)} 维作答前防泄漏特征（含 9 维基础特征 + 10 维记忆曲线/元认知偏差/学习者画像特征）",
        f"- **剔除未完成/无效轮次数**：{excluded_count} 条",
        f"- **标签分布**：答对（`0`）= {label_counter[0]} 条，答错（`1`）= {label_counter[1]} 条（答错占比 {label_counter[1] / max(len(exported_rows), 1) * 100:.1f}%）",
        f"- **首轮自然缺失统计（由模型折内 Impute 处理）**：{missing_desc}",
    ]
    summary_md.write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    return len(exported_rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="从 PocketBase 导出真实匿名 19 维特征训练 CSV")
    parser.add_argument("--pb-url", default=os.environ.get("PB_URL", "http://8.153.177.51:18080"))
    parser.add_argument("--email", default=os.environ.get("PB_ADMIN_EMAIL", "admin@cuelearn.local"))
    parser.add_argument("--password", default=os.environ.get("PB_ADMIN_PASSWORD", ""))
    parser.add_argument("--out-csv", default=str(REPO_ROOT / "ml" / "data" / "real_learning_data.csv"))
    args = parser.parse_args()

    out_csv = Path(args.out_csv)
    summary_md = out_csv.parent / "dataset_summary.md"
    count = export_real_csv(args.pb_url, args.email, args.password, out_csv, summary_md)
    print(f"真实匿名 19 维 CSV 导出完成：{out_csv}（有效样本 {count} 条），统计报告：{summary_md}")


if __name__ == "__main__":
    main()
