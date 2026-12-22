# CueLearn v3 API 契约与兼容说明（api-contract.md）

> 统一代理入口：`http://8.153.177.51:18080`（Nginx 根路径 `/` → PocketBase `127.0.0.1:18090`，`/ai/` → FastAPI `127.0.0.1:18000`）  
> 向下兼容性：**100% 保留全部 v2 接口**（`/ai/health`、`/ai/review/start`、`/ai/review/submit`、`/ai/review/followup`、`/ai/review/predict`、`/ai/debug/parity-check`），旧版 v2.0 APK 可继续运行。

## 1. v3 新增端点一览

| 方法与路径 | 鉴权 | 核心行为与幂等/安全约束 |
| --- | --- | --- |
| `POST /ai/v3/plans/today` | Bearer Token | 首次幂等建日计划（`(owner, local_date)` 唯一约束防双设备并发）；`rebalance=true` 需匹配 `expected_plan_version`，冲突返回 `409`。 |
| `GET /ai/v3/me/summary?date=&timezone=` | Bearer Token | 只读返回当日或历史快照：四段进度及精确弧度（`start_deg / span_deg / fill_deg`）、总进度、去重优先词数、隔离的双目标风险覆盖（`now` 与 `retention_24h`）、下一主动作与 `summary_version`。不新建轮次、不增加查词或学习时长。 |
| `GET /ai/v3/me/trends?days=7\|30` | Bearer Token | 按用户当地自然日返回 7 天或 30 天序列及区间真实分子分母（完成率、独立首答率、迁移率、24h 保持率），分母为 0 返回 `null` 绝不填 `0`。 |
| `GET /ai/v3/me/tasks?date=&kind=` | Bearer Token | 按日期与可选区段（`review / context / transfer / recheck`）返回计划项、已完成项、额外项与超出当日目标的到期回访。 |
| `GET /ai/v3/me/priority-words?date=` | Bearer Token | 分页返回去重优先复习词，含 `reason_codes`、`evidence`、以及独立的 `now` 与 `retention_24h` 预测明细对象。 |
| `POST /ai/v3/review/start` | Bearer Token | 校验词条与任务归属（越权 `403`），冻结 19 维特征与即时风险快照，下发脱敏题面（不含 `answer_index` 与解析）。 |
| `POST /ai/v3/review/submit` | Bearer Token | 服务端判分、按 7 级策略生成反馈与替代动作、幂等核销任务（每项至多一次；相同 `client_event_id` 改答案返回 `409`）、安排或结算 24h 回访锚点、递增 `summary_version`。 |
| `POST /ai/v3/review/followup` | Bearer Token | 记录用户实际采纳动作、巩固/迁移题判分与三档自评，同步更新汇总快照与再暴露状态。 |
| `POST /ai/v3/events/batch` | Bearer Token | 批量幂等接收扩展事件并逐条回执；拒绝客户端提交 `p_error / is_correct / owner` 等服务端字段；尊重用户 `allow_research_events` 开关。 |
| `GET / PATCH /ai/v3/me/preferences` | Bearer Token | 读取与更新每日目标（3–20 项，默认次日生效，可选 `apply_goal_today=true` 重排）、时区、深浅主题、减少动态效果及可选研究/训练授权。 |

## 2. 状态码约定

- `200`：正常响应或安全幂等重放（`duplicate_submit: true`）。
- `401`：缺少或无效的用户 PocketBase 登录 Token。
- `403 / 404`：跨账号越权访问他人词条/任务/轮次，或资源不存在。
- `409`：计划版本冲突或相同幂等键提交了不同答案内容。
- `422`：非法请求参数（如 `days` 非 7/30、`daily_goal` 超出 3–20）。
- `503`：v3 功能通过 `ENABLE_V3_RING=0` 降级关闭或 PocketBase 暂不可用。
