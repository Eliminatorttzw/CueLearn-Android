# CueLearn v3 课程题库覆盖矩阵（question-coverage.md）

> 种子脚本：`scripts/course_catalog.py` + `scripts/seed_course_data.py`（全量幂等写入 `course_questions`）  
> 兼容性：100% 保留原有 8 词 × 4 题（`diag_v1 / diag_v2 / cons_v1 / trans_v1`）共 32 道旧题的 ID、选项与答案索引；增量扩充至 **56 道审核通过题目**（每词 7 题），全面覆盖 7 级教学策略与 24h 独立复测。

| 核心目标词 | 难度 | 义项 `sense_id` | 独立诊断 (`diagnostic`) | 巩固/辨析 (`consolidation`) | 新语境迁移 (`transfer`) | 24h 独立复测 (`recheck`) | 总题数 | 审核状态 |
| --- | :---: | --- | --- | --- | --- | --- | :---: | :---: |
| `context` | L1 | `context_s1` | `diag_v1`, `diag_v2` | `cons_v1` (填空), `cons_v2` (辨析) | `trans_v1`, `trans_v2` | `recheck_v1` | 7 | `approved` |
| `retain` | L1 | `retain_s1` | `diag_v1`, `diag_v2` | `cons_v1` (填空), `cons_v2` (辨析) | `trans_v1`, `trans_v2` | `recheck_v1` | 7 | `approved` |
| `subtle` | L2 | `subtle_s1` | `diag_v1`, `diag_v2` | `cons_v1` (巩固), `cons_v2` (辨析) | `trans_v1`, `trans_v2` | `recheck_v1` | 7 | `approved` |
| `infer` | L2 | `infer_s1` | `diag_v1`, `diag_v2` | `cons_v1` (填空), `cons_v2` (辨析) | `trans_v1`, `trans_v2` | `recheck_v1` | 7 | `approved` |
| `coherent` | L2 | `coherent_s1` | `diag_v1`, `diag_v2` | `cons_v1` (巩固), `cons_v2` (辨析) | `trans_v1`, `trans_v2` | `recheck_v1` | 7 | `approved` |
| `ambiguous` | L3 | `ambiguous_s1` | `diag_v1`, `diag_v2` | `cons_v1` (巩固), `cons_v2` (辨析) | `trans_v1`, `trans_v2` | `recheck_v1` | 7 | `approved` |
| `pragmatic` | L3 | `pragmatic_s1` | `diag_v1`, `diag_v2` | `cons_v1` (巩固), `cons_v2` (辨析) | `trans_v1`, `trans_v2` | `recheck_v1` | 7 | `approved` |
| `resilient` | L3 | `resilient_s1` | `diag_v1`, `diag_v2` | `cons_v1` (巩固), `cons_v2` (辨析) | `trans_v1`, `trans_v2` | `recheck_v1` | 7 | `approved` |

- **防重复机制**：每道题持有唯一 `(word, stage, item_version)` 与独立 `context_id`，抽题时优先挑选本学习者尚未做过的版本，次日复测专用 `recheck_v1` 独立于首轮诊断题，防止词义记忆与新语境迁移混淆。
- **未入库自选生词**：保留本地查词、原句收藏、秒级回听与三档自评，在词本页清晰标注「暂无独立测验」，绝不进入客观得分或不可完成计划。
