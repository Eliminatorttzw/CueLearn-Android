/** 「今日」主页面（参考 Apple 健身摘要层次：日期 → 彩虹学习环 → 下一项主任务 → 四段明细 → 风险覆盖 → 近七日趋势）。 */
import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import {
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { EmptyStateBox, SectionHeader, SurfaceCard } from '../components/AppScaffold';
import { MetricRow } from '../components/MetricRow';
import { NextTaskCard } from '../components/NextTaskCard';
import { SpectrumLoop } from '../components/SpectrumLoop';
import { SPACING, useAppTheme } from '../theme/tokens';
import type {
  NextActionV3,
  SegmentKind,
  SummaryResponseV3,
  TrendsResponseV3,
} from '../types/models';
import { formatRatioLabel } from '../utils/ringMath';

interface Props {
  summary: SummaryResponseV3 | null;
  trends7d: TrendsResponseV3 | null;
  v3Available: boolean;
  offlineCached: boolean;
  vocabCount: number;
  onRefresh: () => Promise<void>;
  onPressCenterPriority: () => void;
  onPressNextAction: (next: NextActionV3) => void;
  onPressSegment: (kind: SegmentKind) => void;
  onOpenCalendarTrends: () => void;
  onGoImportVideo: () => void;
  onGoVocab: () => void;
}

export function TodayScreen({
  summary,
  trends7d,
  v3Available,
  offlineCached,
  vocabCount,
  onRefresh,
  onPressCenterPriority,
  onPressNextAction,
  onPressSegment,
  onOpenCalendarTrends,
  onGoImportVideo,
  onGoVocab,
}: Props) {
  const { palette } = useAppTheme();
  const [refreshing, setRefreshing] = useState(false);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  const todayLabel = summary?.date || new Date().toISOString().slice(0, 10);

  return (
    <ScrollView
      style={[styles.root, { backgroundColor: palette.bg }]}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
      refreshControl={
        <RefreshControl refreshing={refreshing} tintColor={palette.primary} onRefresh={handleRefresh} />
      }
    >
      {/* 顶部日期与日历回看入口 */}
      <View style={styles.topRow}>
        <View>
          <Text style={[styles.dateText, { color: palette.textSecondary }]}>{todayLabel}</Text>
          <Text style={[styles.pageTitle, { color: palette.textPrimary }]}>今日学习</Text>
        </View>
        <Pressable
          onPress={onOpenCalendarTrends}
          accessibilityRole="button"
          accessibilityLabel="按日历回看历史学习进度与趋势"
          style={({ pressed }) => [
            styles.calendarBtn,
            {
              backgroundColor: palette.surface,
              borderColor: palette.border,
              opacity: pressed ? 0.78 : 1,
            },
          ]}
        >
          <Ionicons name="calendar-outline" size={20} color={palette.primary} />
          <Text style={[styles.calendarBtnText, { color: palette.textPrimary }]}>历史与趋势</Text>
        </Pressable>
      </View>

      {/* 离线缓存或旧后端兼容降级提示 */}
      {offlineCached ? (
        <View style={[styles.noticeBar, { backgroundColor: palette.warningBg, borderColor: palette.warningBorder }]}>
          <Ionicons name="cloud-offline-outline" size={18} color={palette.warning} />
          <Text style={[styles.noticeText, { color: palette.textPrimary }]}>
            当前显示最近一次缓存快照（{summary?.as_of?.slice(0, 16) || '离线'}），联网后下拉刷新同步。
          </Text>
        </View>
      ) : null}

      {!v3Available ? (
        <EmptyStateBox
          icon="cloud-outline"
          title="学习环增强区暂不可用"
          description={`当前连接的后端尚未启用 v3 学习环接口，仍可正常使用「学习」导入视频与「词本」（共 ${vocabCount} 词）进行基础自适应复习。`}
          actionTitle={vocabCount > 0 ? '前往词本继续复习' : '导入本地视频'}
          onAction={vocabCount > 0 ? onGoVocab : onGoImportVideo}
        />
      ) : !summary ? (
        <EmptyStateBox
          icon="aperture-outline"
          title="正在同步今日计划"
          description="下拉刷新获取个人学习计划与彩虹学习环进度。"
          actionTitle="立即刷新"
          onAction={() => {
            handleRefresh().catch(() => {});
          }}
        />
      ) : (
        <>
          {/* 核心模块 1：彩虹学习环 */}
          <SurfaceCard style={styles.ringCard}>
            <SpectrumLoop summary={summary} onPressCenter={onPressCenterPriority} />
          </SurfaceCard>

          {/* 核心模块 2：下一项最值得做的任务 */}
          <NextTaskCard next={summary.next} onPress={() => onPressNextAction(summary.next)} />

          {/* 核心模块 3：四段进度明细（顺序固定：复习 / 语境 / 迁移 / 回访） */}
          <View style={styles.sectionBlock}>
            <SectionHeader title="今日四项进度" actionLabel="按段查看" onAction={onOpenCalendarTrends} />
            <SurfaceCard padded={false}>
              {summary.segments.map((seg, idx) => (
                <MetricRow
                  key={seg.kind}
                  segment={seg}
                  showDivider={idx > 0}
                  onPress={() => onPressSegment(seg.kind)}
                />
              ))}
            </SurfaceCard>
            {summary.extra_completed_count > 0 || summary.more_due_recheck_count > 0 ? (
              <Text style={[styles.extraHint, { color: palette.textSecondary }]}>
                {summary.extra_completed_count > 0 ? `额外已完成 ${summary.extra_completed_count} 项练习` : ''}
                {summary.extra_completed_count > 0 && summary.more_due_recheck_count > 0 ? ' · ' : ''}
                {summary.more_due_recheck_count > 0 ? `另有 ${summary.more_due_recheck_count} 项到期回访可自选补做` : ''}
              </Text>
            ) : null}
          </View>

          {/* 核心模块 4：双目标风险透明度卡片（严格区分 A 即时风险与 B 次日保持） */}
          <View style={styles.sectionBlock}>
            <SectionHeader title="记忆风险评估覆盖" actionLabel="优先词表" onAction={onPressCenterPriority} />
            <View style={styles.riskGrid}>
              <SurfaceCard style={{ flex: 1, gap: 6 }}>
                <Text style={[styles.riskEyebrow, { color: palette.primary }]}>现在复习可能答错 (A)</Text>
                <Text style={[styles.riskBig, { color: palette.textPrimary }]}>
                  {summary.risk.now.high !== null ? `${summary.risk.now.high} 词高风险` : '待积累证据'}
                </Text>
                <Text style={[styles.riskSub, { color: palette.textSecondary }]}>
                  已评估 {summary.risk.now.scored}/{summary.risk.now.eligible} 词
                  {summary.risk.now.model_version ? ` · ${summary.risk.now.model_version}` : ''}
                </Text>
              </SurfaceCard>

              <SurfaceCard style={{ flex: 1, gap: 6 }}>
                <Text style={[styles.riskEyebrow, { color: palette.info }]}>次日复测风险 (B)</Text>
                <Text style={[styles.riskBig, { color: palette.textPrimary }]}>
                  {summary.risk.retention_24h.high !== null
                    ? `${summary.risk.retention_24h.high} 词`
                    : '积累复测中'}
                </Text>
                <Text style={[styles.riskSub, { color: palette.textSecondary }]}>
                  开放锚点 {summary.risk.retention_24h.eligible} 词 · 达门槛后启用数值
                </Text>
              </SurfaceCard>
            </View>
          </View>

          {/* 核心模块 5：近 7 日真实分子分母趋势摘要 */}
          <View style={styles.sectionBlock}>
            <SectionHeader title="近 7 日学习趋势" actionLabel="7天 / 30天" onAction={onOpenCalendarTrends} />
            <SurfaceCard style={{ gap: 12 }}>
              <View style={styles.trendStatsRow}>
                <View style={styles.trendStat}>
                  <Text style={[styles.trendVal, { color: palette.textPrimary }]}>
                    {formatRatioLabel(trends7d?.interval_completion_rate ?? null)}
                  </Text>
                  <Text style={[styles.trendLab, { color: palette.textSecondary }]}>
                    计划完成 ({trends7d?.interval_completion_done ?? 0}/{trends7d?.interval_completion_goal ?? 0})
                  </Text>
                </View>
                <View style={styles.trendStat}>
                  <Text style={[styles.trendVal, { color: palette.textPrimary }]}>
                    {formatRatioLabel(trends7d?.interval_accuracy_rate ?? null)}
                  </Text>
                  <Text style={[styles.trendLab, { color: palette.textSecondary }]}>
                    独立首答 ({trends7d?.interval_accuracy_num ?? 0}/{trends7d?.interval_accuracy_den ?? 0})
                  </Text>
                </View>
                <View style={styles.trendStat}>
                  <Text style={[styles.trendVal, { color: palette.textPrimary }]}>
                    {formatRatioLabel(trends7d?.interval_retention_24h_rate ?? null)}
                  </Text>
                  <Text style={[styles.trendLab, { color: palette.textSecondary }]}>
                    次日保持 ({trends7d?.interval_retention_24h_num ?? 0}/{trends7d?.interval_retention_24h_den ?? 0})
                  </Text>
                </View>
              </View>

              {/* 7 日微型柱状图（缺日显示空轨断点，绝不填虚构 0） */}
              {trends7d && trends7d.points.length > 0 ? (
                <View style={styles.miniBarsRow}>
                  {trends7d.points.map((pt) => {
                    const hasData = pt.completion_rate !== null;
                    const h = hasData ? Math.max(8, Math.round((pt.completion_rate || 0) * 44)) : 4;
                    return (
                      <View key={pt.date} style={styles.miniBarCol}>
                        <View style={[styles.miniBarTrack, { backgroundColor: palette.ringTrack }]}>
                          <View
                            style={[
                              styles.miniBarFill,
                              {
                                height: h,
                                backgroundColor: hasData ? palette.primary : palette.border,
                              },
                            ]}
                          />
                        </View>
                        <Text style={[styles.miniBarDate, { color: palette.textMuted }]}>
                          {pt.date.slice(5)}
                        </Text>
                      </View>
                    );
                  })}
                </View>
              ) : null}
            </SurfaceCard>
          </View>
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  content: {
    paddingHorizontal: SPACING.page,
    paddingTop: 14,
    paddingBottom: 28,
    gap: SPACING.section,
  },
  topRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
    gap: 12,
  },
  dateText: {
    fontSize: 13,
    fontWeight: '600',
    fontVariant: ['tabular-nums'],
  },
  pageTitle: {
    fontSize: 28,
    fontWeight: '800',
    letterSpacing: -0.6,
    marginTop: 2,
  },
  calendarBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 12,
    minHeight: 44,
    borderRadius: 12,
    borderWidth: 1,
  },
  calendarBtnText: {
    fontSize: 13.5,
    fontWeight: '600',
  },
  noticeBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  noticeText: {
    fontSize: 13,
    flex: 1,
    lineHeight: 19,
  },
  ringCard: {
    paddingVertical: 20,
    alignItems: 'center',
  },
  sectionBlock: {
    gap: 12,
  },
  extraHint: {
    fontSize: 12.5,
    paddingHorizontal: 4,
  },
  riskGrid: {
    flexDirection: 'row',
    gap: 12,
  },
  riskEyebrow: {
    fontSize: 12,
    fontWeight: '700',
  },
  riskBig: {
    fontSize: 18,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  riskSub: {
    fontSize: 12,
    lineHeight: 17,
  },
  trendStatsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: 8,
  },
  trendStat: {
    flex: 1,
    gap: 3,
  },
  trendVal: {
    fontSize: 18,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  trendLab: {
    fontSize: 11.5,
    fontVariant: ['tabular-nums'],
  },
  miniBarsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-end',
    paddingTop: 6,
    gap: 6,
  },
  miniBarCol: {
    flex: 1,
    alignItems: 'center',
    gap: 4,
  },
  miniBarTrack: {
    width: '72%',
    height: 46,
    borderRadius: 6,
    justifyContent: 'flex-end',
    overflow: 'hidden',
  },
  miniBarFill: {
    width: '100%',
    borderRadius: 6,
  },
  miniBarDate: {
    fontSize: 10.5,
    fontVariant: ['tabular-nums'],
  },
});
