<div align="center">

# CueLearn Android

**基于 19 维学习行为预测与 Platt 概率校准的英语视频词汇自适应复习 App**

*iOS 26 亮色 Liquid Glass 液态玻璃交互 · 视频留本地、行为上云 · Orange3 机器学习闭环*

[![Release](https://img.shields.io/badge/Release-v2.0.0_LiquidGlass-0088FF?style=for-the-badge&logo=android&logoColor=white)](https://github.com/Eliminatorttzw/CueLearn-Android/releases/tag/v2.0.0)
[![React Native](https://img.shields.io/badge/React_Native-Expo_SDK_58-000020?style=for-the-badge&logo=expo&logoColor=white)](#快速开始)
[![FastAPI](https://img.shields.io/badge/FastAPI-19--Dim_Inference-009688?style=for-the-badge&logo=fastapi&logoColor=white)](#机器学习与-orange-建模)
[![PocketBase](https://img.shields.io/badge/PocketBase-v0.40.4-B8DBE4?style=for-the-badge&logo=pocketbase&logoColor=1A1A1A)](#后端数据设计与实时入库)
[![Orange3](https://img.shields.io/badge/Orange3-3.41.0_ML-FF8C00?style=for-the-badge)](#机器学习与-orange-建模)
[![License](https://img.shields.io/badge/License-AGPLv3-34C759?style=for-the-badge)](LICENSE)

<br />

[立即下载 Android APK (v2.0.0)](https://github.com/Eliminatorttzw/CueLearn-Android/releases/tag/v2.0.0) · [界面预览](#应用界面预览liquid-glass-视觉体系) · [系统架构](#系统架构与闭环流程) · [19 维 ML 模型](#机器学习与-orange-建模) · [快速部署](#快速开始)

</div>

---

## 项目简介

许多英语学习者习惯通过观看英文短视频练习听力与积累词汇，但在真实复习中普遍面临**“原句里能认出、换个新语境就卡壳”**的迁移盲区。仅凭收藏次数或主观“记得/模糊”自评，既难发现隐性遗忘风险，也无法决定下一步该回听原句巩固还是进入新语境迁移训练。

**CueLearn Android** 面向这一教育痛点，完整打通了 **“Android 移动端行为采集 → PocketBase 云端持久化 → Orange3 19 维零泄漏建模 → FastAPI 在线校准推理 → App 动态教学干预”** 的数据驱动智能教育闭环：

- **视频留本地，行为结构化上云**：完整音视频与双语字幕始终保存在手机应用私有目录，秒级原句回听且零视频流量消耗；仅将查词、回听、停留时长、原句快照与无提示首答记录同步至云端。
- **先无提示首答，再动态推送教学分支**：后端在每轮复习开始时冻结 19 维作答前行为特征并调用 Orange `.pkcls` 实时预测首答出错风险 `p_error`。首答完成后，根据客观判分与校准风险自动呈现三类干预：
  - **首答出错** → 红色玻璃卡错因解析 + 一键回听收藏原句 + 巩固题；
  - **首答正确但高遗忘风险（`p_error ≥ 0.50`）** → 橙色玻璃卡预警“答对了，但仍有遗忘风险”，推荐回听原句再巩固；
  - **首答正确且低遗忘风险（`p_error < 0.50`）** → 绿色玻璃卡肯定“掌握稳固”，直接推送新语境迁移挑战题。
- **前后端契约解耦，支持零客户端热更新**：模型从 v1（9 维浅层树）升级至 v2（19 维 Platt 概率校准朴素贝叶斯）时，仅热更新服务端 `.pkcls` 与推理模块，手机端现有 APK 无需重装即可无缝切换至新版预测能力。

---

## 安装包下载（GitHub Releases）

> 由于 Android 签名安装包体积为 **68.66 MB**（超过 Git 仓库常规建议体积），已统一托管于 **[GitHub Releases `v2.0.0`](https://github.com/Eliminatorttzw/CueLearn-Android/releases/tag/v2.0.0)** 提供高速直链下载：

| 发行附件 | 体积 | 说明 | 下载链接 |
| --- | ---: | --- | --- |
| `CueLearn-Android-v2.0-LiquidGlass.apk` | 68.66 MB | 独立可安装 Android 签名 APK（iOS 26 亮色 Liquid Glass 版，`com.cuelearn.mobile`） | [点击下载 APK](https://github.com/Eliminatorttzw/CueLearn-Android/releases/download/v2.0.0/CueLearn-Android-v2.0-LiquidGlass.apk) |
| `cuelearn_demo_context.mp4` | 1.98 MB | 配套英语语境示范短片（导入 App 即可体验点词查词与原句回听） | [下载示范视频](https://github.com/Eliminatorttzw/CueLearn-Android/releases/download/v2.0.0/cuelearn_demo_context.mp4) |
| `cuelearn_demo_context.srt` | 1.4 KB | 示范短片对应中英双语逐句字幕文件 | [下载双语字幕](https://github.com/Eliminatorttzw/CueLearn-Android/releases/download/v2.0.0/cuelearn_demo_context.srt) |

---

## 应用界面预览（Liquid Glass 视觉体系）

移动端全面采用 **Apple iOS 26 亮色系统色板**（`systemBlue #0088FF`、`systemGreen #34C759`、`systemOrange #FF9500`、`systemRed #FF3B30`、浅灰基底 `#F2F2F7`）与 **Liquid Glass** 液态玻璃材质设计语言，封装统一磨砂高光卡片、环境折射背景与底部悬浮玻璃胶囊导航栏。

### 1. 学习首页与本地视频点词收藏

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/01_app_home.jpg" width="260" alt="Liquid Glass 学习首页" /><br />
      <sub><b>图 1</b> · Liquid Glass “学习”首页、今日自适应复习入口与底部悬浮胶囊底栏</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/02_app_player_wordcard.jpg" width="260" alt="本地视频播放与点词查词抽屉" /><br />
      <sub><b>图 2</b> · 本机视频播放、双语逐句字幕点词查词与带时间戳原句收藏（<code>coherent</code>）</sub>
    </td>
  </tr>
</table>

### 2. AI 实时预测驱动的三分支自适应复习反馈

下方左图与中图针对**完全相同的单词（`coherent`）**，两名学习者均在无提示首答中选对答案 `B`；系统仅依据其在 PocketBase 中沉淀的真实行为特征差异，经 Orange 模型实时推理后动态切换截然不同的教学支持策略：

<table>
  <tr>
    <td align="center" width="33%">
      <img src="docs/images/04_ai_high_risk_replay.jpg" width="215" alt="首答正确但高遗忘风险" /><br />
      <sub><b>高风险预警分支</b><br />首答正确但 <code>p_error ≥ 0.50</code><br />橙色玻璃卡推荐回听原句巩固</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/images/05_ai_low_risk_transfer.jpg" width="215" alt="首答正确且低风险迁移挑战" /><br />
      <sub><b>低风险迁移分支</b><br />首答正确且 <code>p_error &lt; 0.50</code><br />绿色玻璃卡直通新语境挑战</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/images/06_ai_first_wrong.jpg" width="215" alt="首答错误纠错分支" /><br />
      <sub><b>首答错误纠错分支</b><br />服务端判分 <code>first_answer_wrong=1</code><br />红色玻璃卡展示解析 + 00:05 回听</sub>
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
    A["Android App\n(React Native · Liquid Glass)"] -- "1. 查词/回听/收藏\n(仅结构化记录)" --> B["Nginx 反向代理\n(:18080)"]
    B -- "/" --> C["PocketBase v0.40.4\n(认证 · owner 隔离存储)"]
    A -- "2. POST /ai/review/start\nPOST /ai/review/submit" --> B
    B -- "/ai/" --> D["FastAPI 推理服务\n(19维防泄漏特征 + 服务端判分)"]
    D <--> C
    E["Orange3 3.41.0 离线建模\n(18节点 .ows · 留组CV)"] -- "导出 review_model.pkcls\n热更新上线" --> D
    D -- "3. p_error + 动态教学策略\n(replay_context / transfer_challenge)" --> A
```

---

## 后端数据设计与实时入库

后端基于 **PocketBase v0.40.4**，通过 `pb_migrations/` 自动初始化集合与细粒度权限规则：

| 集合名称 | 核心字段 | 安全与幂等约束 | 用途 |
| --- | --- | --- | --- |
| `vocabulary_items` / `word_contexts` | `owner`, `word`, `meaning`, `media_key`, `start_seconds`, `end_seconds`, `sentence` | `owner = @request.auth.id` 严格隔离；`(owner, word)` 唯一 | 保存学生生词、收藏原句快照与本机定位秒数 |
| `study_behaviors` | `owner`, `word_item`, `word`, `event_type`, `duration_ms`, `client_event_id`, `occurred_at` | `owner` 隔离；`(owner, client_event_id)` 幂等去重 | 实时采集查词、原句回听与有效学习停留行为 |
| `course_questions` | `word`, `stage`, `item_version`, `difficulty_level`, `prompt`, `options`, `answer_index`, `explanation` | `listRule / viewRule = null`（仅服务端可读，防抓包） | 存放 8 个核心词 × 4 阶段共 32 道审核题目与解析 |
| `review_rounds` | `owner`, `round_id`, `word_item`, `started_at`, `feature_snapshot(19维)`, `first_answer_wrong`, `model_version`, `p_error`, `recommended_action` | 普通用户仅可读本人记录；`round_id` 唯一；FastAPI 服务端校验写入 | 全链路学习与 AI 预测审计记录 |

<p align="center">
  <img src="docs/images/03_pb_review_rounds.png" width="90%" alt="PocketBase review_rounds 实时入库记录" /><br />
  <sub><b>图 3</b> · PocketBase 管理后台 <code>review_rounds</code> 实时入库记录（与上方三分支真机截屏 <code>round_id</code> 一一对应）</sub>
</p>

---

## 机器学习与 Orange 建模

### 1. 19 维作答前零泄漏特征体系（100% 训推同源）

所有特征均严格截断于单轮复习开始时间 `started_at` 之前（本轮答题耗时、本轮判分与答后自评绝不入模），且离线导出脚本 `scripts/export_training_csv.py` 直接调用线上 `services/inference/src/features.py` 的统一计算函数：

| 特征维度 | 特征列名 | 教育学含义 |
| --- | --- | --- |
| **基础复习与遗忘衰减** | `prior_review_count`、`hours_since_last_review`、`log_hours_since_last_review`、`est_retrievability`、`prior_unaided_count`、`prior_unaided_accuracy`、`prior_consecutive_correct` | 刻画跨轮复习频次、对数复习间隔、艾宾浩斯指数估计保持率 `exp(-Δt/S)` 与连续答对巩固深度 |
| **元认知与近期表现** | `last_rating`、`last_first_answer_wrong`、`metacognition_gap` | 对比上次主观自信度（`forgot/unsure/remembered`）与客观对错，量化“觉得记得却答错”的元认知盲区 |
| **学习者跨词动态画像** | `learner_global_accuracy`、`learner_total_rounds`、`learner_recent_3_wrong_rate` | 聚合学生本轮前全词表历史正确率、累计轮次与近 3 轮波动，缓解首次复习新词时的冷启动辨识难题 |
| **作答前行为与语境** | `pre_word_lookup_count`、`pre_context_replay_count`、`lookup_to_replay_ratio`、`pre_study_seconds`、`word_difficulty_level`、`context_sentence_word_count` | 区分浅层查词依赖与深层原句回听投入，结合词条难度与原句词数评估迁移负荷 |

### 2. 10 组模型留组交叉验证实测（Real Data：`n = 85`，5 名真实学习者）

严格按照脱敏学生分组 `learner_group`（`S01–S05`）执行留组交叉验证（Leave-One-Learner-Out CV，同一学生样本绝不跨越训练集与验证集）：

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
| **Calibrated Naive Bayes (Platt Sigmoid) ★** | **0.7412** | **0.7422** | **0.6286** | **0.7097** | **0.6667** | **0.1980** | **41 / 13 / 9 / 22** |

> **关键发现**：
> 1. 较 v1 9 维浅层树，v2 19 维 Platt 校准贝叶斯在同批真实数据上实现 **Accuracy `+16.47 pp`**、**AUC `+0.1224`**、**答错类 F1 `+0.2122`**，同时 **Brier Score 降低 `29.2%`** 至全场最低 `0.1980`。
> 2. 经 `scripts/verify_model_parity.py` 跨平台实测，Windows Orange3 3.41.0 导出的 `ml/review_model.pkcls` 热部署到 Linux FastAPI 后，10 条黄金样例在线推理最大绝对误差为 **`0.00e+00`**（严格 `< 1e-6`）。

### 3. 特征排序、ROC 对比与概率校准可视化

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/ml_feature_rank.png" width="100%" alt="19 维特征重要性排序" /><br />
      <sub><b>图 4</b> · 19 维特征 Orange InfoGain 排序（蓝色为 v2 新增认知/画像特征）</sub>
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
  <img src="docs/images/07_orange_workflow.png" width="88%" alt="Orange 可视化建模工作流" /><br />
  <sub><b>图 7</b> · Orange 3.41.0 可视化建模画布示意图（新版 <code>ml/review_risk.ows</code> 已扩展为 18 节点多视图工作流，含 Rank、9 学习器 + Stacking、ROC 与 Calibration Plot，纯相对路径 0 报错打开）</sub>
</p>

---

## 目录结构

```text
CueLearn-Android/
├── frontend/mobile/            # React Native + Expo SDK 58 Android 客户端（iOS 26 Liquid Glass UI）
│   ├── src/components/         # LiquidGlass.tsx、FloatingTabBar 等液态玻璃组件
│   ├── src/screens/            # LearnScreen、PlayerScreen、VocabScreen、ReviewScreen、ProfileScreen
│   ├── src/services/           # PocketBase & FastAPI 统一 API 客户端、本地媒体与词典服务
│   └── plugins/                # Expo Config Plugin（注入 Android network_security_config）
├── services/inference/         # FastAPI 在线特征计算与 Orange .pkcls 推理服务
│   ├── src/features.py         # 19 维作答前防泄漏特征引擎（与离线导出共用）
│   ├── src/predictor.py        # Orange .pkcls 动态类别列解析与推理封装
│   ├── src/pb_client.py        # PocketBase 超级管理员客户端（含 JWT 过期提前续期与自愈重试）
│   ├── src/main.py             # /ai/health, /ai/review/start, /submit, /followup, /predict
│   └── tests/                  # 真实 PocketBase 集成测试 + 19 维黄金样例一致性测试
├── ml/                         # Orange 3.41.0 建模工作流、模型与匿名真实数据集
│   ├── review_risk.ows         # 18 节点多视图 Orange 工作流（相对路径加载 data/real_learning_data.csv）
│   ├── review_model.pkcls      # Platt Sigmoid 校准朴素贝叶斯正式导出模型（review-risk-v2）
│   ├── data/                   # 85 条 19 维匿名真实学习数据 CSV 与数据统计摘要
│   ├── model_meta.json         # 模型版本、19 维特征契约、阈值与锁定环境版本
│   ├── golden_predictions.json # 10 条跨端一致性别对黄金样例
│   └── scripts/train_orange_model.py # 10 模型留组评估、消融、出图与 .ows 一键生成脚本
├── pb_migrations/              # PocketBase v0.40.4 数据库迁移与权限隔离脚本
├── deploy/                     # 云服务器 Nginx 反向代理、systemd 服务单元与一键部署脚本
├── scripts/                    # 题库导入、19 维 CSV 导出、跨端一致性校验与报告生成脚本
└── docs/images/                # README 架构图、真机截图与高清评估图表
```

---

## 快速开始

### 1. Android 手机直接体验（推荐）

1. 前往 **[Releases `v2.0.0`](https://github.com/Eliminatorttzw/CueLearn-Android/releases/tag/v2.0.0)** 下载并安装 `CueLearn-Android-v2.0-LiquidGlass.apk`；
2. 将同页面的 `cuelearn_demo_context.mp4` 与 `cuelearn_demo_context.srt` 传至手机本地存储；
3. 打开 App 注册/登录账号，在「学习」页导入视频与字幕，点击字幕生词收藏，前往「词本」体验无提示首答与 AI 动态干预闭环。

### 2. 本地启动后端与推理服务

> 推荐锁定一致的建模与推理环境：**Python `3.13.18` · Orange3 `3.41.0` · scikit-learn `1.7.2` · NumPy `2.3.5` · PocketBase `0.40.4`**

```bash
# 1. 启动 PocketBase（自动执行 pb_migrations/ 建表与权限隔离）
pocketbase serve --http=127.0.0.1:18090 --dir=./pb_data --migrationsDir=./pb_migrations

# 2. 创建超级管理员并导入 32 道课程诊断/巩固/迁移题库
pocketbase superuser upsert admin@cuelearn.local "<your-admin-password>" --dir=./pb_data
export PB_ADMIN_PASSWORD="<your-admin-password>"
python scripts/seed_course_data.py --pb-url http://127.0.0.1:18090

# 3. 启动 FastAPI 推理服务（加载 ml/review_model.pkcls）
cd services/inference
export PB_URL=http://127.0.0.1:18090
export PB_ADMIN_EMAIL=admin@cuelearn.local
export PB_ADMIN_PASSWORD="<your-admin-password>"
export MODEL_PKCLS_PATH=../../ml/review_model.pkcls
export MODEL_META_PATH=../../ml/model_meta.json
uvicorn --factory src.main:get_asgi_app --host 127.0.0.1 --port 18000
```

### 3. 复现 Orange 建模与跨端一致性校验

```bash
# 使用 Orange3 3.41.0 直接双击打开工作流（纯相对路径，无需修改 CSV 路径）
# ml/review_risk.ows

# 或通过脚本一键重跑 10 模型留组评估、导出 .pkcls / .ows 与 3 张高清图
python ml/scripts/train_orange_model.py \
  --input ml/data/real_learning_data.csv \
  --output-dir ml \
  --model-version review-risk-v2 \
  --data-source REAL_TRIAL_DATA \
  --charts-dir docs/images

# 核对 FastAPI 在线推理与本机 Orange 导出概率误差 < 1e-6
python scripts/verify_model_parity.py \
  --base-url http://127.0.0.1:18000 \
  --golden ml/golden_predictions.json
```

### 4. 本地开发 Android 客户端（Expo）

```bash
cd frontend/mobile
npm install
npx expo start
```

---

## 开源许可与致谢

本项目以 **[GNU AGPLv3](LICENSE)** 协议开源，详细第三方组件与版权声明见 [OPEN_SOURCE_USAGE.md](OPEN_SOURCE_USAGE.md)：

- 灵感与课程前期架构承接自 [DashPlayer](https://github.com/solidSpoon/DashPlayer)（GNU AGPLv3）
- 离线英汉词典基于 [ECDICT](https://github.com/skywind3000/ECDICT) 常用词子集（MIT）
- 后端数据服务基于 [PocketBase](https://github.com/pocketbase/pocketbase)（MIT）
- 机器学习建模与可视化工作流基于 [Orange3](https://orangedatamining.com/)（GPLv3）
