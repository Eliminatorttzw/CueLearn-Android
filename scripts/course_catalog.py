"""CueLearn 示范课程词表、双语演示台词与分级题库定义。"""

from __future__ import annotations

from typing import TypedDict


class DemoSubtitleLine(TypedDict):
    """示范短片的单条双语字幕与目标词信息。"""

    index: int
    english: str
    chinese: str
    target_word: str


class QuestionSpec(TypedDict):
    """单道课程题目的结构化定义。"""

    word: str
    stage: str  # diagnostic | consolidation | transfer
    item_version: str
    difficulty_level: int  # 1 | 2 | 3
    target_meaning: str
    prompt: str
    options: list[str]
    answer_index: int
    explanation: str


# 8 个核心目标词及难度等级、内置本地词典释义（供移动端词卡与服务端题库共享）
COURSE_WORDS: dict[str, dict[str, object]] = {
    "context": {
        "meaning": "名词 上下文；语境",
        "difficulty_level": 1,
        "phonetic": "/ˈkɒntekst/",
    },
    "retain": {
        "meaning": "动词 记住；保持；保留",
        "difficulty_level": 1,
        "phonetic": "/rɪˈteɪn/",
    },
    "subtle": {
        "meaning": "形容词 微妙的；不易察觉的",
        "difficulty_level": 2,
        "phonetic": "/ˈsʌtl/",
    },
    "infer": {
        "meaning": "动词 推断；推论",
        "difficulty_level": 2,
        "phonetic": "/ɪnˈfɜːr/",
    },
    "coherent": {
        "meaning": "形容词 连贯的；有条理的",
        "difficulty_level": 2,
        "phonetic": "/kəʊˈhɪərənt/",
    },
    "ambiguous": {
        "meaning": "形容词 模棱两可的；含糊不清的",
        "difficulty_level": 3,
        "phonetic": "/æmˈbɪɡjuəs/",
    },
    "pragmatic": {
        "meaning": "形容词 务实的；讲究实际的",
        "difficulty_level": 3,
        "phonetic": "/præɡˈmætɪk/",
    },
    "resilient": {
        "meaning": "形容词 有韧性的；能迅速恢复的",
        "difficulty_level": 3,
        "phonetic": "/rɪˈzɪliənt/",
    },
}


# 示范英语短视频逐句脚本（原创无版权风险，涵盖全部 8 个目标词）
DEMO_SUBTITLE_LINES: list[DemoSubtitleLine] = [
    {
        "index": 1,
        "english": "Try reading the whole sentence before checking a dictionary.",
        "chinese": "查词典之前，试着先读完整个句子。",
        "target_word": "",
    },
    {
        "index": 2,
        "english": "Guess the word from its context.",
        "chinese": "从上下文猜一猜这个词的意思。",
        "target_word": "context",
    },
    {
        "index": 3,
        "english": "Listening to the original line helps you retain new vocabulary.",
        "chinese": "回听原声例句能帮助你牢记新词汇。",
        "target_word": "retain",
    },
    {
        "index": 4,
        "english": "Pay attention to the subtle change in the speaker's tone.",
        "chinese": "留意说话者语气中微妙的变化。",
        "target_word": "subtle",
    },
    {
        "index": 5,
        "english": "From these clues, you can infer the speaker's real attitude.",
        "chinese": "根据这些线索，你可以推断出说话者的真实态度。",
        "target_word": "infer",
    },
    {
        "index": 6,
        "english": "Good notes turn scattered words into a coherent study plan.",
        "chinese": "好的笔记能把零散词汇整理成有条理的学习计划。",
        "target_word": "coherent",
    },
    {
        "index": 7,
        "english": "A single word looks ambiguous when it stands without a scene.",
        "chinese": "单个词脱离场景时往往显得含糊不清。",
        "target_word": "ambiguous",
    },
    {
        "index": 8,
        "english": "Reviewing one short clip each day is a pragmatic habit.",
        "chinese": "每天复习一小段短片是一个非常务实的习惯。",
        "target_word": "pragmatic",
    },
    {
        "index": 9,
        "english": "Even after mistakes, a resilient learner keeps practicing.",
        "chinese": "即使答错之后，有韧性的学习者依然会持续练习。",
        "target_word": "resilient",
    },
]


# 32 道分级题库：每词 2 道不同无提示新语境诊断题 + 1 道巩固题 + 1 道迁移题
COURSE_QUESTIONS: list[QuestionSpec] = [
    # 1. context
    {
        "word": "context",
        "stage": "diagnostic",
        "item_version": "diag_v1",
        "difficulty_level": 1,
        "target_meaning": "上下文；语境",
        "prompt": "Without the surrounding paragraph, the remark lost its context. 句中 context 最贴切的含义是？",
        "options": ["上下文；语境", "竞赛；比赛", "合同；协议", "接触；联系"],
        "answer_index": 0,
        "explanation": "surrounding paragraph（周围段落）提示 context 指决定话语含义的“上下文；语境”。",
    },
    {
        "word": "context",
        "stage": "diagnostic",
        "item_version": "diag_v2",
        "difficulty_level": 1,
        "target_meaning": "上下文；语境",
        "prompt": "Historians always evaluate a letter within its social context. 句中 context 的意思是？",
        "options": ["背景；语境", "目录；内容", "争议；争论", "容器；载体"],
        "answer_index": 0,
        "explanation": "social context 指历史事件或书信所处的“社会背景/语境”。",
    },
    {
        "word": "context",
        "stage": "consolidation",
        "item_version": "cons_v1",
        "difficulty_level": 1,
        "target_meaning": "上下文；语境",
        "prompt": "【原句巩固】回听 “Guess the word from its context.” 后，选出最适合填入空白处的词：You should not quote her sentence out of ____.",
        "options": ["context", "contact", "contest", "contrast"],
        "answer_index": 0,
        "explanation": "out of context 为高频固定搭配，意为“断章取义（脱离上下文）”。",
    },
    {
        "word": "context",
        "stage": "transfer",
        "item_version": "trans_v1",
        "difficulty_level": 1,
        "target_meaning": "上下文；语境",
        "prompt": "【新语境迁移】In cross-cultural communication, misunderstanding often occurs when listeners ignore cultural ____.",
        "options": ["context", "contract", "conduct", "concept"],
        "answer_index": 0,
        "explanation": "cultural context 指跨文化交流中的“文化语境”，忽略它易导致误解。",
    },
    # 2. retain
    {
        "word": "retain",
        "stage": "diagnostic",
        "item_version": "diag_v1",
        "difficulty_level": 1,
        "target_meaning": "记住；保持",
        "prompt": "Active recall helps students retain key formulas weeks after class. 句中 retain 最贴切的含义是？",
        "options": ["记住；保持", "返回；归还", "退休；退隐", "零售；转卖"],
        "answer_index": 0,
        "explanation": "结合 Active recall（主动回忆）和 weeks after class，retain 指长期“记住、保持”知识。",
    },
    {
        "word": "retain",
        "stage": "diagnostic",
        "item_version": "diag_v2",
        "difficulty_level": 1,
        "target_meaning": "记住；保持",
        "prompt": "The ceramic cup can retain heat for nearly an hour. 句中 retain 的意思是？",
        "options": ["保留；保持", "释放；排出", "减少；削弱", "替换；更换"],
        "answer_index": 0,
        "explanation": "retain heat 意为“保温、保持热量”。",
    },
    {
        "word": "retain",
        "stage": "consolidation",
        "item_version": "cons_v1",
        "difficulty_level": 1,
        "target_meaning": "记住；保持",
        "prompt": "【原句巩固】回听含 retain 的原句后选择正确用法：Spaced repetition makes it easier to ____ unfamiliar words.",
        "options": ["retain", "regain", "remain", "restrain"],
        "answer_index": 0,
        "explanation": "retain 为及物动词，直接接宾语 unfamiliar words，意为“记住生词”。",
    },
    {
        "word": "retain",
        "stage": "transfer",
        "item_version": "trans_v1",
        "difficulty_level": 1,
        "target_meaning": "记住；保持",
        "prompt": "【新语境迁移】Despite the redesign, the historic library managed to ____ its original reading hall.",
        "options": ["retain", "attain", "detain", "pertain"],
        "answer_index": 0,
        "explanation": "此处意为图书馆虽经翻修仍“保留”了原有阅览厅，应选 retain。",
    },
    # 3. subtle
    {
        "word": "subtle",
        "stage": "diagnostic",
        "item_version": "diag_v1",
        "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的",
        "prompt": "There is a subtle difference between hearing a sound and actively listening. 句中 subtle 最贴切的含义是？",
        "options": ["剧烈的；明显的", "微妙的；细微的", "突然的；意外的", "稳固的；结实的"],
        "answer_index": 1,
        "explanation": "subtle difference 是常见搭配，指“细微而需要留心体会的差别”。",
    },
    {
        "word": "subtle",
        "stage": "diagnostic",
        "item_version": "diag_v2",
        "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的",
        "prompt": "The designer used subtle lighting to guide visitors without harsh glare. 句中 subtle 的意思是？",
        "options": ["刺眼的；强烈的", "柔和细微的；含蓄的", "廉价的；粗糙的", "临时的；短暂的"],
        "answer_index": 1,
        "explanation": "without harsh glare（没有刺眼强光）对比出 subtle lighting 是“柔和微妙的灯光”。",
    },
    {
        "word": "subtle",
        "stage": "consolidation",
        "item_version": "cons_v1",
        "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的",
        "prompt": "【原句巩固】回听 “Pay attention to the subtle change in the speaker's tone.” 后判断：哪一项与 subtle 词义最接近？",
        "options": ["delicate and not obvious", "loud and sudden", "simple and direct", "strict and formal"],
        "answer_index": 0,
        "explanation": "subtle 强调细腻、不易立刻察觉（delicate and not obvious）。",
    },
    {
        "word": "subtle",
        "stage": "transfer",
        "item_version": "trans_v1",
        "difficulty_level": 2,
        "target_meaning": "微妙的；不易察觉的",
        "prompt": "【新语境迁移】A careful reader can catch the author's ____ irony hidden beneath polite praise.",
        "options": ["sudden", "subtle", "stubborn", "superficial"],
        "answer_index": 1,
        "explanation": "hidden beneath polite praise（藏在礼貌称赞之下）提示此处为“含蓄微妙的讽刺（subtle irony）”。",
    },
    # 4. infer
    {
        "word": "infer",
        "stage": "diagnostic",
        "item_version": "diag_v1",
        "difficulty_level": 2,
        "target_meaning": "推断；推论",
        "prompt": "Readers can infer the main character's regret from her silence. 句中 infer 最贴切的含义是？",
        "options": ["忽略；忽视", "推断；推论", "通知；告知", "干涉；妨碍"],
        "answer_index": 1,
        "explanation": "根据她的沉默（from her silence）得出隐藏情绪，属于“推断（infer）”。",
    },
    {
        "word": "infer",
        "stage": "diagnostic",
        "item_version": "diag_v2",
        "difficulty_level": 2,
        "target_meaning": "推断；推论",
        "prompt": "What can we infer from the sharp drop in quiz errors this week? 句中 infer 的意思是？",
        "options": ["发明；创造", "推断出；得出结论", "转交；移交", "忍受；承受"],
        "answer_index": 1,
        "explanation": "infer from data/evidence 表示“基于证据推断出……”。",
    },
    {
        "word": "infer",
        "stage": "consolidation",
        "item_version": "cons_v1",
        "difficulty_level": 2,
        "target_meaning": "推断；推论",
        "prompt": "【原句巩固】回听含 infer 的原句后选择正确动词：We had to ____ the meaning of the idiom from the surrounding dialogue.",
        "options": ["refer", "infer", "differ", "prefer"],
        "answer_index": 1,
        "explanation": "infer A from B 意为“从 B 推断出 A”。",
    },
    {
        "word": "infer",
        "stage": "transfer",
        "item_version": "trans_v1",
        "difficulty_level": 2,
        "target_meaning": "推断；推论",
        "prompt": "【新语境迁移】Although the report never named the city directly, analysts could easily ____ its location from the climate chart.",
        "options": ["confer", "infer", "defer", "transfer"],
        "answer_index": 1,
        "explanation": "从气候图推知未点名的城市位置，语义为“推断（infer）”。",
    },
    # 5. coherent
    {
        "word": "coherent",
        "stage": "diagnostic",
        "item_version": "diag_v1",
        "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的",
        "prompt": "Her presentation connected all three experiments into a coherent argument. 句中 coherent 的含义是？",
        "options": ["矛盾的；冲突的", "连贯的；有条理的", "冗长的；啰嗦的", "随意的；即兴的"],
        "answer_index": 1,
        "explanation": "connected all three experiments（将三个实验串起来）对应“逻辑连贯的论点”。",
    },
    {
        "word": "coherent",
        "stage": "diagnostic",
        "item_version": "diag_v2",
        "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的",
        "prompt": "After getting enough sleep, he was finally able to give a coherent explanation. 句中 coherent 的意思是？",
        "options": ["含糊的；混乱的", "条理清晰的；连贯的", "固执的；偏执的", "简短的；敷衍的"],
        "answer_index": 1,
        "explanation": "睡眠充足后能给出“条理清晰、前后一致的解释”。",
    },
    {
        "word": "coherent",
        "stage": "consolidation",
        "item_version": "cons_v1",
        "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的",
        "prompt": "【原句巩固】回听 “Good notes turn scattered words into a coherent study plan.” 后判断：句中与 coherent 构成反义对比的词是？",
        "options": ["scattered", "original", "helpful", "practical"],
        "answer_index": 0,
        "explanation": "scattered（零散的）与 coherent（连贯有条理的）在句中形成鲜明对比。",
    },
    {
        "word": "coherent",
        "stage": "transfer",
        "item_version": "trans_v1",
        "difficulty_level": 2,
        "target_meaning": "连贯的；有条理的",
        "prompt": "【新语境迁移】Clear transition sentences help make an academic essay more ____.",
        "options": ["chaotic", "coherent", "hesitant", "indifferent"],
        "answer_index": 1,
        "explanation": "过渡句能增强学术论文的连贯性（coherent）。",
    },
    # 6. ambiguous
    {
        "word": "ambiguous",
        "stage": "diagnostic",
        "item_version": "diag_v1",
        "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的",
        "prompt": "The exam instruction was so ambiguous that half the class misread the task. 句中 ambiguous 的含义是？",
        "options": ["雄心勃勃的", "模棱两可的；含糊的", "透明公开的", "严格苛刻的"],
        "answer_index": 1,
        "explanation": "half the class misread（全班一半人理解错）说明题干表达“含糊不清、有歧义”。",
    },
    {
        "word": "ambiguous",
        "stage": "diagnostic",
        "item_version": "diag_v2",
        "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的",
        "prompt": "The film ends on an ambiguous note, leaving viewers to debate what happened. 句中 ambiguous 的意思是？",
        "options": ["开放含糊的；多义的", "圆满确定的", "感人至深的", "节奏拖沓的"],
        "answer_index": 0,
        "explanation": "leaving viewers to debate（留给观众争论）说明结局是“多义/模棱两可的”。",
    },
    {
        "word": "ambiguous",
        "stage": "consolidation",
        "item_version": "cons_v1",
        "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的",
        "prompt": "【原句巩固】回听含 ambiguous 的原句后选择近义释义：An ambiguous answer is one that ____.",
        "options": ["can be interpreted in more than one way", "is proven by exact numbers", "is always polite and brief", "shows strong ambition"],
        "answer_index": 0,
        "explanation": "ambiguous 词根 ambi- 表示“两面”，指可作多种解释、意思含糊。",
    },
    {
        "word": "ambiguous",
        "stage": "transfer",
        "item_version": "trans_v1",
        "difficulty_level": 3,
        "target_meaning": "模棱两可的；含糊不清的",
        "prompt": "【新语境迁移】In legal contracts, writers avoid ____ phrasing so both sides share the exact same obligations.",
        "options": ["ambitious", "ambiguous", "anonymous", "autonomous"],
        "answer_index": 1,
        "explanation": "法律合同需避免“有歧义的措辞（ambiguous phrasing）”，注意与 ambitious（有野心的）区分。",
    },
    # 7. pragmatic
    {
        "word": "pragmatic",
        "stage": "diagnostic",
        "item_version": "diag_v1",
        "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的",
        "prompt": "With only two weeks left, the team chose a pragmatic design over a flashy prototype. 句中 pragmatic 的含义是？",
        "options": ["理想化的；空想的", "剧烈的；戏剧性的", "务实的；切实可行的", "昂贵的；奢华的"],
        "answer_index": 2,
        "explanation": "与 flashy prototype（花哨原型）和工期紧张对比，pragmatic 指“务实、注重实效的”。",
    },
    {
        "word": "pragmatic",
        "stage": "diagnostic",
        "item_version": "diag_v2",
        "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的",
        "prompt": "She takes a pragmatic approach to language learning by practicing sentences she actually uses. 句中 pragmatic 的意思是？",
        "options": ["注重实用的；务实的", "刻板教条的", "悲观消极的", "随机碰运气的"],
        "answer_index": 0,
        "explanation": "只练真正用得上的句子，体现了“务实、实用导向（pragmatic）”的方法。",
    },
    {
        "word": "pragmatic",
        "stage": "consolidation",
        "item_version": "cons_v1",
        "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的",
        "prompt": "【原句巩固】回听 “Reviewing one short clip each day is a pragmatic habit.” 后选出最接近 pragmatic 的词：",
        "options": ["dramatic", "practical and realistic", "automatic", "fragile"],
        "answer_index": 1,
        "explanation": "pragmatic 强调切实可行、讲求实效（practical and realistic），切勿与 dramatic 混淆。",
    },
    {
        "word": "pragmatic",
        "stage": "transfer",
        "item_version": "trans_v1",
        "difficulty_level": 3,
        "target_meaning": "务实的；讲究实际的",
        "prompt": "【新语境迁移】Rather than waiting for perfect conditions, a ____ engineer ships a working baseline first.",
        "options": ["dramatic", "dogmatic", "pragmatic", "erratic"],
        "answer_index": 2,
        "explanation": "不等完美条件而先交付可用基线，体现了“务实的（pragmatic）”工程风格。",
    },
    # 8. resilient
    {
        "word": "resilient",
        "stage": "diagnostic",
        "item_version": "diag_v1",
        "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的",
        "prompt": "Small communities often prove surprisingly resilient after severe storms. 句中 resilient 的含义是？",
        "options": ["脆弱易碎的", "沉默寡言的", "有韧性的；恢复力强的", "犹豫不决的"],
        "answer_index": 2,
        "explanation": "风暴过后迅速恢复体现了“有韧性、抗挫折与恢复能力强（resilient）”。",
    },
    {
        "word": "resilient",
        "stage": "diagnostic",
        "item_version": "diag_v2",
        "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的",
        "prompt": "Regular feedback builds resilient study habits that survive busy exam weeks. 句中 resilient 的意思是？",
        "options": ["经得起冲击的；有韧性的", "短暂易忘的", "机械重复的", "过于宽松的"],
        "answer_index": 0,
        "explanation": "survive busy exam weeks（熬过忙碌考试周）说明习惯“有韧性、不易中断”。",
    },
    {
        "word": "resilient",
        "stage": "consolidation",
        "item_version": "cons_v1",
        "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的",
        "prompt": "【原句巩固】回听 “Even after mistakes, a resilient learner keeps practicing.” 后判断：resilient 最核心的品质是？",
        "options": ["bouncing back quickly after setbacks", "never making any error", "avoiding difficult questions", "working strictly alone"],
        "answer_index": 0,
        "explanation": "resilient 并非从不犯错，而是受挫后能快速振作恢复（bounce back）。",
    },
    {
        "word": "resilient",
        "stage": "transfer",
        "item_version": "trans_v1",
        "difficulty_level": 3,
        "target_meaning": "有韧性的；能迅速恢复的",
        "prompt": "【新语境迁移】Backup servers and automatic retries make cloud services more ____ under network failures.",
        "options": ["reluctant", "resilient", "redundant", "resident"],
        "answer_index": 1,
        "explanation": "备份与重试机制提升了云服务在故障下的“弹性/恢复力（resilient）”。",
    },
]
