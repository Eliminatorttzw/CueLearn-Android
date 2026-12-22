"""CueLearn 示范课程词表、双语演示台词与 v3 增量分级题库定义（共 56 道审核题目）。

兼容性说明：
- 100% 保留原有 8 词 × 4 题（diag_v1, diag_v2, cons_v1, trans_v1）共 32 题的 word / stage / item_version / options / answer_index；
- 增量补充 sense_id, context_id, format, review_status, contrast_hint, expected_answer_text 元数据；
- 每词新增 3 道 v3 审核题（recheck_v1 独立次日复测等价题、cons_v2 语境填空/辨析题、trans_v2 新语境迁移题），支撑 7 级教学分支与次日复测不重复抽题。
"""

from __future__ import annotations

from typing import TypedDict


class DemoSubtitleLine(TypedDict):
    """示范短片的单条双语字幕与目标词信息。"""

    index: int
    english: str
    chinese: str
    target_word: str


class QuestionSpec(TypedDict, total=False):
    """单道课程题目的结构化定义（向下兼容 v2 字段并包含 v3 扩展元数据）。"""

    word: str
    stage: str  # diagnostic | consolidation | transfer | recheck
    item_version: str
    difficulty_level: int  # 1 | 2 | 3
    target_meaning: str
    prompt: str
    options: list[str]
    answer_index: int
    explanation: str
    sense_id: str
    context_id: str
    format: str  # meaning_mcq | contrast_mcq | context_cloze | transfer_mcq | recheck_mcq
    review_status: str  # approved | draft
    contrast_hint: str
    expected_answer_text: str


COURSE_WORDS: dict[str, dict[str, object]] = {
    "context": {
        "meaning": "名词 上下文；语境",
        "difficulty_level": 1,
        "phonetic": "/ˈkɒntekst/",
        "sense_id": "context_s1",
    },
    "retain": {
        "meaning": "动词 记住；保持；保留",
        "difficulty_level": 1,
        "phonetic": "/rɪˈteɪn/",
        "sense_id": "retain_s1",
    },
    "subtle": {
        "meaning": "形容词 微妙的；不易察觉的",
        "difficulty_level": 2,
        "phonetic": "/ˈsʌtl/",
        "sense_id": "subtle_s1",
    },
    "infer": {
        "meaning": "动词 推断；推论",
        "difficulty_level": 2,
        "phonetic": "/ɪnˈfɜːr/",
        "sense_id": "infer_s1",
    },
    "coherent": {
        "meaning": "形容词 连贯的；有条理的",
        "difficulty_level": 2,
        "phonetic": "/kəʊˈhɪərənt/",
        "sense_id": "coherent_s1",
    },
    "ambiguous": {
        "meaning": "形容词 模棱两可的；含糊不清的",
        "difficulty_level": 3,
        "phonetic": "/æmˈbɪɡjuəs/",
        "sense_id": "ambiguous_s1",
    },
    "pragmatic": {
        "meaning": "形容词 务实的；讲究实际的",
        "difficulty_level": 3,
        "phonetic": "/præɡˈmætɪk/",
        "sense_id": "pragmatic_s1",
    },
    "resilient": {
        "meaning": "形容词 有韧性的；能迅速恢复的",
        "difficulty_level": 3,
        "phonetic": "/rɪˈzɪliənt/",
        "sense_id": "resilient_s1",
    },
}


DEMO_SUBTITLE_LINES: list[DemoSubtitleLine] = [
    {"index": 1, "english": "Try reading the whole sentence before checking a dictionary.", "chinese": "查词典之前，试着先读完整个句子。", "target_word": ""},
    {"index": 2, "english": "Guess the word from its context.", "chinese": "从上下文猜一猜这个词的意思。", "target_word": "context"},
    {"index": 3, "english": "Listening to the original line helps you retain new vocabulary.", "chinese": "回听原声例句能帮助你牢记新词汇。", "target_word": "retain"},
    {"index": 4, "english": "Pay attention to the subtle change in the speaker's tone.", "chinese": "留意说话者语气中微妙的变化。", "target_word": "subtle"},
    {"index": 5, "english": "From these clues, you can infer the speaker's real attitude.", "chinese": "根据这些线索，你可以推断出说话者的真实态度。", "target_word": "infer"},
    {"index": 6, "english": "Good notes turn scattered words into a coherent study plan.", "chinese": "好的笔记能把零散词汇整理成有条理的学习计划。", "target_word": "coherent"},
    {"index": 7, "english": "A single word looks ambiguous when it stands without a scene.", "chinese": "单个词脱离场景时往往显得含糊不清。", "target_word": "ambiguous"},
    {"index": 8, "english": "Reviewing one short clip each day is a pragmatic habit.", "chinese": "每天复习一小段短片是一个非常务实的习惯。", "target_word": "pragmatic"},
    {"index": 9, "english": "Even after mistakes, a resilient learner keeps practicing.", "chinese": "即使答错之后，有韧性的学习者依然会持续练习。", "target_word": "resilient"},
]


_BASE_QUESTIONS: list[QuestionSpec] = [
    # ==================== 1. context ====================
    {
        "word": "context", "stage": "diagnostic", "item_version": "diag_v1", "difficulty_level": 1,
        "target_meaning": "上下文；语境", "sense_id": "context_s1", "context_id": "ctx_context_d1",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "注意区分 context（上下文语境）与 contact（接触联系）、contest（竞赛）。",
        "prompt": "Without the surrounding paragraph, the remark lost its context. 句中 context 最贴切的含义是？",
        "options": ["上下文；语境", "竞赛；比赛", "合同；协议", "接触；联系"],
        "answer_index": 0,
        "explanation": "surrounding paragraph（周围段落）提示 context 指决定话语含义的“上下文；语境”。",
    },
    {
        "word": "context", "stage": "diagnostic", "item_version": "diag_v2", "difficulty_level": 1,
        "target_meaning": "上下文；语境", "sense_id": "context_s1", "context_id": "ctx_context_d2",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "social context 强调话语或事件所处的背景环境，而非 content（目录内容）。",
        "prompt": "Historians always evaluate a letter within its social context. 句中 context 的意思是？",
        "options": ["背景；语境", "目录；内容", "争议；争论", "容器；载体"],
        "answer_index": 0,
        "explanation": "social context 指历史事件或书信所处的“社会背景/语境”。",
    },
    {
        "word": "context", "stage": "consolidation", "item_version": "cons_v1", "difficulty_level": 1,
        "target_meaning": "上下文；语境", "sense_id": "context_s1", "context_id": "ctx_context_c1",
        "format": "context_cloze", "review_status": "approved", "expected_answer_text": "context",
        "contrast_hint": "out of context 为固定搭配，指断章取义。",
        "prompt": "【原句巩固】回听 “Guess the word from its context.” 后，选出最适合填入空白处的词：You should not quote her sentence out of ____.",
        "options": ["context", "contact", "contest", "contrast"],
        "answer_index": 0,
        "explanation": "out of context 为高频固定搭配，意为“断章取义（脱离上下文）”。",
    },
    {
        "word": "context", "stage": "consolidation", "item_version": "cons_v2", "difficulty_level": 1,
        "target_meaning": "上下文；语境", "sense_id": "context_s1", "context_id": "ctx_context_c2",
        "format": "contrast_mcq", "review_status": "approved",
        "contrast_hint": "context=语境背景，content=文章内容，contact=联系接触。",
        "prompt": "【近义辨析】对比 context 与 content：如果要表达“脱离背景去理解一句话”，应选用哪一句？",
        "options": [
            "Never judge a quote without its context.",
            "Never judge a quote without its contact.",
            "Never judge a quote without its contest.",
            "Never judge a quote without its contract.",
        ],
        "answer_index": 0,
        "explanation": "context 专指支撑语义理解的前后文与背景环境。",
    },
    {
        "word": "context", "stage": "transfer", "item_version": "trans_v1", "difficulty_level": 1,
        "target_meaning": "上下文；语境", "sense_id": "context_s1", "context_id": "ctx_context_t1",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】In cross-cultural communication, misunderstanding often occurs when listeners ignore cultural ____.",
        "options": ["context", "contract", "conduct", "concept"],
        "answer_index": 0,
        "explanation": "cultural context 指跨文化交流中的“文化语境”，忽略它易导致误解。",
    },
    {
        "word": "context", "stage": "transfer", "item_version": "trans_v2", "difficulty_level": 1,
        "target_meaning": "上下文；语境", "sense_id": "context_s1", "context_id": "ctx_context_t2",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】A short clip can look strange on social media when viewers miss the broader ____.",
        "options": ["context", "contest", "contrast", "concert"],
        "answer_index": 0,
        "explanation": "broader context 指更宏观的前因后果与语境背景。",
    },
    {
        "word": "context", "stage": "recheck", "item_version": "recheck_v1", "difficulty_level": 1,
        "target_meaning": "上下文；语境", "sense_id": "context_s1", "context_id": "ctx_context_r1",
        "format": "recheck_mcq", "review_status": "approved",
        "prompt": "【独立复测】To understand why the policy changed, we must look at the economic context of that decade. 句中 context 的含义是？",
        "options": ["经济背景；语境", "经济合同", "经济竞赛", "经济接触"],
        "answer_index": 0,
        "explanation": "economic context 指政策调整所处的“经济背景/语境”。",
    },

    # ==================== 2. retain ====================
    {
        "word": "retain", "stage": "diagnostic", "item_version": "diag_v1", "difficulty_level": 1,
        "target_meaning": "记住；保持", "sense_id": "retain_s1", "context_id": "ctx_retain_d1",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "retain 强调“保留住、记住不流失”，区别于 return（返回）和 retail（零售）。",
        "prompt": "Active recall helps students retain key formulas weeks after class. 句中 retain 最贴切的含义是？",
        "options": ["记住；保持", "返回；归还", "退休；退隐", "零售；转卖"],
        "answer_index": 0,
        "explanation": "结合 Active recall（主动回忆）和 weeks after class，retain 指长期“记住、保持”知识。",
    },
    {
        "word": "retain", "stage": "diagnostic", "item_version": "diag_v2", "difficulty_level": 1,
        "target_meaning": "记住；保持", "sense_id": "retain_s1", "context_id": "ctx_retain_d2",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "retain heat 表示保持热量不散失，与 release（释放）相反。",
        "prompt": "The ceramic cup can retain heat for nearly an hour. 句中 retain 的意思是？",
        "options": ["保留；保持", "释放；排出", "减少；削弱", "替换；更换"],
        "answer_index": 0,
        "explanation": "retain heat 意为“保温、保持热量”。",
    },
    {
        "word": "retain", "stage": "consolidation", "item_version": "cons_v1", "difficulty_level": 1,
        "target_meaning": "记住；保持", "sense_id": "retain_s1", "context_id": "ctx_retain_c1",
        "format": "context_cloze", "review_status": "approved", "expected_answer_text": "retain",
        "contrast_hint": "retain 是及物动词，直接接宾语 unfamiliar words。",
        "prompt": "【原句巩固】回听含 retain 的原句后选择正确用法：Spaced repetition makes it easier to ____ unfamiliar words.",
        "options": ["retain", "regain", "remain", "restrain"],
        "answer_index": 0,
        "explanation": "retain 为及物动词，直接接宾语 unfamiliar words，意为“记住生词”。",
    },
    {
        "word": "retain", "stage": "consolidation", "item_version": "cons_v2", "difficulty_level": 1,
        "target_meaning": "记住；保持", "sense_id": "retain_s1", "context_id": "ctx_retain_c2",
        "format": "contrast_mcq", "review_status": "approved",
        "contrast_hint": "remain 为系动词“仍然是”；retain 为及物动词“留住/记住”。",
        "prompt": "【近义辨析】对比 retain 与 remain：哪一项准确表达“记住今天学到的词”？",
        "options": [
            "Review tomorrow to retain what you learned today.",
            "Review tomorrow to remain what you learned today.",
            "Review tomorrow to restrain what you learned today.",
            "Review tomorrow to detain what you learned today.",
        ],
        "answer_index": 0,
        "explanation": "retain 可直接接宾语从句 what you learned today，表示“记牢/保持”。",
    },
    {
        "word": "retain", "stage": "transfer", "item_version": "trans_v1", "difficulty_level": 1,
        "target_meaning": "记住；保持", "sense_id": "retain_s1", "context_id": "ctx_retain_t1",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Despite the redesign, the historic library managed to ____ its original reading hall.",
        "options": ["retain", "attain", "detain", "pertain"],
        "answer_index": 0,
        "explanation": "此处意为图书馆虽经翻修仍“保留”了原有阅览厅，应选 retain。",
    },
    {
        "word": "retain", "stage": "transfer", "item_version": "trans_v2", "difficulty_level": 1,
        "target_meaning": "记住；保持", "sense_id": "retain_s1", "context_id": "ctx_retain_t2",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Good soil can ____ moisture much longer during dry summer weeks.",
        "options": ["retain", "return", "retire", "remove"],
        "answer_index": 0,
        "explanation": "retain moisture 意为“锁住水分/保持湿度”。",
    },
    {
        "word": "retain", "stage": "recheck", "item_version": "recheck_v1", "difficulty_level": 1,
        "target_meaning": "记住；保持", "sense_id": "retain_s1", "context_id": "ctx_retain_r1",
        "format": "recheck_mcq", "review_status": "approved",
        "prompt": "【独立复测】Without practice, learners rarely retain technical terms after a single reading. 句中 retain 意为？",
        "options": ["记住；保持", "放弃；抛弃", "修改；改写", "借用；引用"],
        "answer_index": 0,
        "explanation": "retain technical terms 指“记住专业术语”。",
    },

    # ==================== 3. subtle ====================
    {
        "word": "subtle", "stage": "diagnostic", "item_version": "diag_v1", "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的", "sense_id": "subtle_s1", "context_id": "ctx_subtle_d1",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "subtle 的字母 b 不发音，强调细微含蓄，与 sudden（突然的）不同。",
        "prompt": "There is a subtle difference between hearing a sound and actively listening. 句中 subtle 最贴切的含义是？",
        "options": ["剧烈的；明显的", "微妙的；细微的", "突然的；意外的", "稳固的；结实的"],
        "answer_index": 1,
        "explanation": "subtle difference 是常见搭配，指“细微而需要留心体会的差别”。",
    },
    {
        "word": "subtle", "stage": "diagnostic", "item_version": "diag_v2", "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的", "sense_id": "subtle_s1", "context_id": "ctx_subtle_d2",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "subtle lighting 指柔和不刺眼、细腻克制的灯光。",
        "prompt": "The designer used subtle lighting to guide visitors without harsh glare. 句中 subtle 的意思是？",
        "options": ["刺眼的；强烈的", "柔和细微的；含蓄的", "廉价的；粗糙的", "临时的；短暂的"],
        "answer_index": 1,
        "explanation": "without harsh glare（没有刺眼强光）对比出 subtle lighting 是“柔和微妙的灯光”。",
    },
    {
        "word": "subtle", "stage": "consolidation", "item_version": "cons_v1", "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的", "sense_id": "subtle_s1", "context_id": "ctx_subtle_c1",
        "format": "context_cloze", "review_status": "approved", "expected_answer_text": "delicate and not obvious",
        "contrast_hint": "subtle 强调细微且需要留心察觉。",
        "prompt": "【原句巩固】回听 “Pay attention to the subtle change in the speaker's tone.” 后判断：哪一项与 subtle 词义最接近？",
        "options": ["delicate and not obvious", "loud and sudden", "simple and direct", "strict and formal"],
        "answer_index": 0,
        "explanation": "subtle 强调细腻、不易立刻察觉（delicate and not obvious）。",
    },
    {
        "word": "subtle", "stage": "consolidation", "item_version": "cons_v2", "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的", "sense_id": "subtle_s1", "context_id": "ctx_subtle_c2",
        "format": "contrast_mcq", "review_status": "approved",
        "contrast_hint": "subtle 指细微不易察觉；sudden 指突如其来；stable 指稳定不变。",
        "prompt": "【近义辨析】如果要形容“两种近义词之间非常细微的语义差别”，应填哪个词？a ____ nuance in meaning",
        "options": ["sudden", "subtle", "stable", "severe"],
        "answer_index": 1,
        "explanation": "subtle nuance 搭配自然，指“细微微妙的差异”。",
    },
    {
        "word": "subtle", "stage": "transfer", "item_version": "trans_v1", "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的", "sense_id": "subtle_s1", "context_id": "ctx_subtle_t1",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】A careful reader can catch the author's ____ irony hidden beneath polite praise.",
        "options": ["sudden", "subtle", "stubborn", "superficial"],
        "answer_index": 1,
        "explanation": "hidden beneath polite praise（藏在礼貌称赞之下）提示此处为“含蓄微妙的讽刺（subtle irony）”。",
    },
    {
        "word": "subtle", "stage": "transfer", "item_version": "trans_v2", "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的", "sense_id": "subtle_s1", "context_id": "ctx_subtle_t2",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】The soup had a ____ hint of ginger that balanced the rich broth.",
        "options": ["subtle", "sudden", "strict", "shallow"],
        "answer_index": 0,
        "explanation": "a subtle hint of ginger 表示“淡淡一丝不易察觉的姜味”。",
    },
    {
        "word": "subtle", "stage": "recheck", "item_version": "recheck_v1", "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的", "sense_id": "subtle_s1", "context_id": "ctx_subtle_r1",
        "format": "recheck_mcq", "review_status": "approved",
        "prompt": "【独立复测】Only experienced listeners noticed the subtle shift in rhythm during the chorus. 句中 subtle 的意思是？",
        "options": ["细微的；不易察觉的", "震耳欲聋的", "突然中断的", "漫长乏味的"],
        "answer_index": 0,
        "explanation": "只有有经验的听众才注意到，说明节奏变化是“细微的（subtle）”。",
    },

    # ==================== 4. infer ====================
    {
        "word": "infer", "stage": "diagnostic", "item_version": "diag_v1", "difficulty_level": 2,
        "target_meaning": "推断；推论", "sense_id": "infer_s1", "context_id": "ctx_infer_d1",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "infer=听者/读者根据线索推断；imply=说者/作者暗含表达。",
        "prompt": "Readers can infer the main character's regret from her silence. 句中 infer 最贴切的含义是？",
        "options": ["忽略；忽视", "推断；推论", "通知；告知", "干涉；妨碍"],
        "answer_index": 1,
        "explanation": "根据她的沉默（from her silence）得出隐藏情绪，属于“推断（infer）”。",
    },
    {
        "word": "infer", "stage": "diagnostic", "item_version": "diag_v2", "difficulty_level": 2,
        "target_meaning": "推断；推论", "sense_id": "infer_s1", "context_id": "ctx_infer_d2",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "infer from 后面通常接证据或线索，区别于 inform（通知）。",
        "prompt": "What can we infer from the sharp drop in quiz errors this week? 句中 infer 的意思是？",
        "options": ["发明；创造", "推断出；得出结论", "转交；移交", "忍受；承受"],
        "answer_index": 1,
        "explanation": "infer from data/evidence 表示“基于证据推断出……”。",
    },
    {
        "word": "infer", "stage": "consolidation", "item_version": "cons_v1", "difficulty_level": 2,
        "target_meaning": "推断；推论", "sense_id": "infer_s1", "context_id": "ctx_infer_c1",
        "format": "context_cloze", "review_status": "approved", "expected_answer_text": "infer",
        "contrast_hint": "infer A from B 固定结构。",
        "prompt": "【原句巩固】回听含 infer 的原句后选择正确动词：We had to ____ the meaning of the idiom from the surrounding dialogue.",
        "options": ["refer", "infer", "differ", "prefer"],
        "answer_index": 1,
        "explanation": "infer A from B 意为“从 B 推断出 A”。",
    },
    {
        "word": "infer", "stage": "consolidation", "item_version": "cons_v2", "difficulty_level": 2,
        "target_meaning": "推断；推论", "sense_id": "infer_s1", "context_id": "ctx_infer_c2",
        "format": "contrast_mcq", "review_status": "approved",
        "contrast_hint": "refer to=查阅/提及；infer from=从线索推断；prefer=更喜欢。",
        "prompt": "【近义辨析】对比 infer 与 refer：当句子表达“从数据线索推知原因”时应选哪项？",
        "options": [
            "We can infer the cause from the error logs.",
            "We can refer the cause from the error logs.",
            "We can prefer the cause from the error logs.",
            "We can differ the cause from the error logs.",
        ],
        "answer_index": 0,
        "explanation": "infer ... from ... 专指基于证据推论出隐含结论。",
    },
    {
        "word": "infer", "stage": "transfer", "item_version": "trans_v1", "difficulty_level": 2,
        "target_meaning": "推断；推论", "sense_id": "infer_s1", "context_id": "ctx_infer_t1",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Although the report never named the city directly, analysts could easily ____ its location from the climate chart.",
        "options": ["confer", "infer", "defer", "transfer"],
        "answer_index": 1,
        "explanation": "从气候图推知未点名的城市位置，语义为“推断（infer）”。",
    },
    {
        "word": "infer", "stage": "transfer", "item_version": "trans_v2", "difficulty_level": 2,
        "target_meaning": "推断；推论", "sense_id": "infer_s1", "context_id": "ctx_infer_t2",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】From the muddy footprints by the door, we could ____ that someone had arrived in the rain.",
        "options": ["inform", "infer", "insert", "insist"],
        "answer_index": 1,
        "explanation": "从门口泥脚印“推断”有人冒雨来过，应选 infer。",
    },
    {
        "word": "infer", "stage": "recheck", "item_version": "recheck_v1", "difficulty_level": 2,
        "target_meaning": "推断；推论", "sense_id": "infer_s1", "context_id": "ctx_infer_r1",
        "format": "recheck_mcq", "review_status": "approved",
        "prompt": "【独立复测】Historians infer trade routes by comparing coins found in distant ports. 句中 infer 的含义是？",
        "options": ["推断；推论", "封锁；中断", "记录；抄写", "模仿；复制"],
        "answer_index": 0,
        "explanation": "通过比对不同港口出土的钱币来“推断”贸易路线。",
    },

    # ==================== 5. coherent ====================
    {
        "word": "coherent", "stage": "diagnostic", "item_version": "diag_v1", "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的", "sense_id": "coherent_s1", "context_id": "ctx_coherent_d1",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "coherent 强调逻辑连贯、前后一致，区别于 concise（简短的）。",
        "prompt": "Her presentation connected all three experiments into a coherent argument. 句中 coherent 的含义是？",
        "options": ["矛盾的；冲突的", "连贯的；有条理的", "冗长的；啰嗦的", "随意的；即兴的"],
        "answer_index": 1,
        "explanation": "connected all three experiments（将三个实验串起来）对应“逻辑连贯的论点”。",
    },
    {
        "word": "coherent", "stage": "diagnostic", "item_version": "diag_v2", "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的", "sense_id": "coherent_s1", "context_id": "ctx_coherent_d2",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "coherent 强调“有条理且连贯”，不是“简短敷衍”。",
        "prompt": "After getting enough sleep, he was finally able to give a coherent explanation. 句中 coherent 的意思是？",
        "options": ["含糊的；混乱的", "条理清晰的；连贯的", "固执的；偏执的", "简短的；敷衍的"],
        "answer_index": 1,
        "explanation": "睡眠充足后能给出“条理清晰、前后一致的解释”。",
    },
    {
        "word": "coherent", "stage": "consolidation", "item_version": "cons_v1", "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的", "sense_id": "coherent_s1", "context_id": "ctx_coherent_c1",
        "format": "context_cloze", "review_status": "approved", "expected_answer_text": "scattered",
        "contrast_hint": "scattered（零散的）与 coherent（连贯的）形成反义对照。",
        "prompt": "【原句巩固】回听 “Good notes turn scattered words into a coherent study plan.” 后判断：句中与 coherent 构成反义对比的词是？",
        "options": ["scattered", "original", "helpful", "practical"],
        "answer_index": 0,
        "explanation": "scattered（零散的）与 coherent（连贯有条理的）在句中形成鲜明对比。",
    },
    {
        "word": "coherent", "stage": "consolidation", "item_version": "cons_v2", "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的", "sense_id": "coherent_s1", "context_id": "ctx_coherent_c2",
        "format": "contrast_mcq", "review_status": "approved",
        "contrast_hint": "coherent=逻辑连贯有条理；brief/concise=篇幅简短。段落长也可以 coherent。",
        "prompt": "【近义辨析】区分 coherent（连贯）与 brief（简短）：以下哪种描述最符合 coherent？",
        "options": [
            "各段衔接紧密、论点前后一致",
            "字数很少、只用一句话带过",
            "措辞华丽、使用很多生僻词",
            "语速很快、没有停顿",
        ],
        "answer_index": 0,
        "explanation": "coherent 衡量的是逻辑连贯与结构条理，而非字数长短。",
    },
    {
        "word": "coherent", "stage": "transfer", "item_version": "trans_v1", "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的", "sense_id": "coherent_s1", "context_id": "ctx_coherent_t1",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Clear transition sentences help make an academic essay more ____.",
        "options": ["chaotic", "coherent", "hesitant", "indifferent"],
        "answer_index": 1,
        "explanation": "过渡句能增强学术论文的连贯性（coherent）。",
    },
    {
        "word": "coherent", "stage": "transfer", "item_version": "trans_v2", "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的", "sense_id": "coherent_s1", "context_id": "ctx_coherent_t2",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】The editor rearranged the paragraphs to make the argument more ____.",
        "options": ["coherent", "fragile", "random", "awkward"],
        "answer_index": 0,
        "explanation": "重新调整段落顺序是为了让论证更有条理、更连贯（coherent）。",
    },
    {
        "word": "coherent", "stage": "recheck", "item_version": "recheck_v1", "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的", "sense_id": "coherent_s1", "context_id": "ctx_coherent_r1",
        "format": "recheck_mcq", "review_status": "approved",
        "prompt": "【独立复测】Without a clear outline, the team struggled to form a coherent strategy. 句中 coherent 意为？",
        "options": ["连贯一致的；有条理的", "仓促临时的", "昂贵耗时的", "保密不公开的"],
        "answer_index": 0,
        "explanation": "缺乏大纲时难以形成“前后连贯、有条理的策略（coherent strategy）”。",
    },

    # ==================== 6. ambiguous ====================
    {
        "word": "ambiguous", "stage": "diagnostic", "item_version": "diag_v1", "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的", "sense_id": "ambiguous_s1", "context_id": "ctx_ambiguous_d1",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "ambiguous（含糊多义）极易与 ambitious（有野心的）拼写混淆。",
        "prompt": "The exam instruction was so ambiguous that half the class misread the task. 句中 ambiguous 的含义是？",
        "options": ["雄心勃勃的", "模棱两可的；含糊的", "透明公开的", "严格苛刻的"],
        "answer_index": 1,
        "explanation": "half the class misread（全班一半人理解错）说明题干表达“含糊不清、有歧义”。",
    },
    {
        "word": "ambiguous", "stage": "diagnostic", "item_version": "diag_v2", "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的", "sense_id": "ambiguous_s1", "context_id": "ctx_ambiguous_d2",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "词根 ambi- 表示“双向/两面”，因此 ambiguous 表示可以作不止一种解读。",
        "prompt": "The film ends on an ambiguous note, leaving viewers to debate what happened. 句中 ambiguous 的意思是？",
        "options": ["开放含糊的；多义的", "圆满确定的", "感人至深的", "节奏拖沓的"],
        "answer_index": 0,
        "explanation": "leaving viewers to debate（留给观众争论）说明结局是“多义/模棱两可的”。",
    },
    {
        "word": "ambiguous", "stage": "consolidation", "item_version": "cons_v1", "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的", "sense_id": "ambiguous_s1", "context_id": "ctx_ambiguous_c1",
        "format": "context_cloze", "review_status": "approved", "expected_answer_text": "can be interpreted in more than one way",
        "contrast_hint": "ambiguous = 可作多种解释、不明确。",
        "prompt": "【原句巩固】回听含 ambiguous 的原句后选择近义释义：An ambiguous answer is one that ____.",
        "options": ["can be interpreted in more than one way", "is proven by exact numbers", "is always polite and brief", "shows strong ambition"],
        "answer_index": 0,
        "explanation": "ambiguous 词根 ambi- 表示“两面”，指可作多种解释、意思含糊。",
    },
    {
        "word": "ambiguous", "stage": "consolidation", "item_version": "cons_v2", "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的", "sense_id": "ambiguous_s1", "context_id": "ctx_ambiguous_c2",
        "format": "contrast_mcq", "review_status": "approved",
        "contrast_hint": "ambitious=雄心勃勃的；ambiguous=含糊有歧义的；anonymous=匿名的。",
        "prompt": "【近义辨析】区分 ambiguous 与 ambitious：哪一句想表达“条款写得模棱两可”？",
        "options": [
            "The clause is too ambiguous to enforce.",
            "The clause is too ambitious to enforce.",
            "The clause is too anonymous to enforce.",
            "The clause is too anxious to enforce.",
        ],
        "answer_index": 0,
        "explanation": "条款含义不清导致无法执行应使用 ambiguous。",
    },
    {
        "word": "ambiguous", "stage": "transfer", "item_version": "trans_v1", "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的", "sense_id": "ambiguous_s1", "context_id": "ctx_ambiguous_t1",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】In legal contracts, writers avoid ____ phrasing so both sides share the exact same obligations.",
        "options": ["ambitious", "ambiguous", "anonymous", "autonomous"],
        "answer_index": 1,
        "explanation": "法律合同需避免“有歧义的措辞（ambiguous phrasing）”，注意与 ambitious（有野心的）区分。",
    },
    {
        "word": "ambiguous", "stage": "transfer", "item_version": "trans_v2", "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的", "sense_id": "ambiguous_s1", "context_id": "ctx_ambiguous_t2",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Her reply was deliberately ____ because she was not ready to say yes or no.",
        "options": ["ambiguous", "ambitious", "obvious", "generous"],
        "answer_index": 0,
        "explanation": "既不想直接答应也不想拒绝，因此故意给出“模棱两可的（ambiguous）”答复。",
    },
    {
        "word": "ambiguous", "stage": "recheck", "item_version": "recheck_v1", "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的", "sense_id": "ambiguous_s1", "context_id": "ctx_ambiguous_r1",
        "format": "recheck_mcq", "review_status": "approved",
        "prompt": "【独立复测】Survey questions should not be ambiguous, or respondents will interpret them differently. 句中 ambiguous 意为？",
        "options": ["有歧义的；含糊不清的", "目标远大的", "耗时过长的", "客观中立的"],
        "answer_index": 0,
        "explanation": "受访者会作不同理解，正对应“有歧义/含糊的（ambiguous）”。",
    },

    # ==================== 7. pragmatic ====================
    {
        "word": "pragmatic", "stage": "diagnostic", "item_version": "diag_v1", "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的", "sense_id": "pragmatic_s1", "context_id": "ctx_pragmatic_d1",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "pragmatic（务实的）切勿与 dramatic（戏剧性的）混淆。",
        "prompt": "With only two weeks left, the team chose a pragmatic design over a flashy prototype. 句中 pragmatic 的含义是？",
        "options": ["理想化的；空想的", "剧烈的；戏剧性的", "务实的；切实可行的", "昂贵的；奢华的"],
        "answer_index": 2,
        "explanation": "与 flashy prototype（花哨原型）和工期紧张对比，pragmatic 指“务实、注重实效的”。",
    },
    {
        "word": "pragmatic", "stage": "diagnostic", "item_version": "diag_v2", "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的", "sense_id": "pragmatic_s1", "context_id": "ctx_pragmatic_d2",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "pragmatic approach 指注重实效、能落地的做法。",
        "prompt": "She takes a pragmatic approach to language learning by practicing sentences she actually uses. 句中 pragmatic 的意思是？",
        "options": ["注重实用的；务实的", "刻板教条的", "悲观消极的", "随机碰运气的"],
        "answer_index": 0,
        "explanation": "只练真正用得上的句子，体现了“务实、实用导向（pragmatic）”的方法。",
    },
    {
        "word": "pragmatic", "stage": "consolidation", "item_version": "cons_v1", "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的", "sense_id": "pragmatic_s1", "context_id": "ctx_pragmatic_c1",
        "format": "context_cloze", "review_status": "approved", "expected_answer_text": "practical and realistic",
        "contrast_hint": "pragmatic = practical and realistic。",
        "prompt": "【原句巩固】回听 “Reviewing one short clip each day is a pragmatic habit.” 后选出最接近 pragmatic 的词：",
        "options": ["dramatic", "practical and realistic", "automatic", "fragile"],
        "answer_index": 1,
        "explanation": "pragmatic 强调切实可行、讲求实效（practical and realistic），切勿与 dramatic 混淆。",
    },
    {
        "word": "pragmatic", "stage": "consolidation", "item_version": "cons_v2", "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的", "sense_id": "pragmatic_s1", "context_id": "ctx_pragmatic_c2",
        "format": "contrast_mcq", "review_status": "approved",
        "contrast_hint": "pragmatic=务实的；dramatic=戏剧性/剧烈的；dogmatic=教条武断的。",
        "prompt": "【近义辨析】区分 pragmatic 与 dramatic：哪一项意为“务实的折中方案”？",
        "options": [
            "a pragmatic compromise",
            "a dramatic compromise",
            "a dogmatic compromise",
            "an erratic compromise",
        ],
        "answer_index": 0,
        "explanation": "a pragmatic compromise 表示立足现实可落地的“务实妥协方案”。",
    },
    {
        "word": "pragmatic", "stage": "transfer", "item_version": "trans_v1", "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的", "sense_id": "pragmatic_s1", "context_id": "ctx_pragmatic_t1",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Rather than waiting for perfect conditions, a ____ engineer ships a working baseline first.",
        "options": ["dramatic", "dogmatic", "pragmatic", "erratic"],
        "answer_index": 2,
        "explanation": "不等完美条件而先交付可用基线，体现了“务实的（pragmatic）”工程风格。",
    },
    {
        "word": "pragmatic", "stage": "transfer", "item_version": "trans_v2", "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的", "sense_id": "pragmatic_s1", "context_id": "ctx_pragmatic_t2",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Given the tight budget, the committee approved a ____ renovation plan focused on safety.",
        "options": ["pragmatic", "dramatic", "romantic", "chaotic"],
        "answer_index": 0,
        "explanation": "预算紧张时优先保障安全，属于“务实的（pragmatic）”翻新方案。",
    },
    {
        "word": "pragmatic", "stage": "recheck", "item_version": "recheck_v1", "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的", "sense_id": "pragmatic_s1", "context_id": "ctx_pragmatic_r1",
        "format": "recheck_mcq", "review_status": "approved",
        "prompt": "【独立复测】A pragmatic study schedule accounts for exam deadlines and daily energy levels. 句中 pragmatic 的意思是？",
        "options": ["务实的；切实可行的", "夸张惊人的", "难以理解的", "完全自动的"],
        "answer_index": 0,
        "explanation": "兼顾考试节点与每日精力的学习计划是“切实可行的、务实的（pragmatic）”。",
    },

    # ==================== 8. resilient ====================
    {
        "word": "resilient", "stage": "diagnostic", "item_version": "diag_v1", "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的", "sense_id": "resilient_s1", "context_id": "ctx_resilient_d1",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "resilient（有韧性的）注意与 reluctant（不情愿的）、resident（居民）区分。",
        "prompt": "Small communities often prove surprisingly resilient after severe storms. 句中 resilient 的含义是？",
        "options": ["脆弱易碎的", "沉默寡言的", "有韧性的；恢复力强的", "犹豫不决的"],
        "answer_index": 2,
        "explanation": "风暴过后迅速恢复体现了“有韧性、抗挫折与恢复能力强（resilient）”。",
    },
    {
        "word": "resilient", "stage": "diagnostic", "item_version": "diag_v2", "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的", "sense_id": "resilient_s1", "context_id": "ctx_resilient_d2",
        "format": "meaning_mcq", "review_status": "approved",
        "contrast_hint": "resilient habits 指遇到中断或压力也能迅速恢复持续的习惯。",
        "prompt": "Regular feedback builds resilient study habits that survive busy exam weeks. 句中 resilient 的意思是？",
        "options": ["经得起冲击的；有韧性的", "短暂易忘的", "机械重复的", "过于宽松的"],
        "answer_index": 0,
        "explanation": "survive busy exam weeks（熬过忙碌考试周）说明习惯“有韧性、不易中断”。",
    },
    {
        "word": "resilient", "stage": "consolidation", "item_version": "cons_v1", "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的", "sense_id": "resilient_s1", "context_id": "ctx_resilient_c1",
        "format": "context_cloze", "review_status": "approved", "expected_answer_text": "bouncing back quickly after setbacks",
        "contrast_hint": "resilient 核心意象是受压后“弹回恢复（bounce back）”。",
        "prompt": "【原句巩固】回听 “Even after mistakes, a resilient learner keeps practicing.” 后判断：resilient 最核心的品质是？",
        "options": ["bouncing back quickly after setbacks", "never making any error", "avoiding difficult questions", "working strictly alone"],
        "answer_index": 0,
        "explanation": "resilient 并非从不犯错，而是受挫后能快速振作恢复（bounce back）。",
    },
    {
        "word": "resilient", "stage": "consolidation", "item_version": "cons_v2", "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的", "sense_id": "resilient_s1", "context_id": "ctx_resilient_c2",
        "format": "contrast_mcq", "review_status": "approved",
        "contrast_hint": "resilient=有韧性的；reluctant=不情愿的；redundant=冗余多余的。",
        "prompt": "【近义辨析】区分 resilient 与 reluctant：哪一项表示“面对挫折仍能快速恢复的供应链”？",
        "options": [
            "a resilient supply chain",
            "a reluctant supply chain",
            "a redundant supply chain",
            "a resident supply chain",
        ],
        "answer_index": 0,
        "explanation": "resilient supply chain 是高频表达，指抗冲击且恢复力强的供应链。",
    },
    {
        "word": "resilient", "stage": "transfer", "item_version": "trans_v1", "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的", "sense_id": "resilient_s1", "context_id": "ctx_resilient_t1",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Backup servers and automatic retries make cloud services more ____ under network failures.",
        "options": ["reluctant", "resilient", "redundant", "resident"],
        "answer_index": 1,
        "explanation": "备份与重试机制提升了云服务在故障下的“弹性/恢复力（resilient）”。",
    },
    {
        "word": "resilient", "stage": "transfer", "item_version": "trans_v2", "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的", "sense_id": "resilient_s1", "context_id": "ctx_resilient_t2",
        "format": "transfer_mcq", "review_status": "approved",
        "prompt": "【新语境迁移】Coastal wetlands act as a natural buffer that makes towns more ____ to flooding.",
        "options": ["resilient", "fragile", "reluctant", "silent"],
        "answer_index": 0,
        "explanation": "湿地缓冲带提升了城镇抵御洪涝并快速恢复的韧性（resilient）。",
    },
    {
        "word": "resilient", "stage": "recheck", "item_version": "recheck_v1", "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的", "sense_id": "resilient_s1", "context_id": "ctx_resilient_r1",
        "format": "recheck_mcq", "review_status": "approved",
        "prompt": "【独立复测】Athletes who stay resilient after an early loss often perform better in the next round. 句中 resilient 意为？",
        "options": ["有韧性的；能迅速振作的", "犹豫不决的", "骄傲自满的", "精疲力竭的"],
        "answer_index": 0,
        "explanation": "失利后迅速振作并在下一轮发挥更好，正是“有韧性（resilient）”。",
    },
]

COURSE_QUESTIONS: list[QuestionSpec] = _BASE_QUESTIONS
