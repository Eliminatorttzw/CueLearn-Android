/** 示范课程内置本地词典，离线状态下也可即时查看核心目标词词义与音标。 */

export interface DictEntry {
  word: string;
  phonetic: string;
  meaning: string;
  difficulty: 1 | 2 | 3;
}

export const COURSE_DICTIONARY: Record<string, DictEntry> = {
  context: {
    word: 'context',
    phonetic: '/ˈkɒntekst/',
    meaning: '名词 上下文；语境',
    difficulty: 1,
  },
  retain: {
    word: 'retain',
    phonetic: '/rɪˈteɪn/',
    meaning: '动词 记住；保持；保留',
    difficulty: 1,
  },
  subtle: {
    word: 'subtle',
    phonetic: '/ˈsʌtl/',
    meaning: '形容词 微妙的；不易察觉的',
    difficulty: 2,
  },
  infer: {
    word: 'infer',
    phonetic: '/ɪnˈfɜːr/',
    meaning: '动词 推断；推论',
    difficulty: 2,
  },
  coherent: {
    word: 'coherent',
    phonetic: '/kəʊˈhɪərənt/',
    meaning: '形容词 连贯的；有条理的',
    difficulty: 2,
  },
  ambiguous: {
    word: 'ambiguous',
    phonetic: '/æmˈbɪɡjuəs/',
    meaning: '形容词 模棱两可的；含糊不清的',
    difficulty: 3,
  },
  pragmatic: {
    word: 'pragmatic',
    phonetic: '/præɡˈmætɪk/',
    meaning: '形容词 务实的；讲究实际的',
    difficulty: 3,
  },
  resilient: {
    word: 'resilient',
    phonetic: '/rɪˈzɪliənt/',
    meaning: '形容词 有韧性的；能迅速恢复的',
    difficulty: 3,
  },
};

/** 规范化选中的英文单词并查找内置词典。 */
export function lookupLocalWord(rawToken: string): DictEntry | null {
  const cleaned = rawToken.replace(/[^a-zA-Z'-]/g, '').toLowerCase();
  if (!cleaned) return null;
  return COURSE_DICTIONARY[cleaned] ?? null;
}

/** 规范化单词键。 */
export function normalizeWord(rawToken: string): string {
  return rawToken.replace(/[^a-zA-Z'-]/g, '').toLowerCase();
}
