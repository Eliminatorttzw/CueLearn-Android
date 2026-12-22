/** 学习详情、按日历回看与 7/30 日趋势分析页面（查看真实分母与各区段任务明细）。 */
import { Ionicons } from '@expo/vector-icons';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { ActionButton, EmptyStateBox, SectionHeader, SurfaceCard } from '../components/AppScaffold';
import { fetchSummaryV3, fetchTasksV3, fetchTrendsV3 } from '../services/api';
import { SPECTRUM_BANDS, SPACING, useAppTheme } from '../theme/tokens';
import type {
  AuthSession,
  PlanTaskItemV3,
  SegmentKind,
  SummaryResponseV3,
  TasksResponseV3,
  TrendsResponseV3,
} from '../types/models';
import { formatRatioLabel } from '../utils/ringMath';

interface Props {
  baseUrl: string;
  session: AuthSession;
  initialKind?: SegmentKind | null;
  onBack: () => void;
  onStartTask: (task: PlanTaskItemV3) => void;
}

const KIND_FILTERS: Array<{ key: SegmentKind | 'all'; label: string }> = [
  { key: 'all', label: '全部' },
  { key: 'review', label: '复习' },
  { key: 'context', label: '语境' },
  { key: 'transfer', label: '迁移' },
  { key: 'recheck', label: '回访' },
];

export function TrendDetailScreen({
  baseUrl,
  session,
  initialKind = null,
  onBack,
  onStartTask,
}: Props) {
  const { palette } = useAppTheme();
  const [days, setDays] = useState<7 | 30>(7);
  const [selectedKind, setSelectedKind] = useState<SegmentKind | 'all'>(initialKind ?? 'all');
  const [selectedDate, setSelectedDate] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [trends, setTrends] = useState<TrendsResponseV3 | null>(null);
  const [daySummary, setDaySummary] = useState<SummaryResponseV3 | null>(null);
  const [tasks, setTasks] = useState<TasksResponseV3 | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      setLoading(true);
      try {
        const [tr, sm, tk] = await Promise.all([
          fetchTrendsV3(baseUrl, session.token, days),
          fetchSummaryV3(baseUrl, session.token, selectedDate),
          fetchTasksV3(baseUrl, session.token, {
            date: selectedDate,
            kind: selectedKind === 'all' ? undefined : selectedKind,
          }),
        ]);
        if (!active) return;
        setTrends(tr);
        setDaySummary(sm);
        setTasks(tk);
      } catch {
        // 保持已有视图状态
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [baseUrl, session.token, days, selectedDate, selectedKind]);

  return (
    <View style={[styles.root, { backgroundColor: palette.bg }]}>
      <View style={[styles.topBar, { borderBottomColor: palette.border, backgroundColor: palette.surface }]}>
        <Pressable onPress={onBack} accessibilityRole="button" accessibilityLabel="返回今日首页" style={styles.backBtn}>
          <Ionicons name="chevron-back" size={22} color={palette.primary} />
          <Text style={[styles.backText, { color: palette.primary }]}>返回</Text>
        </Pressable>
        <Text style={[styles.topTitle, { color: palette.textPrimary }]}>详情与趋势</Text>
        <View style={{ width: 64 }} />
      </View>

      <ScrollView contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
        {/* 7 天 / 30 天切换 */}
        <View style={styles.switchRow}>
          {([7, 30] as const).map((d) => {
            const active = days === d;
            return (
              <Pressable
                key={d}
                onPress={() => setDays(d)}
                style={[
                  styles.segBtn,
                  {
                    backgroundColor: active ? palette.primary : palette.surface,
                    borderColor: active ? palette.primary : palette.border,
                  },
                ]}
              >
                <Text style={{ color: active ? palette.primaryText : palette.textPrimary, fontWeight: '700' }}>
                  近 {d} 天
                </Text>
              </Pressable>
            );
          })}
        </View>

        {loading && !trends ? (
          <ActivityIndicator size="large" color={palette.primary} style={{ marginVertical: 24 }} />
        ) : null}

        {/* 区间四维真实分母指标 */}
        {trends ? (
          <SurfaceCard style={{ gap: 14 }}>
            <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>
              近 {trends.days} 天累计表现（三套分母独立统计）
            </Text>
            <View style={styles.metricGrid}>
              <View style={styles.metricCell}>
                <Text style={[styles.metricNum, { color: palette.textPrimary }]}>
                  {formatRatioLabel(trends.interval_completion_rate)}
                </Text>
                <Text style={[styles.metricSub, { color: palette.textSecondary }]}>
                  计划完成 {trends.interval_completion_done}/{trends.interval_completion_goal}
                </Text>
              </View>
              <View style={styles.metricCell}>
                <Text style={[styles.metricNum, { color: palette.textPrimary }]}>
                  {formatRatioLabel(trends.interval_accuracy_rate)}
                </Text>
                <Text style={[styles.metricSub, { color: palette.textSecondary }]}>
                  独立首答 {trends.interval_accuracy_num}/{trends.interval_accuracy_den}
                </Text>
              </View>
              <View style={styles.metricCell}>
                <Text style={[styles.metricNum, { color: palette.textPrimary }]}>
                  {formatRatioLabel(trends.interval_transfer_rate)}
                </Text>
                <Text style={[styles.metricSub, { color: palette.textSecondary }]}>
                  新句迁移 {trends.interval_transfer_num}/{trends.interval_transfer_den}
                </Text>
              </View>
              <View style={styles.metricCell}>
                <Text style={[styles.metricNum, { color: palette.textPrimary }]}>
                  {formatRatioLabel(trends.interval_retention_24h_rate)}
                </Text>
                <Text style={[styles.metricSub, { color: palette.textSecondary }]}>
                  次日保持 {trends.interval_retention_24h_num}/{trends.interval_retention_24h_den}
                </Text>
              </View>
            </View>

            {/* 按日回看日期选择条 */}
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.dateStrip}>
              {trends.points.slice(-14).map((pt) => {
                const active = (selectedDate ?? daySummary?.date) === pt.date;
                const hasData = pt.goal !== null && pt.goal > 0;
                return (
                  <Pressable
                    key={pt.date}
                    onPress={() => setSelectedDate(pt.date)}
                    style={[
                      styles.datePill,
                      {
                        backgroundColor: active ? palette.primary : palette.surfaceElevated,
                        borderColor: active ? palette.primary : palette.border,
                      },
                    ]}
                  >
                    <Text
                      style={[
                        styles.datePillDay,
                        { color: active ? palette.primaryText : palette.textPrimary },
                      ]}
                    >
                      {pt.date.slice(5)}
                    </Text>
                    <Text
                      style={[
                        styles.datePillVal,
                        { color: active ? palette.primaryText : palette.textSecondary },
                      ]}
                    >
                      {hasData ? `${pt.done}/${pt.goal}` : '无'}
                    </Text>
                  </Pressable>
                );
              })}
            </ScrollView>
          </SurfaceCard>
        ) : null}

        {/* 区段筛选与当日计划项列表 */}
        <SectionHeader title={`${daySummary?.date || '当日'} 任务与核销明细`} />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.filterRow}>
          {KIND_FILTERS.map((f) => {
            const active = selectedKind === f.key;
            return (
              <Pressable
                key={f.key}
                onPress={() => setSelectedKind(f.key)}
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

        {!tasks || tasks.items.length === 0 ? (
          <EmptyStateBox
            icon="document-text-outline"
            title="该筛选条件下暂无任务"
            description="切换到「全部」或选择其他日期查看历史学习记录。"
          />
        ) : (
          tasks.items.map((item) => {
            const band = SPECTRUM_BANDS[item.kind];
            return (
              <SurfaceCard key={item.task_id} style={{ gap: 8 }}>
                <View style={styles.taskRowTop}>
                  <View style={[styles.kindTag, { backgroundColor: palette.surfaceElevated }]}>
                    <View style={[styles.kindDot, { backgroundColor: band.solid }]} />
                    <Text style={[styles.kindTagText, { color: palette.textPrimary }]}>{band.label}</Text>
                  </View>
                  <Text style={[styles.statusText, { color: item.completed ? palette.success : palette.textSecondary }]}>
                    {item.completed ? '已核销' : '待完成'}
                  </Text>
                </View>
                <Text style={[styles.taskWord, { color: palette.textPrimary }]}>{item.word}</Text>
                {item.meaning ? <Text style={{ color: palette.textSecondary, fontSize: 13 }}>{item.meaning}</Text> : null}
                {item.evidence[0] ? (
                  <Text style={{ color: palette.textMuted, fontSize: 12.5 }}>{item.evidence[0]}</Text>
                ) : null}
                {!item.completed ? (
                  <ActionButton title="进入练习" icon="play-outline" compact onPress={() => onStartTask(item)} />
                ) : null}
              </SurfaceCard>
            );
          })
        )}

        {tasks && tasks.more_due_rechecks.length > 0 ? (
          <>
            <SectionHeader title="更多到期回访（超出今日目标，可自选补做）" />
            {tasks.more_due_rechecks.map((item) => (
              <SurfaceCard key={item.task_id} style={{ gap: 8 }}>
                <Text style={[styles.taskWord, { color: palette.textPrimary }]}>{item.word}</Text>
                <Text style={{ color: palette.textSecondary, fontSize: 13 }}>
                  窗口截止：{item.window_end?.slice(5, 16)}
                </Text>
                <ActionButton title="自选补做复测" compact variant="secondary" onPress={() => onStartTask(item)} />
              </SurfaceCard>
            ))}
          </>
        ) : null}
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
  backBtn: { flexDirection: 'row', alignItems: 'center', minWidth: 64, minHeight: 44, gap: 2 },
  backText: { fontSize: 15, fontWeight: '700' },
  topTitle: { fontSize: 17, fontWeight: '800' },
  content: { padding: SPACING.page, gap: 16, paddingBottom: 32 },
  switchRow: { flexDirection: 'row', gap: 10 },
  segBtn: {
    flex: 1,
    minHeight: 44,
    borderRadius: 12,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardTitle: { fontSize: 15, fontWeight: '700' },
  metricGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  metricCell: { width: '46%', gap: 2 },
  metricNum: { fontSize: 20, fontWeight: '800', fontVariant: ['tabular-nums'] },
  metricSub: { fontSize: 12, fontVariant: ['tabular-nums'] },
  dateStrip: { gap: 8, paddingTop: 4 },
  datePill: {
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 10,
    borderWidth: 1,
    alignItems: 'center',
    minWidth: 62,
  },
  datePillDay: { fontSize: 12, fontWeight: '700', fontVariant: ['tabular-nums'] },
  datePillVal: { fontSize: 11, marginTop: 2, fontVariant: ['tabular-nums'] },
  filterRow: { gap: 8 },
  filterChip: {
    paddingHorizontal: 14,
    minHeight: 40,
    borderRadius: 999,
    borderWidth: 1,
    justifyContent: 'center',
  },
  taskRowTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  kindTag: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 8 },
  kindDot: { width: 8, height: 8, borderRadius: 4 },
  kindTagText: { fontSize: 12, fontWeight: '700' },
  statusText: { fontSize: 12.5, fontWeight: '700' },
  taskWord: { fontSize: 20, fontWeight: '800' },
});
