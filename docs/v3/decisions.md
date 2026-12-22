# CueLearn Android v3 架构与工程决策记录（decisions.md）

> 起点仓库：`https://github.com/Eliminatorttzw/CueLearn-Android.git`  
> 起点 Commit SHA：`f4971b320bf05f4f77bb6774c49191e33dc17977`  
> 开发分支：`feat/cuelearn-v3`（隔离工作区：`D:\CueLearn-Final\CueLearn-Android-v3`）

## 1. 环境基线核查（P0）

| 工具 / 组件 | 实测版本 / 状态 | 说明 |
| --- | --- | --- |
| Git | `C:\Program Files\Git\cmd\git.exe` | 已创建独立开发分支 `feat/cuelearn-v3` |
| GitHub CLI (`gh`) | 已登录 `Eliminatorttzw`（`repo` 权限） | 经用户授权采用模式 B，验收通过后推送与发版 |
| Python / Orange3 | Python `3.13.18` · Orange3 `3.41.0` · scikit-learn `1.7.2` · NumPy `2.3.5` | 复用 D 盘隔离虚拟环境与 Orange3，不污染 C 盘 |
| PocketBase | `0.40.4`（`D:\CueLearn-Final\local-storage\bin\pocketbase.exe`） | 临时本地测试实例与上海 ECS 版本完全一致 |
| Node / npm | Expo SDK `58.1.2` · React Native `0.88.2` · React `19.3.0` | 新增 `react-native-svg` 与 `vitest` / Jest 轻量测试，移除仅服务于 Liquid Glass 的 `expo-blur` 与 `expo-linear-gradient` |
| Android 构建 | 本机无 `ANDROID_HOME` / `adb`；已获用户明确授权使用 **Expo EAS Cloud Build**（账号 `eliminatorttzw`） | `scripts/v3/run.py build-android --profile eas` 负责云端签发可安装 v3 APK，`--profile local` 在缺 SDK 时显式回报环境缺口 |

## 2. 关键技术与产品决策

1. **视觉体系彻底重建（「光谱书签」原创设计）**
   - 严格遵循第 2.1 节：参考 Apple「健身」的摘要、按日回看、趋势与完成反馈层次，但完全不复制原版同心三环或图标；采用**单条四段光谱学习环**（`SpectrumLoop`，直径 `216 dp`、轨宽 `18 dp`，由 `react-native-svg` 逐弧段精确插值绘制，避免线性渐变在圆周上的畸变与 360° 起终点重合）。
   - 深浅双主题首装跟随系统（`app.json` `userInterfaceStyle: "automatic"`），支持在「我的」页切换 `跟随系统 / 深色 / 浅色`；深色 `#10131B` + 内容面 `#1B2130` + 薄荷青主操作 `#76E4CC`；浅色 `#F5F6FA` + 白色内容面 + 深青主操作 `#006B5F`。
   - 彻底删除 `LiquidGlass.tsx`、折射光斑、毛玻璃模糊与漂浮胶囊底栏，切换为实色固定四栏底栏（**今日 / 学习 / 词本 / 我的**）。
2. **PocketBase 增量迁移与零破坏兼容**
   - 新增 `pb_migrations/202612220000_v3_adaptive_ring.js`，在保留原有 `vocabulary_items`、`word_contexts`、`review_events`、`course_questions`、`study_behaviors`、`review_rounds` 全部结构与真实历史数据基础上，新增 9 张 v3 业务与快照集合，并在 `course_questions` 上增量扩展元数据字段与 `recheck` 阶段。
   - 针对 PocketBase 数值字段默认 `0` 的特性，所有可空概率/标签（如 `y24`、`probability`）均配对持久化布尔标记 `has_label` / `has_probability`，在 FastAPI 层精确还原 `None`，绝不将未回访或证据不足误记为 `0` 或答错。
3. **双目标 Orange3 建模与严格启用门槛**
   - 完整保留 `ml/review_risk.ows` 与 `ml/review_model.pkcls`（v2 19 维 Platt 校准贝叶斯，实测留组 `Acc=0.7412 / AUC=0.7422 / F1=0.6667 / Brier=0.1980`）。
   - 新增 `ml/v3/review_now.ows`（目标 A）与 `ml/v3/retention_24h.ows`（目标 B），严格按第 4.3 节执行外层留一学习者 + 内层嵌套 Platt 校准 + 全局时间滚动回测。
   - 目标 A 仅在留组与时间验证 Brier 均优于重跑的 v2 基线且至少绝对下降 `0.01`、召回不下降超 `0.03` 时自动提名为候选切换；否则诚实保留 v2 现役模型。
   - 目标 B（次日保持率）因当前仓库仅含 5 人 / 85 条无回访锚点历史记录，严格输出 `INSUFFICIENT_DATA`，绝不生成伪模型，前端透明展示“正在积累次日复测记录”与距离启用门槛（30 人 / 300 条成熟标签）的进度。
4. **2C2G 上海 ECS 兼容热部署与快速回滚**
   - 保留全部 v2 `/ai/review/*` 端点与响应契约；`/ai/v3/*` 共享同进程 PocketBase JWT 自愈客户端与缓存模型实例，首页采用按账户与时间桶隔离的批量风险快照缓存，杜绝 N+1 推理请求，确保 ECS 内存稳控在 `768 MiB` 上限以内。
   - 上线前完整备份 `/var/lib/cuelearn/pb_data`、`/opt/cuelearn/inference/src` 与 `/opt/cuelearn/models` 至 `/opt/cuelearn/backups/v2/`，任何异常均可 10 秒内回退。
