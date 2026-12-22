<div align="center">

# CueLearn Android v3

**光谱书签 × 四段彩虹学习环 × 19 维零泄漏行为预测的英语视频词汇自适应复习 App**

*深浅双主题纯实色高对比界面 · 视频留本地、行为上云 · 7 级 AI 教学策略 · Orange3 双目标严谨建模闭环*

[![Release](https://img.shields.io/badge/Release-v3.0.0_Spectrum-4E8DFF?style=for-the-badge&logo=android&logoColor=white)](https://github.com/Eliminatorttzw/CueLearn-Android/releases/tag/v3.0.0)
[![React Native](https://img.shields.io/badge/React_Native-Expo_SDK_58-10131B?style=for-the-badge&logo=expo&logoColor=white)](#快速开始)
[![FastAPI](https://img.shields.io/badge/FastAPI-v3_Adaptive_Ring-16B8A6?style=for-the-badge&logo=fastapi&logoColor=white)](#机器学习与-orange-建模)
[![PocketBase](https://img.shields.io/badge/PocketBase-v0.40.4-F59E0B?style=for-the-badge&logo=pocketbase&logoColor=10131B)](#后端数据设计与实时入库)
[![Orange3](https://img.shields.io/badge/Orange3-3.41.0_Dual_Target-8B5CF6?style=for-the-badge)](#机器学习与-orange-建模)
[![License](https://img.shields.io/badge/License-AGPLv3-10B981?style=for-the-badge)](LICENSE)

<br />

[立即下载 Android APK (v3.0.0)](https://github.com/Eliminatorttzw/CueLearn-Android/releases/tag/v3.0.0) · [v3 核心升级](#v3-核心升级亮点) · [系统架构](#系统架构与闭环流程) · [双目标 ML 模型](#机器学习与-orange-建模) · [快速部署](#快速开始)

</div>

---

## 项目简介

许多英语学习者习惯通过观看英文短视频练习听力与积累词汇，但在真实复习中普遍面临**“原句里能认出、换个新语境就卡壳”**的迁移盲区，以及**“只见生词总数、不知今日复习重心”**的计划盲区。

**CueLearn Android v3** 在完整保留 v2 全部核心能力与线上数据的前提下，构建了完整的 **“Android 光谱书签客户端 → PocketBase 增量隔离存储 → Orange3 19 维零泄漏建模 → FastAPI 四段彩虹环与 7 级教学引擎 → 24h 次日留存复测”** 数据驱动智能教育闭环：

### v3 核心升级亮点

1. **「光谱书签（Spectrum Bookmark）」深浅双主题纯实色 UI**：彻底告别高耗电半透明玻璃拟态（已移除 `expo-blur` 与 `expo-linear-gradient`），升级为深色 `#10131B`（对比度 `15.0:1`）与浅色 `#F4F6FA`（对比度 `16.2:1`）双主题实色层级与 4 Tab 实色底栏（**今日 / 学习 / 词本 / 我的**），同步支持减少动态效果与密字幕大词表无障碍模式。
2. **四段彩虹学习环（`SpectrumLoop`）与每日动态目标**：首页「今日」由 `react-native-svg` 精确绘制 0°–360° 四段固定语义色谱环——**① 蓝色·语境输入**、**② 青绿·无提示诊断**、**③ 琥珀·原句加固**、**④ 紫罗兰·迁移与复测**，并依据后端 AI 实时风险排序动态推荐下一词与优先词队列。
3. **7 级自适应教学策略与 24h 次日留存复测**：审核题库由 32 题扩至 **56 题**（覆盖 8 个核心词 × 7 题，含次日复测与二阶巩固/迁移）；首答提交后结合客观判分、提示使用审计、24h 窗口与模型概率触发 7 级精准干预，并自动创建 `[20h, 32h)` 次日复测锚点。
4. **双目标 Orange3 建模与严苛晋升门槛**：新增 `ml/v3/review_now.ows`（GroupCV + 70/30 时间回测双评估区）与 `ml/v3/retention_24h.ows`；遵循科研诚实原则——在 `n=85 / 5 人` 小样本上，无候选模型同时在留组与时间回测 Brier 上超越现役 19 维 Platt 校准贝叶斯（`0.1980 / 0.2222`）达 `0.01`，故自动裁定 **`KEEP_V2_ACTIVE`** 保留最优现役 `review-risk-v2`；Target B（24h 留存）当前成熟样本 `0/300`，诚实标注 **`INSUFFICIENT_DATA`** 且绝不伪造数据或模型。
5. **100% 向前兼容与一键回滚开关**：上海阿里云 ECS 增量迁移 9 张 v3 集合且不修改任何旧记录，旧版 `/ai/review/*` 接口 100% 保留；服务端支持通过 `ENABLE_V3_RING=0` / `ENABLE_V3_POLICY=0` 一键回滚降级，客户端自动平滑回退至 v2 复习闭环。

---

## 安装包下载（GitHub Releases）

> Android 签名安装包托管于 **[GitHub Releases `v3.0.0`](https://github.com/Eliminatorttzw/CueLearn-Android/releases/tag/v3.0.0)**（沿用既有 Expo 签名密钥 `nQPuplTLcV`，支持直接在 v2.0 APK 上无缝覆盖升级，保留本机视频与登录态）：

| 发行附件 | 体积 | 说明 | 下载链接 |
| --- | ---: | --- | --- |
| `CueLearn-Android-v3.0-Spectrum.apk` | 74.55 MB | v3.0.0 独立签名 Android APK（光谱书签深浅双主题 × 四段彩虹环，`com.cuelearn.mobile`） | [点击下载 v3.0 APK](https://github.com/Eliminatorttzw/CueLearn-Android/releases/download/v3.0.0/CueLearn-Android-v3.0-Spectrum.apk) |
| `cuelearn_demo_context.mp4` | 896 KB | 配套英语语境示范短片（导入 App 即可体验点词查词与原句回听） | [下载示范视频](https://github.com/Eliminatorttzw/CueLearn-Android/releases/download/v3.0.0/cuelearn_demo_context.mp4) |
| `cuelearn_demo_context.srt` | 1.4 KB | 示范短片对应中英双语逐句字幕文件 | [下载双语字幕](https://github.com/Eliminatorttzw/CueLearn-Android/releases/download/v3.0.0/cuelearn_demo_context.srt) |

---

## 应用界面与实测闭环展示（v3.0 光谱书签真机实拍）

### 1. 深浅双主题「今日学习」四段彩虹学习环

首页采用纯实色高对比「光谱书签」设计语言，通过 `react-native-svg` 精确绘制 **复习 / 语境 / 迁移 / 回访** 四段彩虹学习环，并实时联动后端 AI 推荐下一词与每日核销进度：

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/v3_01_today_dark.jpg" width="250" alt="深色主题今日学习彩虹环" /><br />
      <sub><b>图 1</b> · 深色主题「今日学习」四段彩虹环、下一步建议（<code>context</code>）与 4 Tab 实色底栏</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/v3_02_today_light.jpg" width="250" alt="浅色主题今日学习彩虹环" /><br />
      <sub><b>图 2</b> · 浅色主题「今日学习」同结构四段彩虹环（文本对比度 <code>16.2:1</code>）</sub>
    </td>
  </tr>
</table>

### 2. 优先词队列、三套分母趋势统计与本地视频点词收藏

<table>
  <tr>
    <td align="center" width="33%">
      <img src="docs/images/v3_03_priority_words.jpg" width="215" alt="优先复习词表" /><br />
      <sub><b>优先复习词表</b><br />透明展示模型 A（<code>review-risk-v2</code>）<br />与模型 B 采集门槛（≥30 人 / ≥300 条）</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/images/v3_04_trends.jpg" width="215" alt="近7天详情与趋势" /><br />
      <sub><b>详情与趋势</b><br />计划完成 / 独立首答 / 新句迁移 / 次日保持<br />三套分母独立统计 + 核销明细</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/images/v3_05_player_wordcard.jpg" width="215" alt="本地视频与放大词表" /><br />
      <sub><b>本地视频点词收藏</b><br />双语字幕 +「放大词表」无障碍入口<br />实色词卡一键收藏原句（<code>00:24</code>）</sub>
    </td>
  </tr>
</table>

### 3. 无提示首答与 7 级 AI 自适应教学反馈实拍

<table>
  <tr>
    <td align="center" width="33%">
      <img src="docs/images/v3_06_review_prompt.jpg" width="215" alt="无提示首答与答前把握度" /><br />
      <sub><b>无提示首答 + 把握度校准</b><br /><code>infer (diag_v2)</code> 答前零泄露<br />采集答前自信度用于元认知偏差分析</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/images/v3_07_review_low_risk.jpg" width="215" alt="低风险迁移与24h复测预约" /><br />
      <sub><b>低风险迁移挑战分支</b><br /><code>ambiguous</code> 风险 <code>20.4% &lt; 50%</code><br />直通新语境迁移并自动预约 24h 复测</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/images/v3_08_review_overconfident_wrong.jpg" width="215" alt="高自信误判元认知辨析" /><br />
      <sub><b>高自信误判 · 易混词辨析分支</b><br />识别“很有把握却答错”元认知偏差<br />推送 <code>pragmatic</code> vs <code>dramatic</code> 辨析与 <code>00:35</code> 回听</sub>
    </td>
  </tr>
</table>

---

## 系统架构与闭环流程

<p align="center">
  <img src="docs/images/system_architecture.png" width="90%" alt="CueLearn 系统架构图" />
</p>

```mermaid
flowchart LR
    A["Android App v3\n(React Native · 光谱书签\n四段彩虹环 · 深浅双主题)"] -- "1. 查词/回听/收藏\n(仅结构化记录)" --> B["Nginx 反向代理\n(:18080)"]
    B -- "/" --> C["PocketBase v0.40.4\n(v2 基础表 + 9 张 v3 增量表\nowner 行级隔离)"]
    A -- "2. /ai/v3/me/summary\n/ai/v3/review/start|submit|followup" --> B
    B -- "/ai/" --> D["FastAPI 推理与彩虹环引擎\n(19维防泄漏特征 · 7级策略\n24h 锚点 · v2 100% 兼容)"]
    D <--> C
    E["Orange3 3.41.0 双目标建模\n(review_risk.ows\nv3/review_now.ows\nv3/retention_24h.ows)"] -- "导出 review_model.pkcls\n双 Brier 门槛门控" --> D
    D -- "3. p_error + 7级教学策略\n+ 四段彩虹环实时核销" --> A
```

---

## 后端数据设计与实时入库

后端基于 **PocketBase v0.40.4**，通过增量迁移 `pb_migrations/202612220000_v3_adaptive_ring.js` 在零破坏保留 v2 历史数据的基础上扩展题库与 9 张 v3 集合：

| 集合名称 | 核心字段 | 安全与幂等约束 | 用途 |
| --- | --- | --- | --- |
| `vocabulary_items` / `word_contexts` | `owner`, `word`, `meaning`, `media_key`, `start_seconds`, `end_seconds`, `sentence` | `owner = @request.auth.id` 严格隔离；`(owner, word)` 唯一 | 保存学生生词、收藏原句快照与本机定位秒数 |
| `study_behaviors` / `learning_events_v3` | `owner`, `word_item`, `event_type`, `duration_ms`, `client_event_id`, `occurred_at` | `owner` 隔离；`client_event_id` 幂等去重 | 实时采集查词、原句回听、停留与 v3 语境输入事件 |
| `course_questions` | `word`, `stage(diagnostic/consolidation/transfer/recheck)`, `item_version`, `difficulty_level`, `prompt`, `options`, `answer_index`, `contrast_hint` | `listRule / viewRule = null`（仅服务端可读） | 存放 8 个核心词 × 7 阶段共 **56 道**审核题目与解析 |
| `review_rounds` / `review_attempts_v3` | `owner`, `round_id/attempt_id`, `feature_snapshot(19维)`, `first_answer_wrong`, `hint_opened`, `p_error`, `recommended_action` | 普通用户仅可读本人记录；FastAPI 服务端校验写入 | 全链路学习、防作弊与 AI 预测审计记录 |
| `daily_plans_v3` / `daily_plan_items_v3` / `daily_summaries_v3` | `owner`, `plan_date`, `daily_goal`, `segment_goals`, `segment_done`, `closed_ring` | `owner` 只读；服务端幂等核销 | 驱动首页四段彩虹环与 7/30 天学习趋势 |
| `recheck_anchors_v3` / `intervention_logs_v3` / `prediction_snapshots_v3` / `user_preferences_v3` | `anchor_due_at`, `window_start/end`, `reexposed`, `daily_goal`, `theme_mode`, `collect_behavior_consent` | `owner` 隔离；支持隐私采集开关 | 支撑 `[20h, 32h)` 24h 次日复测与个性化设置 |

<p align="center">
  <img src="docs/images/v3_09_pb_daily_plan_items.png" width="92%" alt="PocketBase v3 daily_plan_items_v3 实时入库记录" /><br />
  <sub><b>图 3</b> · PocketBase v0.40.4 管理后台 <code>daily_plan_items_v3</code> 实时入库与左侧 9 张 v3 增量集合实景</sub>
</p>

<p align="center">
  <img src="docs/images/03_pb_review_rounds.png" width="90%" alt="PocketBase review_rounds 实时入库记录" /><br />
  <sub><b>图 4</b> · PocketBase 管理后台 <code>review_rounds</code> 跨轮复习审计记录</sub>
</p>

---

## 机器学习与 Orange 建模

### 1. 19 维作答前零泄漏特征体系（100% 训推同源）

所有特征均严格截断于单轮复习开始时间 `started_at` 之前，并由 `services/inference/tests/test_v3_learning_integrity.py`（`T06`）强制断言篡改本轮判分与未来事件后模型预测概率误差恒为 `0.00e+00`。

### 2. 10 组模型留组交叉验证实测（Real Data：`n = 85`，5 名真实学习者）

| 学习器（19 维特征 · 按学生留组 CV） | Accuracy | AUC | 答错 Precision | 答错 Recall | 答错 F1 | Brier Score↓ | 混淆矩阵 (TN/FP/FN/TP) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| *消融对照：v1 Shallow Tree（9 维特征）* | *0.5765* | *0.6198* | *0.4286* | *0.4839* | *0.4545* | *0.2797* | *34 / 20 / 16 / 15* |
| Constant (Majority Baseline) | 0.6353 | 0.3384 | 0.0000 | 0.0000 | 0.0000 | 0.2484 | 54 / 0 / 31 / 0 |
| Logistic Regression (L2, C=0.3) | 0.6471 | 0.6565 | 0.5172 | 0.4839 | 0.5000 | 0.2434 | 40 / 14 / 16 / 15 |
| Shallow Tree (d=3, leaf=4) | 0.5765 | 0.5884 | 0.4194 | 0.4194 | 0.4194 | 0.3181 | 36 / 18 / 18 / 13 |
| Random Forest (50 trees, d=4) | 0.6471 | 0.6953 | 0.5185 | 0.4516 | 0.4828 | 0.2253 | 41 / 13 / 17 / 14 |
| Gradient Boosting (50 trees, d=3) | 0.6000 | 0.6470 | 0.4348 | 0.3226 | 0.3704 | 0.2805 | 41 / 13 / 21 / 10 |
| Neural Network (MLP 32-16) | 0.6000 | 0.6072 | 0.4400 | 0.3548 | 0.3929 | 0.3433 | 40 / 14 / 20 / 11 |
| SVM (RBF, C=1.0) | 0.6118 | 0.6547 | 0.4444 | 0.2581 | 0.3265 | 0.2297 | 44 / 10 / 23 / 8 |
| Stacking (NB + RF + LR -> LR) | 0.6353 | 0.6732 | 0.5000 | 0.4194 | 0.4561 | 0.2099 | 41 / 13 / 18 / 13 |
| Naive Bayes (MDL Discretize) | 0.7412 | 0.7428 | 0.6286 | 0.7097 | 0.6667 | 0.2559 | 41 / 13 / 9 / 22 |
| **Calibrated Naive Bayes (Platt Sigmoid) ★现役** | **0.7412** | **0.7422** | **0.6286** | **0.7097** | **0.6667** | **0.1980** | **41 / 13 / 9 / 22** |

### 3. v3 双目标评估与严格晋升门控（详细报表见 [docs/v3/model-comparison.md](docs/v3/model-comparison.md)）

- **Target A（`review_now`，即时首答出错预测）**：在 `ml/v3/evaluate_v3.py` 中对 5 组新增教育特征与嵌套内折 Platt 校准进行了留组 CV 与 70/30 时间滚动回测双重验证；由于无候选同时在留组与时间回测 Brier 上较重跑 v2（`0.1980 / 0.2222`）下降 `≥ 0.01`，系统自动裁定 **`KEEP_V2_ACTIVE`**，继续运行跨端误差 `0.00e+00` 的 `review-risk-v2`。
- **Target B（`retention_24h`，次日 20~32h 留存预测）**：线上已上线 `recheck_anchors_v3` 自动回访锚点采集；当前成熟标签 `0/300`、学习者 `0/30`，系统诚实输出 **`INSUFFICIENT_DATA`** 且不导出伪模型；配套 Orange 工作流 `ml/v3/retention_24h.ows` 已完成异地 0 报错校验。

### 4. 特征排序、ROC 对比与概率校准可视化

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/ml_feature_rank.png" width="100%" alt="19 维特征重要性排序" /><br />
      <sub><b>图 4</b> · 19 维特征 Orange InfoGain 排序</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/ml_roc_comparison.png" width="100%" alt="多模型留组交叉验证 ROC 对比" /><br />
      <sub><b>图 5</b> · 多模型按 <code>learner_group</code> 留组交叉验证 ROC 曲线对比</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/images/ml_calibration_confusion.png" width="92%" alt="Platt 校准曲线与留组混淆矩阵" /><br />
  <sub><b>图 6</b> · Platt Sigmoid 概率校准可靠性曲线（左，Brier 从 0.2559 降至 0.1980）与最优模型混淆矩阵（右）</sub>
</p>

<p align="center">
  <img src="docs/images/07_orange_workflow.png" width="88%" alt="Orange 现役 18 节点多视图建模工作流" /><br />
  <sub><b>图 7</b> · Orange 3.41.0 现役 18 节点多视图建模工作流（<code>ml/review_risk.ows</code>，纯相对路径 0 报错）</sub>
</p>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/v3_10_orange_review_now.jpg" width="100%" alt="v3 目标 A 双评估区工作流" /><br />
      <sub><b>图 8</b> · <code>ml/v3/review_now.ows</code>（GroupCV + 70/30 时间滚动回测双评估区，0 报错）</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/v3_11_orange_retention_24h.png" width="100%" alt="v3 目标 B 次日 24h 留存工作流" /><br />
      <sub><b>图 9</b> · <code>ml/v3/retention_24h.ows</code>（次日 24h 留存目标预留工作流，0 报错）</sub>
    </td>
  </tr>
</table>

---

## 目录结构

```text
CueLearn-Android/
├── frontend/mobile/            # React Native + Expo SDK 58 客户端（v3.0 光谱书签深浅双主题）
│   ├── src/theme/tokens.ts     # 深浅双主题纯实色设计 Token 与高对比度色板
│   ├── src/components/         # SpectrumLoop 四段彩虹环、NextTaskCard、ReviewFeedback、SolidTabBar
│   ├── src/screens/            # Today、PriorityWords、TrendDetail、Review、Learn、Player、Vocab、Profile、Auth
│   ├── src/utils/ringMath.ts   # 四段等分彩虹环精确几何与角度计算（附 UI 单测）
│   └── tests/ringMath.test.mjs # WCAG 对比度、彩虹环数学与零 LiquidGlass 残留断言
├── services/inference/         # FastAPI 在线特征计算、彩虹环引擎与 Orange .pkcls 推理服务
│   ├── src/v3_policy.py        # 彩虹环几何、7 级教学策略、24h 复测窗口纯函数引擎
│   ├── src/v3_service.py       # /ai/v3/* 聚合、幂等核销、15 分钟风险缓存与隐私偏好服务
│   ├── src/v3_router.py        # /ai/v3/* 路由与 ENABLE_V3_RING 降级守卫
│   ├── src/features.py         # 19 维作答前防泄漏特征引擎（与离线导出 100% 同源）
│   └── tests/                  # v2 兼容测试、v3 彩虹环与 7 级策略集成测试、防泄漏与延迟测试
├── ml/                         # Orange 3.41.0 建模工作流、模型与匿名真实数据集
│   ├── review_risk.ows         # 现役 18 节点多视图 Orange 工作流
│   ├── review_model.pkcls      # Platt Sigmoid 校准朴素贝叶斯正式导出模型（review-risk-v2）
│   └── v3/                     # review_now.ows、retention_24h.ows、evaluate_v3.py、manifest_*.json
├── pb_migrations/              # PocketBase v0.40.4 基础与 v3 增量迁移脚本
├── scripts/                    # 56 题库导入、跨端一致性校验、统一验收入口 scripts/v3/run.py
└── docs/v3/                    # api-contract、model-comparison、deploy-and-rollback、screenshot-guide、录屏逐字稿
```

---

## 快速开始

### 1. Android 手机直接体验（推荐）

1. 前往 **[Releases `v3.0.0`](https://github.com/Eliminatorttzw/CueLearn-Android/releases/tag/v3.0.0)** 下载并安装 `CueLearn-Android-v3.0-Spectrum.apk`（支持直接覆盖升级 v2.0）；
2. 将同页面的 `cuelearn_demo_context.mp4` 与 `cuelearn_demo_context.srt` 传至手机本地存储；
3. 打开 App 注册/登录账号，在「学习」页导入视频与字幕并点词收藏，返回「今日」页体验四段彩虹环、无提示首答与 7 级 AI 动态教学干预闭环。

### 2. 一键验收入口（统一 CLI）

```bash
# 环境与工具链自检
python scripts/v3/run.py doctor

# 运行全套验收（UI 对比度与彩虹环单测 + 防泄漏/延迟测试 + 真实 PocketBase 合约测试 + 双目标评估 + 黄金样例校验）
python scripts/v3/run.py report
```

### 3. 本地启动后端与推理服务

> 推荐锁定一致的建模与推理环境：**Python `3.13.18` · Orange3 `3.41.0` · scikit-learn `1.7.2` · NumPy `2.3.5` · PocketBase `0.40.4`**

```bash
# 1. 启动 PocketBase（自动执行 v2 + v3 增量迁移建表与权限隔离）
pocketbase serve --http=127.0.0.1:18090 --dir=./pb_data --migrationsDir=./pb_migrations

# 2. 创建超级管理员并导入 56 道审核题库
pocketbase superuser upsert admin@cuelearn.local "<your-admin-password>" --dir=./pb_data
export PB_ADMIN_PASSWORD="<your-admin-password>"
python scripts/seed_course_data.py --pb-url http://127.0.0.1:18090

# 3. 启动 FastAPI 推理与 v3 彩虹环服务
cd services/inference
export PB_URL=http://127.0.0.1:18090
export PB_ADMIN_EMAIL=admin@cuelearn.local
export PB_ADMIN_PASSWORD="<your-admin-password>"
export MODEL_PKCLS_PATH=../../ml/review_model.pkcls
export MODEL_META_PATH=../../ml/model_meta.json
export ENABLE_V3_RING=1
export ENABLE_V3_POLICY=1
uvicorn --factory src.main:get_asgi_app --host 127.0.0.1 --port 18000
```

---

## 开源许可与致谢

本项目以 **[GNU AGPLv3](LICENSE)** 协议开源，详细第三方组件与版权声明见 [OPEN_SOURCE_USAGE.md](OPEN_SOURCE_USAGE.md)：

- 灵感与课程前期架构承接自 [DashPlayer](https://github.com/solidSpoon/DashPlayer)（GNU AGPLv3）
- 离线英汉词典基于 [ECDICT](https://github.com/skywind3000/ECDICT) 常用词子集（MIT）
- 后端数据服务基于 [PocketBase](https://github.com/pocketbase/pocketbase)（MIT）
- 机器学习建模与可视化工作流基于 [Orange3](https://orangedatamining.com/)（GPLv3）
