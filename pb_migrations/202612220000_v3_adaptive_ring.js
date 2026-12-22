/**
 * CueLearn v3 增量集合迁移：彩虹学习环、7 级自适应教学、24h 延迟复测与双目标预测快照。
 *
 * 兼容性保证：
 * 1. 绝不删除或破坏任何 v1/v2 既有集合与字段，支持从空库或上海 ECS 现有生产库平滑升级。
 * 2. 所有用户业务表严格执行 owner = @request.auth.id 隔离；判分、核销、预测与日汇总仅允许服务端写入。
 * 3. 可空数值（如 y24 与 probability）统一配对 has_label / has_probability 布尔位，杜绝 0 与 null 混用。
 */
migrate((app) => {
    const users = app.findCollectionByNameOrId('users');
    const words = app.findCollectionByNameOrId('vocabulary_items');

    const ownerRules = {
        listRule: 'owner = @request.auth.id',
        viewRule: 'owner = @request.auth.id',
        createRule: '@request.auth.id != "" && @request.body.owner = @request.auth.id',
        updateRule: 'owner = @request.auth.id && (@request.body.owner:isset = false || @request.body.owner = @request.auth.id)',
        deleteRule: 'owner = @request.auth.id',
    };

    const serverWriteOwnerReadRules = {
        listRule: 'owner = @request.auth.id',
        viewRule: 'owner = @request.auth.id',
        createRule: null,
        updateRule: null,
        deleteRule: null,
    };

    // 1. 增量扩展 course_questions：支持 recheck 阶段与 v3 题库元数据（旧记录零影响）
    const courseQuestions = app.findCollectionByNameOrId('course_questions');
    const stageField = courseQuestions.fields.getByName('stage');
    if (stageField && Array.isArray(stageField.values) && !stageField.values.includes('recheck')) {
        stageField.values = [...stageField.values, 'recheck'];
    }
    const extraQuestionFields = [
        { name: 'sense_id', type: 'text' },
        { name: 'context_id', type: 'text' },
        { name: 'format', type: 'text' },
        { name: 'review_status', type: 'text' },
        { name: 'contrast_hint', type: 'text' },
        { name: 'expected_answer_text', type: 'text' },
    ];
    for (const f of extraQuestionFields) {
        if (!courseQuestions.fields.getByName(f.name)) {
            courseQuestions.fields.add(new Field(f));
        }
    }
    app.save(courseQuestions);

    // 2. 扩展学习事件表 learning_events_v3（幂等去重 + 服务端接收时间戳）
    const learningEvents = new Collection({
        type: 'base',
        name: 'learning_events_v3',
        ...serverWriteOwnerReadRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'word_item', type: 'relation', required: false, maxSelect: 1, collectionId: words.id, cascadeDelete: true },
            { name: 'word', type: 'text' },
            { name: 'round_id', type: 'text' },
            { name: 'task_id', type: 'text' },
            {
                name: 'event_type',
                type: 'select',
                required: true,
                maxSelect: 1,
                values: [
                    'word_lookup',
                    'context_replay',
                    'context_replay_completed',
                    'study_dwell',
                    'collect_word',
                    'hint_opened',
                    'exercise_skipped',
                    'recommendation_selected',
                ],
            },
            { name: 'duration_ms', type: 'number', min: 0 },
            { name: 'payload', type: 'json' },
            { name: 'client_event_id', type: 'text', required: true },
            { name: 'occurred_at', type: 'date', required: true },
            { name: 'received_at', type: 'date', required: true },
            { name: 'event_version', type: 'number', min: 1 },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_le_v3_dedup ON learning_events_v3 (owner, client_event_id)',
            'CREATE INDEX idx_le_v3_owner_time ON learning_events_v3 (owner, occurred_at)',
            'CREATE INDEX idx_le_v3_owner_word ON learning_events_v3 (owner, word_item, occurred_at)',
        ],
    });
    app.save(learningEvents);

    // 3. 细粒度复习作答事实表 review_attempts_v3（不覆盖首答，区分独立与辅助作答）
    const reviewAttempts = new Collection({
        type: 'base',
        name: 'review_attempts_v3',
        ...serverWriteOwnerReadRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'round_id', type: 'text', required: true },
            { name: 'task_id', type: 'text' },
            { name: 'word_item', type: 'relation', required: true, maxSelect: 1, collectionId: words.id, cascadeDelete: true },
            { name: 'word', type: 'text', required: true },
            { name: 'question_id', type: 'text' },
            { name: 'item_version', type: 'text', required: true },
            { name: 'format', type: 'text' },
            { name: 'context_id', type: 'text' },
            { name: 'stage', type: 'text', required: true },
            { name: 'attempt_no', type: 'number', min: 1 },
            { name: 'is_first_attempt', type: 'bool' },
            { name: 'used_hint', type: 'bool' },
            { name: 'is_independent', type: 'bool' },
            { name: 'is_correct', type: 'bool' },
            { name: 'selected_index', type: 'number' },
            { name: 'answer_text', type: 'text' },
            { name: 'response_ms', type: 'number', min: 0 },
            { name: 'pre_confidence', type: 'text' },
            { name: 'self_rating', type: 'text' },
            { name: 'client_event_id', type: 'text' },
            { name: 'occurred_at', type: 'date', required: true },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_ra_v3_unique ON review_attempts_v3 (owner, round_id, stage, attempt_no)',
            'CREATE INDEX idx_ra_v3_owner_word ON review_attempts_v3 (owner, word_item, occurred_at)',
        ],
    });
    app.save(reviewAttempts);

    // 4. 教学干预日志表 intervention_logs_v3（分别记录推荐动作与用户实际选择）
    const interventionLogs = new Collection({
        type: 'base',
        name: 'intervention_logs_v3',
        ...serverWriteOwnerReadRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'round_id', type: 'text', required: true },
            { name: 'decision_id', type: 'text', required: true },
            { name: 'word_item', type: 'relation', required: true, maxSelect: 1, collectionId: words.id, cascadeDelete: true },
            { name: 'policy_version', type: 'text', required: true },
            { name: 'branch_code', type: 'text', required: true },
            { name: 'recommended_action', type: 'text', required: true },
            { name: 'actual_action', type: 'text' },
            { name: 'alt_reason', type: 'text' },
            { name: 'evidence_codes', type: 'json' },
            { name: 'presented_at', type: 'date', required: true },
            { name: 'completed_at', type: 'date' },
            { name: 'followup_attempt_id', type: 'text' },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_il_v3_unique ON intervention_logs_v3 (owner, round_id, decision_id)',
        ],
    });
    app.save(interventionLogs);

    // 5. 延迟复测锚点与标签表 recheck_anchors_v3（支持 24h [20h, 32h) 与 7d 独立队列）
    const recheckAnchors = new Collection({
        type: 'base',
        name: 'recheck_anchors_v3',
        ...serverWriteOwnerReadRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'anchor_id', type: 'text', required: true },
            { name: 'word_item', type: 'relation', required: true, maxSelect: 1, collectionId: words.id, cascadeDelete: true },
            { name: 'word', type: 'text', required: true },
            { name: 'sense_id', type: 'text' },
            { name: 'horizon', type: 'select', required: true, maxSelect: 1, values: ['24h', '7d'] },
            { name: 'source_round_id', type: 'text', required: true },
            { name: 'source_item_version', type: 'text' },
            { name: 'source_difficulty', type: 'number' },
            { name: 'anchor_at', type: 'date', required: true },
            { name: 'window_start', type: 'date', required: true },
            { name: 'window_end', type: 'date', required: true },
            { name: 'mature_at', type: 'date', required: true },
            {
                name: 'status',
                type: 'select',
                required: true,
                maxSelect: 1,
                values: ['open', 'completed', 'reexposed', 'expired', 'invalidated'],
            },
            { name: 'reexposed', type: 'bool' },
            { name: 'recheck_round_id', type: 'text' },
            { name: 'recheck_answered_at', type: 'date' },
            { name: 'has_label', type: 'bool' },
            { name: 'y_value', type: 'number' },
            { name: 'unavailable_reason', type: 'text' },
            { name: 'prediction_snapshot_id', type: 'text' },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
            { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_rc_v3_anchor_horizon ON recheck_anchors_v3 (owner, anchor_id, horizon)',
            'CREATE INDEX idx_rc_v3_owner_status ON recheck_anchors_v3 (owner, status, window_end)',
        ],
    });
    app.save(recheckAnchors);

    // 6. 双目标预测快照表 prediction_snapshots_v3（隔离即时风险 A 与次日风险 B，支持只读预估）
    const predictionSnapshots = new Collection({
        type: 'base',
        name: 'prediction_snapshots_v3',
        ...serverWriteOwnerReadRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'target', type: 'select', required: true, maxSelect: 1, values: ['now', 'retention_24h'] },
            { name: 'word_item', type: 'relation', required: true, maxSelect: 1, collectionId: words.id, cascadeDelete: true },
            { name: 'word', type: 'text', required: true },
            { name: 'as_of', type: 'date', required: true },
            { name: 'valid_until', type: 'date' },
            { name: 'feature_version', type: 'text' },
            { name: 'feature_snapshot', type: 'json' },
            { name: 'has_probability', type: 'bool' },
            { name: 'probability', type: 'number' },
            { name: 'band', type: 'text' },
            { name: 'model_version', type: 'text' },
            { name: 'policy_version', type: 'text' },
            { name: 'threshold', type: 'number' },
            { name: 'evidence_level', type: 'text' },
            { name: 'unavailable_reason', type: 'text' },
            { name: 'is_readonly_preview', type: 'bool' },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        ],
        indexes: [
            'CREATE INDEX idx_ps_v3_lookup ON prediction_snapshots_v3 (owner, target, word_item, as_of)',
        ],
    });
    app.save(predictionSnapshots);

    // 7. 个人日计划表 daily_plans_v3（按 owner + local_date 幂等唯一，防双设备并发重复建计划）
    const dailyPlans = new Collection({
        type: 'base',
        name: 'daily_plans_v3',
        ...serverWriteOwnerReadRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'plan_id', type: 'text', required: true },
            { name: 'local_date', type: 'text', required: true },
            { name: 'timezone', type: 'text', required: true },
            { name: 'plan_version', type: 'number', min: 1 },
            { name: 'daily_goal', type: 'number', min: 0 },
            { name: 'segments_goal', type: 'json', required: true },
            { name: 'summary_version', type: 'number', min: 1 },
            { name: 'status', type: 'text', required: true },
            { name: 'revision_reason', type: 'text' },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
            { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_dp_v3_owner_date ON daily_plans_v3 (owner, local_date)',
            'CREATE UNIQUE INDEX idx_dp_v3_plan_id ON daily_plans_v3 (plan_id)',
        ],
    });
    app.save(dailyPlans);

    // 8. 日计划项与核销表 daily_plan_items_v3（稳定 task_id，每项至多核销一次）
    const dailyPlanItems = new Collection({
        type: 'base',
        name: 'daily_plan_items_v3',
        ...serverWriteOwnerReadRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'plan_id', type: 'text', required: true },
            { name: 'local_date', type: 'text', required: true },
            { name: 'plan_version', type: 'number', min: 1 },
            { name: 'task_id', type: 'text', required: true },
            { name: 'kind', type: 'select', required: true, maxSelect: 1, values: ['review', 'context', 'transfer', 'recheck'] },
            { name: 'word_item', type: 'relation', required: true, maxSelect: 1, collectionId: words.id, cascadeDelete: true },
            { name: 'word', type: 'text', required: true },
            { name: 'priority_rank', type: 'number' },
            { name: 'reason_codes', type: 'json' },
            { name: 'evidence', type: 'json' },
            { name: 'anchor_id', type: 'text' },
            { name: 'due_at', type: 'date' },
            { name: 'window_start', type: 'date' },
            { name: 'window_end', type: 'date' },
            { name: 'completed', type: 'bool' },
            { name: 'completed_at', type: 'date' },
            { name: 'completion_round_id', type: 'text' },
            { name: 'completion_evidence_id', type: 'text' },
            { name: 'is_extra', type: 'bool' },
            { name: 'status', type: 'select', required: true, maxSelect: 1, values: ['pending', 'completed', 'replaced', 'expired'] },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
            { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_dpi_v3_owner_task ON daily_plan_items_v3 (owner, task_id)',
            'CREATE INDEX idx_dpi_v3_owner_date ON daily_plan_items_v3 (owner, local_date, kind)',
        ],
    });
    app.save(dailyPlanItems);

    // 9. 日汇总快照表 daily_summaries_v3（支持按日历回看与 7/30 日趋势复算）
    const dailySummaries = new Collection({
        type: 'base',
        name: 'daily_summaries_v3',
        ...serverWriteOwnerReadRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'local_date', type: 'text', required: true },
            { name: 'timezone', type: 'text', required: true },
            { name: 'plan_id', type: 'text', required: true },
            { name: 'plan_version', type: 'number', min: 1 },
            { name: 'summary_version', type: 'number', min: 1 },
            { name: 'as_of', type: 'date', required: true },
            { name: 'segments', type: 'json', required: true },
            { name: 'total_done', type: 'number', min: 0 },
            { name: 'total_goal', type: 'number', min: 0 },
            { name: 'closed', type: 'bool' },
            { name: 'priority_count', type: 'number', min: 0 },
            { name: 'risk_payload', type: 'json' },
            { name: 'next_task', type: 'json' },
            { name: 'accuracy_num', type: 'number', min: 0 },
            { name: 'accuracy_den', type: 'number', min: 0 },
            { name: 'transfer_num', type: 'number', min: 0 },
            { name: 'transfer_den', type: 'number', min: 0 },
            { name: 'retention_24h_num', type: 'number', min: 0 },
            { name: 'retention_24h_den', type: 'number', min: 0 },
            { name: 'policy_version', type: 'text' },
            { name: 'model_version', type: 'text' },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
            { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_ds_v3_owner_date ON daily_summaries_v3 (owner, local_date)',
        ],
    });
    app.save(dailySummaries);

    // 10. 用户偏好与隐私授权表 user_preferences_v3（目标次日生效、主题、无障碍、可选训练授权）
    const userPreferences = new Collection({
        type: 'base',
        name: 'user_preferences_v3',
        ...ownerRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'daily_goal', type: 'number', min: 3, max: 20 },
            { name: 'pending_daily_goal', type: 'number' },
            { name: 'pending_goal_effective_date', type: 'text' },
            { name: 'timezone', type: 'text' },
            { name: 'theme_mode', type: 'select', maxSelect: 1, values: ['system', 'dark', 'light'] },
            { name: 'reduced_motion', type: 'bool' },
            { name: 'haptics_enabled', type: 'bool' },
            { name: 'allow_research_events', type: 'bool' },
            { name: 'allow_model_training', type: 'bool' },
            { name: 'consent_updated_at', type: 'date' },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
            { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_up_v3_owner ON user_preferences_v3 (owner)',
        ],
    });
    app.save(userPreferences);
}, (app) => {
    for (const name of [
        'user_preferences_v3',
        'daily_summaries_v3',
        'daily_plan_items_v3',
        'daily_plans_v3',
        'prediction_snapshots_v3',
        'recheck_anchors_v3',
        'intervention_logs_v3',
        'review_attempts_v3',
        'learning_events_v3',
    ]) {
        try {
            app.delete(app.findCollectionByNameOrId(name));
        } catch (_) {
            // 忽略回滚时不存在的集合
        }
    }
});
