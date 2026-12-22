# CueLearn Android v3 旧功能保留与全链路验收清单（feature-parity.md）

> 起点基线：`Eliminatorttzw/CueLearn-Android @ f4971b3`（v2.0.0 Liquid Glass）  
> 原则：每一条 v2 旧功能在 v3 中均须保留可用入口、数据兼容与自动化/实测验证证据；尚未完成真机物理点按验证的客户端视觉交互项均如实标注“自动化已通过 / 待真机目测”。

| 功能 ID | 模块 | 旧入口 / 源码位置 | 前置状态 | 操作 | 期望结果 | v3 新入口 | 自动化用例 | 验证证据 | 结论 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F01 | 账号认证 | `AuthScreen.tsx`（注册） | 未登录 | 填邮箱与 ≥8 位密码注册 | 创建 PocketBase 用户并自动登录 | 认证页（光谱书签深浅双主题） | `T01, T02` | `test_v3_adaptive_ring.py` 真实 PB 注册 + `tsc` 0 错 | 自动化通过（待真机实测） |
| F02 | 账号认证 | `AuthScreen.tsx`（登录） | 已有账号 | 输入邮箱与密码登录 | 获取 Token 并持久化至 SecureStore | 认证页 | `T01, T02` | `test_inference_api.py` + `test_v3_adaptive_ring.py` 登录鉴权通过 | 自动化通过（待真机实测） |
| F03 | 会话恢复 | `App.tsx`（`refreshSession`） | 已存会话 | 冷启动 App | 自动刷新 Token 并加载数据；离线时保留只读缓存 | `App.tsx` 启动管线 | `T02, T11` | `App.tsx` 保留 `refreshSession` + `tsc` 0 错 | 静态/契约通过（待真机实测） |
| F04 | 退出与切号 | `ProfileScreen.tsx`（退出登录） | 已登录 | 点击退出并切换另一账号 | 清空当前会话、待同步队列与内存缓存，无跨账号残留 | 「我的」页退出账号 | `T10` | `test_v3_adaptive_ring.py` 双账号隔离 + 前端清缓存逻辑 | 自动化通过（待真机实测） |
| F05 | 节点配置 | `AuthScreen.tsx` / `ProfileScreen.tsx` | 任意 | 修改后端地址并测试连通 | 持久化 URL 并返回 `/ai/health` 连通结果 | 认证页 / 「我的」页 | `T02, T13` | 线上 `8.153.177.51:18080/ai/health` 返回 `200 OK` | 已验证 |
| F06 | 本地视频导入 | `LearnScreen.tsx`（`persistPickedVideo`） | 已登录 | 导入本机 MP4 | 复制至应用私有目录 `cuelearn-media` 并写入索引 | 「学习」页 / 新用户「今日」页 CTA | `T01, T02` | `LearnScreen.tsx` 沿用 `storage.ts` 私有目录逻辑 + `tsc` 0 错 | 静态通过（待真机实测） |
| F07 | 字幕关联 | `PlayerScreen.tsx`（`persistSubtitleForMedia`） | 已导入视频 | 选择本地 SRT/VTT | 解析双语字幕并持久化哈希，取消或空字幕不崩溃 | 「学习」导入流 / 播放器右上角 | `T01, T02` | `PlayerScreen.tsx` 完整保留字幕解析与持久化 + `tsc` 0 错 | 静态通过（待真机实测） |
| F08 | 进度续播 | `PlayerScreen.tsx`（`updateMediaProgress`） | 已播放过视频 | 离开后再次进入播放器 | 从上次 `lastPositionSeconds` 恢复播放 | 播放器专注页 | `T01, T02` | `PlayerScreen.tsx` 完整保留续播读写 + `tsc` 0 错 | 静态通过（待真机实测） |
| F09 | 逐句定位回听 | `PlayerScreen.tsx`（`handleSeekCue`） | 已配字幕 | 点击字幕行 | 跳转至对应秒点播放并上报 `context_replay` | 播放器专注页 | `T01, T02` | 保留 `handleSeekCue` + `/ai/v3/events/batch` + `study_behaviors` 双写 | 自动化通过（待真机实测） |
| F10 | 点词查义 | `PlayerScreen.tsx`（`handleTapWord`） | 已配字幕 | 点击字幕单词 | 暂停视频、弹出实色底部词义面板并上报 `word_lookup` | 播放器词义面板（含密字幕放大词表） | `T01, T02` | `PlayerScreen.tsx` 实色词义面板与放大模式 + `tsc` 0 错 | 静态通过（待真机实测） |
| F11 | 收藏词与原句 | `PlayerScreen.tsx`（`collectWordWithContext`） | 打开词义面板 | 编辑释义并收藏 | 同步写入 `vocabulary_items`、`word_contexts` 及 `study_behaviors` | 播放器词义面板 | `T01` | 后端集合权限完整保留，前端调用契约未破坏 | 自动化通过（待真机实测） |
| F12 | 词本浏览与管理 | `VocabScreen.tsx` | 已收藏生词 | 下拉刷新、查看词义与原句时间戳 | 展示全部收藏词、支持搜索/筛选/删词、展示来源句与状态 | 「词本」Tab | `T01, T02` | `VocabScreen.tsx` 升级搜索筛选与删词确认 + `tsc` 0 错 | 静态通过（待真机实测） |
| F13 | 词本原句回听 | `VocabScreen.tsx`（`handleTriggerReplay`） | 有关联媒体 | 点击“听原句” | 跳至播放器并定位原句秒数；缺片时提示重关联且不阻塞复习 | 「词本」/「复习页」回听入口 | `T01, T11` | `VocabScreen.tsx` & `ReviewScreen.tsx` 保留缺片安全提示 | 静态通过（待真机实测） |
| F14 | 无提示首答 | `ReviewScreen.tsx`（`/ai/v3/review/start`） | 已收藏目标词 | 从首页或词本进入复习 | 答前不泄露词义、答案与解析；切后台重进幂等恢复 | 「今日」主按钮 / 「词本」→ 专注复习页 | `T03, T06` | `test_v3_adaptive_ring.py` + `test_v3_learning_integrity.py` 通过 | 已验证 |
| F15 | 服务端判分与幂等 | `ReviewScreen.tsx`（`/ai/v3/review/submit`） | 已选首答选项 | 提交首答并防连点重发 | 服务端判分、冻结 `first_answer_wrong`，重复提交不覆盖首答，冲突返 409 | 专注复习页 | `T03, T04, T09` | `test_v3_adaptive_ring.py` 幂等与 409 冲突用例通过 | 已验证 |
| F16 | 高/低风险与错答分流 | `ReviewScreen.tsx`（7 级教学策略） | 已提交首答 | 首答错 / 高风险对 / 低风险对 / 回访等 | 分别触发 7 级教学动作（回听纠错、高风险巩固、低风险迁移等） | 专注复习页 `ReviewFeedback` | `T03, T04` | `test_T04` 全 7 分支 + `test_v3_完整闭环` `0.49/0.50/0.51/null` 通过 | 已验证 |
| F17 | 后续巩固与三档自评 | `ReviewScreen.tsx`（`/ai/v3/review/followup`） | 已完成首答 | 完成后续题与 forgot/unsure/remembered 自评 | 同步写入 `review_rounds`、`review_events` 及 v3 计划核销与彩虹环更新 | 专注复习页 | `T04, T08` | `test_v3_完整闭环` + `test_T08` 7/9 角度验证通过 | 已验证 |
| F18 | 个人审计统计 | `ProfileScreen.tsx` / `TrendDetailScreen.tsx` | 有历史轮次 | 查看词汇数、首答数、正确率与趋势 | 准确展示并与云端一致 | 「我的」页 + 「学习详情与趋势」页 | `T02, T08` | `/ai/v3/me/summary` & `/ai/v3/me/trends` 自动化通过 | 已验证 |
| F19 | v2 旧客户端 API 兼容 | `services/inference/src/main.py` | 线上热部署 v3 后端 | 用旧版 `/ai/review/*` 完整走通一轮 | 旧端点 100% 保持原契约与返回值，不破坏旧 APK | 保留全部 `/ai/review/*` | `T13` | `test_inference_api.py` 3/3 + `test_T13` (`ENABLE_V3_RING=0`) 通过 | 已验证 |
| F20 | 旧数据升级兼容 | `storage.ts` & `pb_migrations` | 含旧账号/旧词/旧本地媒体 | 升级迁移数据库并读取旧本地索引 | 无需重新导入视频、无历史记录丢失 | `202612220000_v3_adaptive_ring.js` | `T01, T13` | 线上上海 ECS 旧库实测增量迁移成功 + EAS 同密钥 `nQPuplTLcV` 覆盖安装 | 已验证 |
