"""生成联调轨合成学习行为数据集（仅供工程与接口联调，物理隔离于 ml/dev_synthetic/）。"""

from __future__ import annotations

import csv
import math
import random
from pathlib import Path

WORDS = [
    ("context", 1),
    ("retain", 1),
    ("subtle", 2),
    ("infer", 2),
    ("coherent", 2),
    ("ambiguous", 3),
    ("pragmatic", 3),
    ("resilient", 3),
]


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def generate_dev_csv(output_csv: Path, seed: int = 20261212) -> Path:
    """生成 12 名虚拟学生 × 8 词 × 2 轮 = 192 条结构与正式契约 100% 一致的联调样本。"""
    rng = random.Random(seed)
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "prior_review_count",
        "hours_since_last_review",
        "prior_unaided_count",
        "prior_unaided_accuracy",
        "last_rating",
        "pre_word_lookup_count",
        "pre_context_replay_count",
        "pre_study_seconds",
        "word_difficulty_level",
        "learner_group",
        "round_id",
        "word",
        "item_version",
        "first_answer_wrong",
    ]

    rows: list[dict[str, object]] = []
    for s_idx in range(1, 13):
        learner_group = f"S{s_idx:02d}"
        # 每位学习者具有不同基础掌握倾向
        learner_ability = rng.uniform(-0.8, 0.9)
        for word, diff in WORDS:
            # 第 1 轮：无跨轮历史，但具备视频学习期行为特征（查词、回听、停留时长、词难度）
            lookup1 = rng.randint(0, 6)
            replay1 = rng.randint(0, 4)
            study_sec1 = round(rng.uniform(8.0, 75.0), 1)
            logit1 = (
                -0.35
                - learner_ability
                + 0.45 * (diff - 2)
                + 0.38 * (lookup1 - 2.5)
                - 0.42 * replay1
                - 0.015 * (study_sec1 - 35.0)
                + rng.gauss(0, 0.35)
            )
            wrong1 = 1 if rng.random() < _sigmoid(logit1) else 0
            rows.append(
                {
                    "prior_review_count": 0,
                    "hours_since_last_review": "",
                    "prior_unaided_count": 0,
                    "prior_unaided_accuracy": "",
                    "last_rating": "none",
                    "pre_word_lookup_count": lookup1,
                    "pre_context_replay_count": replay1,
                    "pre_study_seconds": study_sec1,
                    "word_difficulty_level": diff,
                    "learner_group": learner_group,
                    "round_id": f"dev_{learner_group}_{word}_r1",
                    "word": word,
                    "item_version": "diag_v1",
                    "first_answer_wrong": wrong1,
                }
            )

            # 第 2 轮：包含第 1 轮完成后的历史复习数、时间间隔、既往正确率、上次自评与累计行为
            hours_gap = round(rng.uniform(4.0, 96.0), 2)
            prior_acc = 0.0 if wrong1 == 1 else 1.0
            if wrong1 == 1:
                last_rating = rng.choice(["forgot", "forgot", "unsure"])
            else:
                last_rating = rng.choice(["remembered", "remembered", "unsure"])

            lookup2 = lookup1 + rng.randint(0, 3)
            replay2 = replay1 + rng.randint(0, 3)
            study_sec2 = round(study_sec1 + rng.uniform(5.0, 45.0), 1)
            rating_bias = {"forgot": 0.9, "unsure": 0.25, "remembered": -0.85}[last_rating]
            logit2 = (
                -0.55
                - learner_ability
                + 0.42 * (diff - 2)
                + 0.018 * (hours_gap - 30.0)
                - 1.05 * prior_acc
                + rating_bias
                + 0.22 * (lookup2 - 3.5)
                - 0.30 * replay2
                + rng.gauss(0, 0.35)
            )
            wrong2 = 1 if rng.random() < _sigmoid(logit2) else 0
            rows.append(
                {
                    "prior_review_count": 1,
                    "hours_since_last_review": hours_gap,
                    "prior_unaided_count": 1,
                    "prior_unaided_accuracy": prior_acc,
                    "last_rating": last_rating,
                    "pre_word_lookup_count": lookup2,
                    "pre_context_replay_count": replay2,
                    "pre_study_seconds": study_sec2,
                    "word_difficulty_level": diff,
                    "learner_group": learner_group,
                    "round_id": f"dev_{learner_group}_{word}_r2",
                    "word": word,
                    "item_version": "diag_v2",
                    "first_answer_wrong": wrong2,
                }
            )

    with output_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return output_csv


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "dev_synthetic" / "dev_learning_data.csv"
    out = generate_dev_csv(target)
    print(f"已生成联调轨合成 CSV（SYNTHETIC_DEV_ONLY）：{out}")
