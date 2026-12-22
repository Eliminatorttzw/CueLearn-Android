/** 优先复习词列表页（点击彩虹环心进入：按去重理由排序、独立展示 A/B 风险与覆盖分母、一键直达复习）。 */
import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { ActionButton, EmptyStateBox, SurfaceCard } from '../components/AppScaffold';
import { SPACING, useAppTheme } from '../theme/tokens';
import type { PriorityWordItemV3, PriorityWordsResponseV3 } from '../types/models';

export function PriorityWordsScreen({
  data,
  onBack,
  onPracticeWord,
}: {
  data: PriorityWordsResponseV3 | null;
  onBack: () => void;
  onPracticeWord: (item: PriorityWordItemV3) => void;
}) {
  const { palette } = useAppTheme();

  return (
    <View style={[styles.root, { backgroundColor: palette.bg }]}>
      <View style={[styles.topBar, { borderBottomColor: palette.border, backgroundColor: palette.surface }]}>
        <Pressable
          onPress={onBack}
          accessibilityRole="button"
          accessibilityLabel="返回今日首页"
          style={styles.backBtn}
        >
          <Ionicons name="chevron-back" size={22} color={palette.primary} />
          <Text style={[styles.backText, { color: palette.primary }]}>返回</Text>
        </Pressable>
        <Text style={[styles.topTitle, { color: palette.textPrimary }]}>优先复习词表</Text>
        <View style={{ width: 64 }} />
      </View>

      <ScrollView contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
        {data ? (
          <SurfaceCard style={{ gap: 6 }}>
            <Text style={[styles.metaTitle, { color: palette.textPrimary }]}>
              共 {data.priority_count} 个去重优先词 · 快照 v{data.summary_version}
            </Text>
            <Text style={[styles.metaSub, { color: palette.textSecondary }]}>
              即时首答模型 (A)：已评估 {data.risk.now.scored}/{data.risk.now.eligible} 词
              {data.risk.now.model_version ? `（${data.risk.now.model_version}）` : '（规则依据）'}
            </Text>
            <Text style={[styles.metaSub, { color: palette.textSecondary }]}>
              次日复测模型 (B)：{data.risk.retention_24h.unavailable_reason || '正在积累数据'}
            </Text>
          </SurfaceCard>
        ) : null}

        {!data || data.items.length === 0 ? (
          <EmptyStateBox
            icon="checkmark-circle-outline"
            title="当前没有高优先级风险词"
            description="近期未发现未纠正错答、高风险预警或即将到期的次日复测；可继续按今日计划推进。"
            actionTitle="返回今日"
            onAction={onBack}
          />
        ) : (
          data.items.map((item) => (
            <SurfaceCard key={item.word_id} style={{ gap: 10 }}>
              <View style={styles.wordHead}>
                <View style={{ flex: 1 }}>
                  <Text style={[styles.wordText, { color: palette.textPrimary }]}>{item.display_word}</Text>
                  {item.meaning ? (
                    <Text style={[styles.meaningText, { color: palette.textSecondary }]}>{item.meaning}</Text>
                  ) : null}
                </View>
                <View
                  style={[
                    styles.riskBadge,
                    {
                      backgroundColor: item.now.band === 'high' ? palette.warningBg : palette.infoBg,
                      borderColor: item.now.band === 'high' ? palette.warningBorder : palette.infoBorder,
                    },
                  ]}
                >
                  <Text
                    style={[
                      styles.riskBadgeText,
                      { color: item.now.band === 'high' ? palette.warning : palette.info },
                    ]}
                  >
                    {item.now.probability !== null
                      ? `即时风险 ${(item.now.probability * 100).toFixed(0)}%`
                      : '依据记录推荐'}
                  </Text>
                </View>
              </View>

              <View style={styles.evidenceBox}>
                {item.evidence.map((ev, idx) => (
                  <Text key={idx} style={[styles.evidenceLine, { color: palette.textSecondary }]}>
                    • {ev}
                  </Text>
                ))}
                {item.retention_24h.anchor_id ? (
                  <Text style={[styles.evidenceLine, { color: palette.info }]}>
                    • 次日复测窗口：{item.retention_24h.window_start?.slice(5, 16)} ~{' '}
                    {item.retention_24h.window_end?.slice(5, 16)}
                  </Text>
                ) : null}
              </View>

              <ActionButton
                title={item.next_task_kind === 'recheck' ? '开始次日独立复测' : '立即复习此词'}
                icon="arrow-forward"
                compact
                onPress={() => onPracticeWord(item)}
              />
            </SurfaceCard>
          ))
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 14,
    minHeight: 54,
    borderBottomWidth: 1,
  },
  backBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    minWidth: 64,
    minHeight: 44,
    gap: 2,
  },
  backText: { fontSize: 15, fontWeight: '700' },
  topTitle: { fontSize: 17, fontWeight: '800' },
  content: {
    padding: SPACING.page,
    gap: 14,
    paddingBottom: 32,
  },
  metaTitle: { fontSize: 15, fontWeight: '700' },
  metaSub: { fontSize: 12.5, lineHeight: 18 },
  wordHead: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    gap: 10,
  },
  wordText: { fontSize: 22, fontWeight: '800' },
  meaningText: { fontSize: 13.5, marginTop: 2 },
  riskBadge: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 8,
    borderWidth: 1,
  },
  riskBadgeText: { fontSize: 12, fontWeight: '700', fontVariant: ['tabular-nums'] },
  evidenceBox: { gap: 4 },
  evidenceLine: { fontSize: 13, lineHeight: 19 },
});
