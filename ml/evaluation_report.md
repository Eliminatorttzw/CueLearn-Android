# CueLearn Orange 模型评估报告（REAL_TRIAL_DATA · review-risk-v2）

- **数据来源标注**：`REAL_TRIAL_DATA`（CSV：`data\real_learning_data.csv`）
- **特征体系**：19 维作答前零泄漏特征（9 维基础复习交互 + 10 维记忆衰减/元认知/学习者画像）
- **样本规模**：5 名学生（按 `learner_group` 严格留组交叉验证），共 85 条有效无提示首答记录
- **类别分布**：答对 (`0`) = 54 条，答错 (`1`) = 31 条（答错占比 36.5%）
- **最终选定模型**：`Calibrated Naive Bayes (Platt Sigmoid)`（版本 `review-risk-v2`，优化阈值 `0.50`）
- **锁定运行环境**：Python `3.13.18` · Orange3 `3.41.0` · scikit-learn `1.7.2` · NumPy `2.3.5`

## 一、19 维特征 10 模型留组交叉验证对比

| 学习器 | Accuracy | AUC | 答错 Precision | 答错 Recall | 答错 F1 | Brier Score | 混淆矩阵 (TN/FP/FN/TP) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Constant (Majority Baseline) | 0.6353 | 0.3384 | 0.0000 | 0.0000 | 0.0000 | 0.2484 | 54 / 0 / 31 / 0 |
| Logistic Regression (L2, C=0.3) | 0.6471 | 0.6565 | 0.5172 | 0.4839 | 0.5000 | 0.2434 | 40 / 14 / 16 / 15 |
| Shallow Tree (d=3, leaf=4) | 0.5765 | 0.5884 | 0.4194 | 0.4194 | 0.4194 | 0.3181 | 36 / 18 / 18 / 13 |
| Random Forest (50 trees, d=4) | 0.6471 | 0.6953 | 0.5185 | 0.4516 | 0.4828 | 0.2253 | 41 / 13 / 17 / 14 |
| Gradient Boosting (50 trees, d=3) | 0.6000 | 0.6470 | 0.4348 | 0.3226 | 0.3704 | 0.2805 | 41 / 13 / 21 / 10 |
| Neural Network (MLP 32-16) | 0.6000 | 0.6072 | 0.4400 | 0.3548 | 0.3929 | 0.3433 | 40 / 14 / 20 / 11 |
| SVM (RBF, C=1.0) | 0.6118 | 0.6547 | 0.4444 | 0.2581 | 0.3265 | 0.2297 | 44 / 10 / 23 / 8 |
| Stacking (NB + RF + LR -> LR) | 0.6353 | 0.6732 | 0.5000 | 0.4194 | 0.4561 | 0.2099 | 41 / 13 / 18 / 13 |
| Naive Bayes (MDL Discretize) | 0.7412 | 0.7428 | 0.6286 | 0.7097 | 0.6667 | 0.2559 | 41 / 13 / 9 / 22 |
| Calibrated Naive Bayes (Platt Sigmoid) ★ | 0.7412 | 0.7422 | 0.6286 | 0.7097 | 0.6667 | 0.1980 | 41 / 13 / 9 / 22 |

## 二、9 维（v1）vs 19 维（v2）特征消融对比

| 对比方案 | Accuracy | AUC | 答错 Recall | 答错 F1 | Brier Score |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1 Shallow Tree (9 features) | 0.5765 | 0.6198 | 0.4839 | 0.4545 | 0.2797 |
| v1 Logistic Regression (9 features) | 0.6353 | 0.6723 | 0.3226 | 0.3922 | 0.2262 |
| v1 Random Forest (9 features) | 0.6706 | 0.6888 | 0.5161 | 0.5333 | 0.2163 |
| **v2 Calibrated Naive Bayes (Platt Sigmoid) (19 features)** | **0.7412** | **0.7422** | **0.7097** | **0.6667** | **0.1980** |

## 三、19 维特征信息增益排序（Orange Rank）

| 排名 | 特征名 | 中文含义 | InfoGain | GainRatio | Gini | 版本 |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `last_first_answer_wrong` | 上轮同词首答出错 | 0.1630 | 0.1040 | 0.0970 | v2 新增 |
| 2 | `last_rating` | 上次自评等级 | 0.1458 | 0.0767 | 0.0865 | v1 基础 |
| 3 | `learner_total_rounds` | 学生累计练习轮次 | 0.1414 | 0.0708 | 0.0840 | v2 新增 |
| 4 | `prior_review_count` | 历史复习次数 | 0.1412 | 0.0800 | 0.0880 | v1 基础 |
| 5 | `prior_unaided_count` | 历史无提示首答数 | 0.1412 | 0.0800 | 0.0880 | v1 基础 |
| 6 | `prior_consecutive_correct` | 该词历史连对次数 | 0.1176 | 0.1011 | 0.0605 | v2 新增 |
| 7 | `hours_since_last_review` | 距上次复习间隔(h) | 0.1125 | 0.0563 | 0.0377 | v1 基础 |
| 8 | `log_hours_since_last_review` | 对数复习间隔 | 0.1125 | 0.0563 | 0.0377 | v2 新增 |
| 9 | `prior_unaided_accuracy` | 该词历史首答正确率 | 0.0945 | 0.0610 | 0.0436 | v1 基础 |
| 10 | `lookup_to_replay_ratio` | 查词/回听依赖比 | 0.0855 | 0.0504 | 0.0482 | v2 新增 |
| 11 | `learner_global_accuracy` | 学生全局历史正确率 | 0.0841 | 0.0421 | 0.0541 | v2 新增 |
| 12 | `est_retrievability` | 艾宾浩斯估计保持率 | 0.0825 | 0.0419 | 0.0249 | v2 新增 |
| 13 | `learner_recent_3_wrong_rate` | 学生近3轮出错率 | 0.0793 | 0.0403 | 0.0496 | v2 新增 |
| 14 | `pre_context_replay_count` | 复习前原句回听次数 | 0.0575 | 0.0376 | 0.0274 | v1 基础 |
| 15 | `pre_word_lookup_count` | 复习前查词次数 | 0.0539 | 0.0408 | 0.0293 | v1 基础 |
| 16 | `metacognition_gap` | 元认知自评偏差 | 0.0503 | 0.0306 | 0.0201 | v2 新增 |
| 17 | `context_sentence_word_count` | 原句语境词数 | 0.0277 | 0.0172 | 0.0183 | v2 新增 |
| 18 | `word_difficulty_level` | 词条难度等级 | 0.0249 | 0.0159 | 0.0160 | v1 基础 |
| 19 | `pre_study_seconds` | 复习前语境学习时长 | 0.0118 | 0.0059 | 0.0074 | v1 基础 |
