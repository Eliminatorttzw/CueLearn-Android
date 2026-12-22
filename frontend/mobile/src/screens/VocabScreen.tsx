/** 「词本」搜索、筛选、原句回听与直接复习入口页面（保留全部旧功能，实色高对比排版）。 */
import { Ionicons } from '@expo/vector-icons';
import React, { useMemo, useState } from 'react';
import {
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { ActionButton, EmptyStateBox, SurfaceCard } from '../components/AppScaffold';
import { COURSE_DICTIONARY } from '../data/courseDictionary';
import { deleteVocabularyItem } from '../services/api';
import { RADIUS, SPACING, useAppTheme } from '../theme/tokens';
import type {
  AuthSession,
  LocalMediaEntry,
  ReplayTarget,
  ReviewRoundRecord,
  VocabItemRecord,
  WordContextRecord,
} from '../types/models';
import { formatSeconds } from '../utils/subtitleParser';

type FilterMode = 'all' | 'practiced' | 'unpracticed' | 'no_quiz';

interface Props {
  baseUrl: string;
  session: AuthSession;
  vocabList: VocabItemRecord[];
  contextList: WordContextRecord[];
  rounds: ReviewRoundRecord[];
  mediaList: LocalMediaEntry[];
  onRefreshData: () => Promise<void>;
  onStartReview: (item: VocabItemRecord) => void;
  onReplayContext: (target: ReplayTarget) => void;
}

const FILTER_ITEMS: Array<{ key: FilterMode; label: string }> = [
  { key: 'all', label: '全部' },
  { key: 'unpracticed', label: '未练词' },
  { key: 'practiced', label: '已练词' },
  { key: 'no_quiz', label: '无题词' },
];

export function VocabScreen({
  baseUrl,
  session,
  vocabList,
  contextList,
  rounds,
  mediaList,
  onRefreshData,
  onStartReview,
  onReplayContext,
}: Props) {
  const { palette } = useAppTheme();
  const [refreshing, setRefreshing] = useState(false);
  const [query, setQuery] = useState('');
  const [filterMode, setFilterMode] = useState<FilterMode>('all');

  const practicedIds = useMemo(
    () => new Set(rounds.filter((r) => r.first_answered).map((r) => r.word_item)),
    [rounds]
  );

  const lastRoundByWord = useMemo(() => {
    const map = new Map<string, ReviewRoundRecord>();
    for (const rd of rounds) {
      if (!map.has(rd.word_item) && rd.first_answered) {
        map.set(rd.word_item, rd);
      }
    }
    return map;
  }, [rounds]);

  const filteredList = useMemo(() => {
    const q = query.trim().toLowerCase();
    return vocabList.filter((item) => {
      const hasQuiz = Boolean(COURSE_DICTIONARY[item.word.toLowerCase()]);
      const isPracticed = practicedIds.has(item.id);
      if (filterMode === 'practiced' && !isPracticed) return false;
      if (filterMode === 'unpracticed' && isPracticed) return false;
      if (filterMode === 'no_quiz' && hasQuiz) return false;
      if (!q) return true;
      return item.word.toLowerCase().includes(q) || (item.meaning || '').toLowerCase().includes(q);
    });
  }, [vocabList, query, filterMode, practicedIds]);

  const handleTriggerReplay = (vocab: VocabItemRecord) => {
    const ctx = contextList.find((c) => c.word_item === vocab.id);
    if (!ctx) {
      Alert.alert('暂无原句出处', '该词尚未绑定视频原句。');
      return;
    }
    const localMedia = mediaList.find((m) => m.mediaKey === ctx.media_key) ?? mediaList[0];
    if (!localMedia) {
      Alert.alert('本机未找到视频', '请先在「学习」页重新导入对应视频文件；缺片时仍可继续完成文字复习。');
      return;
    }
    onReplayContext({
      mediaKey: localMedia.mediaKey,
      startSeconds: ctx.start_seconds,
      endSeconds: ctx.end_seconds,
      sentence: ctx.sentence,
      word: vocab.word,
    });
  };

  const handleDeleteWord = (item: VocabItemRecord) => {
    Alert.alert('删除词条', `确定从词本移除 “${item.word}” 吗？`, [
      { text: '取消', style: 'cancel' },
      {
        text: '删除',
        style: 'destructive',
        onPress: async () => {
          try {
            await deleteVocabularyItem(baseUrl, session.token, item.id);
            await onRefreshData();
          } catch (err) {
            Alert.alert('删除失败', err instanceof Error ? err.message : '请稍后重试');
          }
        },
      },
    ]);
  };

  return (
    <ScrollView
      style={[styles.root, { backgroundColor: palette.bg }]}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          tintColor={palette.primary}
          onRefresh={async () => {
            setRefreshing(true);
            try {
              await onRefreshData();
            } finally {
              setRefreshing(false);
            }
          }}
        />
      }
    >
      <View style={styles.topRow}>
        <View>
          <Text style={[styles.eyebrow, { color: palette.primary }]}>VOCABULARY</Text>
          <Text style={[styles.pageTitle, { color: palette.textPrimary }]}>词本</Text>
        </View>
        <Text style={{ color: palette.textSecondary, fontSize: 14, fontWeight: '700' }}>
          共 {vocabList.length} 词
        </Text>
      </View>

      {/* 搜索与筛选 */}
      <View style={[styles.searchBox, { backgroundColor: palette.surface, borderColor: palette.border }]}>
        <Ionicons name="search-outline" size={18} color={palette.textMuted} />
        <TextInput
          style={[styles.searchInput, { color: palette.textPrimary }]}
          value={query}
          onChangeText={setQuery}
          placeholder="搜索单词或中文释义"
          placeholderTextColor={palette.textMuted}
          autoCapitalize="none"
        />
        {query ? (
          <Pressable onPress={() => setQuery('')} hitSlop={8}>
            <Ionicons name="close-circle" size={18} color={palette.textMuted} />
          </Pressable>
        ) : null}
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.filterRow}>
        {FILTER_ITEMS.map((f) => {
          const active = filterMode === f.key;
          return (
            <Pressable
              key={f.key}
              onPress={() => setFilterMode(f.key)}
              style={[
                styles.filterChip,
                {
                  backgroundColor: active ? palette.primarySoftBg : palette.surface,
                  borderColor: active ? palette.primary : palette.border,
                },
              ]}
            >
              <Text style={{ color: active ? palette.primary : palette.textSecondary, fontWeight: '700', fontSize: 13 }}>
                {f.label}
              </Text>
            </Pressable>
          );
        })}
      </ScrollView>

      {filteredList.length === 0 ? (
        <EmptyStateBox
          icon="book-outline"
          title={vocabList.length === 0 ? '词本还是空的' : '没有匹配的词条'}
          description={
            vocabList.length === 0
              ? '前往「学习」页导入视频与字幕，点击字幕单词即可收藏并开启自适应复习。'
              : '尝试清空搜索关键词或切换筛选标签。'
          }
        />
      ) : (
        filteredList.map((item) => {
          const ctx = contextList.find((c) => c.word_item === item.id);
          const lastRd = lastRoundByWord.get(item.id);
          const hasQuiz = Boolean(COURSE_DICTIONARY[item.word.toLowerCase()]);
          return (
            <SurfaceCard key={item.id} style={{ gap: 10 }}>
              <View style={styles.wordHead}>
                <View style={{ flex: 1 }}>
                  <Text style={[styles.wordText, { color: palette.textPrimary }]}>{item.word}</Text>
                  <Text style={{ color: palette.textSecondary, fontSize: 14, marginTop: 2 }}>
                    {item.meaning || '暂无释义'}
                  </Text>
                </View>
                <Pressable onPress={() => handleDeleteWord(item)} hitSlop={10} accessibilityLabel={`删除 ${item.word}`}>
                  <Ionicons name="trash-outline" size={18} color={palette.textMuted} />
                </Pressable>
              </View>

              {ctx ? (
                <Text style={{ color: palette.textSecondary, fontSize: 13, lineHeight: 19 }} numberOfLines={2}>
                  “{ctx.sentence}” ({formatSeconds(ctx.start_seconds)})
                </Text>
              ) : null}

              <View style={styles.statusRow}>
                <Text style={{ color: palette.textMuted, fontSize: 12 }}>
                  {!hasQuiz
                    ? '暂无独立测验（保留查词与回听）'
                    : lastRd
                      ? `上次首答：${lastRd.first_answer_wrong === 0 ? '正确' : '未命中'}${
                          lastRd.self_rating ? ` · 自评 ${lastRd.self_rating}` : ''
                        }`
                      : '尚未完成独立首答'}
                </Text>
              </View>

              <View style={styles.btnRow}>
                {ctx ? (
                  <ActionButton
                    title="听原句"
                    icon="volume-medium-outline"
                    variant="secondary"
                    compact
                    onPress={() => handleTriggerReplay(item)}
                  />
                ) : null}
                {hasQuiz ? (
                  <ActionButton
                    title="开始复习"
                    icon="play-outline"
                    compact
                    onPress={() => onStartReview(item)}
                  />
                ) : null}
              </View>
            </SurfaceCard>
          );
        })
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  content: { paddingHorizontal: SPACING.page, paddingTop: 14, paddingBottom: 28, gap: 14 },
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-end' },
  eyebrow: { fontSize: 11.5, fontWeight: '700', letterSpacing: 1 },
  pageTitle: { fontSize: 28, fontWeight: '800', letterSpacing: -0.6, marginTop: 2 },
  searchBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 14,
    minHeight: 46,
    borderRadius: RADIUS.md,
    borderWidth: 1,
  },
  searchInput: { flex: 1, fontSize: 15 },
  filterRow: { gap: 8 },
  filterChip: {
    paddingHorizontal: 14,
    minHeight: 40,
    borderRadius: 999,
    borderWidth: 1,
    justifyContent: 'center',
  },
  wordHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 },
  wordText: { fontSize: 22, fontWeight: '800' },
  statusRow: { flexDirection: 'row', alignItems: 'center' },
  btnRow: { flexDirection: 'row', justifyContent: 'flex-end', gap: 10 },
});
