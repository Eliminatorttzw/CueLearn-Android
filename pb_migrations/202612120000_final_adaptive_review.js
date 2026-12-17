/**
 * 期末自适应复习增量集合迁移。
 *
 * 新增三张核心表：
 * 1. course_questions：仅服务端/超级管理员可读的课程题库（防客户端抓包获取答案）。
 * 2. study_behaviors：记录作答前查词、回听、学习停留等行为，按 (owner, client_event_id) 幂等去重。
 * 3. review_rounds：记录单轮复习开始时冻结的 9 维特征快照、无提示首答判分及 AI 预测闭环状态。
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

    // 1. 服务端题库集合：普通账号不可直接读取，所有题目由 FastAPI 脱敏下发并判分
    const courseQuestions = new Collection({
        type: 'base',
        name: 'course_questions',
        listRule: null,
        viewRule: null,
        createRule: null,
        updateRule: null,
        deleteRule: null,
        fields: [
            { name: 'word', type: 'text', required: true },
            { name: 'stage', type: 'select', required: true, values: ['diagnostic', 'consolidation', 'transfer'], maxSelect: 1 },
            { name: 'item_version', type: 'text', required: true },
            { name: 'difficulty_level', type: 'number', min: 1, max: 3 },
            { name: 'prompt', type: 'text', required: true },
            { name: 'options', type: 'json', required: true },
            { name: 'answer_index', type: 'number', min: 0, max: 10 },
            { name: 'explanation', type: 'text', required: true },
            { name: 'target_meaning', type: 'text' },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
            { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_course_question_ver ON course_questions (word, stage, item_version)',
        ],
    });
    app.save(courseQuestions);

    // 2. 作答前学习行为明细集合：支持字幕点词、原句回听、停留时长及收藏事件幂等上报
    const studyBehaviors = new Collection({
        type: 'base',
        name: 'study_behaviors',
        ...ownerRules,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'word_item', type: 'relation', required: false, maxSelect: 1, collectionId: words.id, cascadeDelete: true },
            { name: 'word', type: 'text', required: true },
            { name: 'event_type', type: 'select', required: true, values: ['word_lookup', 'context_replay', 'study_dwell', 'collect_word'], maxSelect: 1 },
            { name: 'duration_ms', type: 'number', min: 0 },
            { name: 'client_event_id', type: 'text', required: true },
            { name: 'occurred_at', type: 'date', required: true },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_study_behavior_dedup ON study_behaviors (owner, client_event_id)',
            'CREATE INDEX idx_study_behavior_owner_word ON study_behaviors (owner, word, occurred_at)',
        ],
    });
    app.save(studyBehaviors);

    // 3. 自适应复习轮次与预测审计集合：普通用户仅可读本人记录，写入与更新统一由 FastAPI 服务端校验执行
    const reviewRounds = new Collection({
        type: 'base',
        name: 'review_rounds',
        listRule: 'owner = @request.auth.id',
        viewRule: 'owner = @request.auth.id',
        createRule: null,
        updateRule: null,
        deleteRule: null,
        fields: [
            { name: 'owner', type: 'relation', required: true, maxSelect: 1, collectionId: users.id, cascadeDelete: true },
            { name: 'round_id', type: 'text', required: true },
            { name: 'word_item', type: 'relation', required: true, maxSelect: 1, collectionId: words.id, cascadeDelete: true },
            { name: 'word', type: 'text', required: true },
            { name: 'item_version', type: 'text', required: true },
            { name: 'started_at', type: 'date', required: true },
            { name: 'submitted_at', type: 'date' },
            { name: 'feature_snapshot', type: 'json', required: true },
            { name: 'first_answered', type: 'bool' },
            { name: 'first_selected_index', type: 'number' },
            { name: 'first_answer_wrong', type: 'number' },
            { name: 'is_valid_training_sample', type: 'bool' },
            { name: 'decision_source', type: 'select', required: true, values: ['default', 'model'], maxSelect: 1 },
            { name: 'fallback_reason', type: 'text' },
            { name: 'model_version', type: 'text' },
            { name: 'has_prediction', type: 'bool' },
            { name: 'p_error', type: 'number' },
            { name: 'recommended_action', type: 'select', required: true, values: ['normal_review', 'replay_context', 'transfer_challenge'], maxSelect: 1 },
            { name: 'action_taken', type: 'text' },
            { name: 'replay_succeeded', type: 'bool' },
            { name: 'followup_answered', type: 'bool' },
            { name: 'followup_correct', type: 'bool' },
            { name: 'self_rating', type: 'select', values: ['forgot', 'unsure', 'remembered'], maxSelect: 1 },
            { name: 'submit_client_event_id', type: 'text' },
            { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
            { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
        ],
        indexes: [
            'CREATE UNIQUE INDEX idx_review_round_id ON review_rounds (round_id)',
            'CREATE INDEX idx_review_round_owner_word ON review_rounds (owner, word_item, started_at)',
        ],
    });
    app.save(reviewRounds);
}, (app) => {
    for (const name of ['review_rounds', 'study_behaviors', 'course_questions']) {
        try {
            app.delete(app.findCollectionByNameOrId(name));
        } catch (_) {
            // 若回滚时集合不存在则忽略
        }
    }
});
