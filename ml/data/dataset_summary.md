# 真实匿名学习数据集统计摘要（19 维深度教育特征版）

- **数据来源**：`http://8.153.177.51:18080`（真实 PocketBase 全量 `review_rounds` / `study_behaviors` / `review_events` / `word_contexts` 严格按 `started_at` 回溯计算）
- **参与学生数（已脱敏）**：5 人（`S01`–`S05`）
- **有效无提示首答样本数**：85 条
- **特征维度**：19 维作答前防泄漏特征（含 9 维基础特征 + 10 维记忆曲线/元认知偏差/学习者画像特征）
- **剔除未完成/无效轮次数**：2 条
- **标签分布**：答对（`0`）= 54 条，答错（`1`）= 31 条（答错占比 36.5%）
- **首轮自然缺失统计（由模型折内 Impute 处理）**：`est_retrievability` (34)、`hours_since_last_review` (34)、`learner_global_accuracy` (5)、`learner_recent_3_wrong_rate` (5)、`log_hours_since_last_review` (34)、`metacognition_gap` (35)、`prior_unaided_accuracy` (34)
