/** 「我的」账号、每日目标、深浅主题、动效、隐私授权、服务地址与全链路轮次审计页面。 */
import React, { useEffect, useState } from 'react';
import {
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native';

import { ActionButton, SectionHeader, SurfaceCard } from '../components/AppScaffold';
import { fetchAiHealth, patchPreferencesV3 } from '../services/api';
import { saveApiBaseUrl } from '../services/storage';
import { RADIUS, SPACING, type ThemePreference, useAppTheme } from '../theme/tokens';
import type {
  AiHealthStatus,
  AuthSession,
  PreferencesV3,
  ReviewRoundRecord,
  VocabItemRecord,
} from '../types/models';

interface Props {
  baseUrl: string;
  session: AuthSession;
  vocabList: VocabItemRecord[];
  rounds: ReviewRoundRecord[];
  aiHealth: AiHealthStatus | null;
  preferences: PreferencesV3 | null;
  onRefresh: () => Promise<void>;
  onPreferencesUpdated: (pref: PreferencesV3) => void;
  onBaseUrlChange: (url: string) => void;
  onLogout: () => void;
}

const THEME_OPTIONS: Array<{ key: ThemePreference; label: string }> = [
  { key: 'system', label: '跟随系统' },
  { key: 'dark', label: '深色' },
  { key: 'light', label: '浅色' },
];

export function ProfileScreen({
  baseUrl,
  session,
  vocabList,
  rounds,
  aiHealth,
  preferences,
  onRefresh,
  onPreferencesUpdated,
  onBaseUrlChange,
  onLogout,
}: Props) {
  const { palette, preference, reducedMotion, setPreference, setReducedMotion } = useAppTheme();
  const [refreshing, setRefreshing] = useState(false);
  const [urlDraft, setUrlDraft] = useState(baseUrl);
  const [goalDraft, setGoalDraft] = useState(preferences?.daily_goal ?? 5);
  const [savingGoal, setSavingGoal] = useState(false);

  useEffect(() => {
    if (preferences?.daily_goal) setGoalDraft(preferences.daily_goal);
  }, [preferences?.daily_goal]);

  const completedRounds = rounds.filter((r) => r.first_answered);
  const correctRounds = completedRounds.filter((r) => r.first_answer_wrong === 0);
  const accuracyPct =
    completedRounds.length > 0
      ? `${Math.round((correctRounds.length / completedRounds.length) * 100)}%`
      : '暂无';

  const handleSaveGoal = async (applyToday: boolean) => {
    setSavingGoal(true);
    try {
      const updated = await patchPreferencesV3(baseUrl, session.token, {
        daily_goal: goalDraft,
        apply_goal_today: applyToday,
      });
      onPreferencesUpdated(updated);
      await onRefresh();
      Alert.alert(
        '目标已更新',
        applyToday ? `今日计划已重排为 ${goalDraft} 项。` : `新目标（${goalDraft} 项）将在明天自动生效。`
      );
    } catch (err) {
      Alert.alert('更新目标失败', err instanceof Error ? err.message : '请稍后重试');
    } finally {
      setSavingGoal(false);
    }
  };

  const handleToggleConsent = async (field: 'allow_research_events' | 'allow_model_training', val: boolean) => {
    try {
      const updated = await patchPreferencesV3(baseUrl, session.token, { [field]: val });
      onPreferencesUpdated(updated);
    } catch (err) {
      Alert.alert('设置失败', err instanceof Error ? err.message : '请检查网络');
    }
  };

  const handleSelectTheme = async (mode: ThemePreference) => {
    setPreference(mode);
    try {
      const updated = await patchPreferencesV3(baseUrl, session.token, { theme_mode: mode });
      onPreferencesUpdated(updated);
    } catch {
      // 本地主题已立即生效
    }
  };

  const handleSaveUrl = async () => {
    try {
      const cleaned = await saveApiBaseUrl(urlDraft);
      onBaseUrlChange(cleaned);
      const health = await fetchAiHealth(cleaned);
      Alert.alert(
        '服务地址已更新',
        `PocketBase：${health.pb_connected ? '正常' : '异常'}\n模型：${
          health.model_loaded ? health.model_version ?? '已加载' : '规则模式'
        }`
      );
      await onRefresh();
    } catch (err) {
      Alert.alert('连接检测失败', err instanceof Error ? err.message : '请检查地址');
    }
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
              await onRefresh();
            } finally {
              setRefreshing(false);
            }
          }}
        />
      }
    >
      <View>
        <Text style={[styles.eyebrow, { color: palette.primary }]}>ACCOUNT & SETTINGS</Text>
        <Text style={[styles.pageTitle, { color: palette.textPrimary }]}>我的</Text>
      </View>

      {/* 账号与 AI 状态 */}
      <SurfaceCard style={{ gap: 12 }}>
        <View style={styles.accountRow}>
          <View style={[styles.avatar, { backgroundColor: palette.primary }]}>
            <Text style={[styles.avatarText, { color: palette.primaryText }]}>
              {(session.email[0] || 'C').toUpperCase()}
            </Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={{ color: palette.textPrimary, fontSize: 16.5, fontWeight: '700' }} numberOfLines={1}>
              {session.email}
            </Text>
            <Text style={{ color: palette.textMuted, fontSize: 12 }}>ID: {session.userId}</Text>
          </View>
        </View>
        <View style={[styles.healthPill, { backgroundColor: palette.surfaceElevated, borderColor: palette.border }]}>
          <Text style={{ color: palette.textSecondary, fontSize: 12.5, fontWeight: '600' }}>
            {aiHealth
              ? aiHealth.model_loaded
                ? `在线推理：${aiHealth.model_version}（阈值 ${aiHealth.threshold}）`
                : '当前后端处于采集/规则模式'
              : '未获取服务状态（下拉刷新）'}
          </Text>
        </View>
      </SurfaceCard>

      {/* 基础三项统计 */}
      <View style={styles.statsRow}>
        <SurfaceCard style={styles.statCard}>
          <Text style={[styles.statNum, { color: palette.textPrimary }]}>{vocabList.length}</Text>
          <Text style={{ color: palette.textSecondary, fontSize: 12 }}>收藏词</Text>
        </SurfaceCard>
        <SurfaceCard style={styles.statCard}>
          <Text style={[styles.statNum, { color: palette.textPrimary }]}>{completedRounds.length}</Text>
          <Text style={{ color: palette.textSecondary, fontSize: 12 }}>有效首答</Text>
        </SurfaceCard>
        <SurfaceCard style={styles.statCard}>
          <Text style={[styles.statNum, { color: palette.primary }]}>{accuracyPct}</Text>
          <Text style={{ color: palette.textSecondary, fontSize: 12 }}>独立正确率</Text>
        </SurfaceCard>
      </View>

      {/* 每日学习目标设置（默认次日生效，可选今日重排） */}
      <SectionHeader title="每日学习目标（3–20 项）" />
      <SurfaceCard style={{ gap: 12 }}>
        <View style={styles.stepperRow}>
          <ActionButton
            title="-"
            variant="secondary"
            compact
            disabled={goalDraft <= 3}
            onPress={() => setGoalDraft((v) => Math.max(3, v - 1))}
            style={{ width: 48 }}
          />
          <Text style={[styles.goalValue, { color: palette.textPrimary }]}>{goalDraft} 项 / 天</Text>
          <ActionButton
            title="+"
            variant="secondary"
            compact
            disabled={goalDraft >= 20}
            onPress={() => setGoalDraft((v) => Math.min(20, v + 1))}
            style={{ width: 48 }}
          />
        </View>
        {preferences?.pending_daily_goal ? (
          <Text style={{ color: palette.primary, fontSize: 12.5 }}>
            已预约目标 {preferences.pending_daily_goal} 项，将于 {preferences.pending_goal_effective_date} 生效。
          </Text>
        ) : null}
        <View style={styles.goalBtnRow}>
          <ActionButton
            title="次日生效"
            compact
            variant="secondary"
            loading={savingGoal}
            style={{ flex: 1 }}
            onPress={() => handleSaveGoal(false)}
          />
          <ActionButton
            title="立即重排今日"
            compact
            loading={savingGoal}
            style={{ flex: 1 }}
            onPress={() => handleSaveGoal(true)}
          />
        </View>
      </SurfaceCard>

      {/* 外观主题与动效偏好 */}
      <SectionHeader title="外观与无障碍" />
      <SurfaceCard style={{ gap: 14 }}>
        <View style={styles.themeRow}>
          {THEME_OPTIONS.map((opt) => {
            const active = preference === opt.key;
            return (
              <Pressable
                key={opt.key}
                onPress={() => handleSelectTheme(opt.key)}
                style={[
                  styles.themeChip,
                  {
                    backgroundColor: active ? palette.primary : palette.surfaceElevated,
                    borderColor: active ? palette.primary : palette.border,
                  },
                ]}
              >
                <Text style={{ color: active ? palette.primaryText : palette.textPrimary, fontWeight: '700', fontSize: 13 }}>
                  {opt.label}
                </Text>
              </Pressable>
            );
          })}
        </View>
        <View style={styles.switchLine}>
          <View style={{ flex: 1 }}>
            <Text style={{ color: palette.textPrimary, fontSize: 15, fontWeight: '600' }}>减少动态效果</Text>
            <Text style={{ color: palette.textSecondary, fontSize: 12.5 }}>关闭环闭合与过渡动画</Text>
          </View>
          <Switch value={reducedMotion} onValueChange={setReducedMotion} />
        </View>
      </SurfaceCard>

      {/* 隐私与可选数据授权 */}
      <SectionHeader title="数据隐私与授权" />
      <SurfaceCard style={{ gap: 14 }}>
        <View style={styles.switchLine}>
          <View style={{ flex: 1 }}>
            <Text style={{ color: palette.textPrimary, fontSize: 15, fontWeight: '600' }}>可选学习行为事件</Text>
            <Text style={{ color: palette.textSecondary, fontSize: 12.5 }}>
              记录提示打开、跳过与替代选择；关闭后仍可正常学习与复习
            </Text>
          </View>
          <Switch
            value={preferences?.allow_research_events ?? true}
            onValueChange={(v) => handleToggleConsent('allow_research_events', v)}
          />
        </View>
        <View style={[styles.switchLine, { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: palette.divider, paddingTop: 12 }]}>
          <View style={{ flex: 1 }}>
            <Text style={{ color: palette.textPrimary, fontSize: 15, fontWeight: '600' }}>允许脱敏数据用于模型评估</Text>
            <Text style={{ color: palette.textSecondary, fontSize: 12.5 }}>
              默认关闭；仅在明确授权时才纳入脱敏离线训练导出
            </Text>
          </View>
          <Switch
            value={preferences?.allow_model_training ?? false}
            onValueChange={(v) => handleToggleConsent('allow_model_training', v)}
          />
        </View>
      </SurfaceCard>

      {/* 最近复习轮次审计 */}
      <SectionHeader title="最近复习轮次" />
      <SurfaceCard padded={false}>
        {rounds.length === 0 ? (
          <View style={{ padding: 16 }}>
            <Text style={{ color: palette.textSecondary, fontSize: 13.5 }}>暂无复习轮次记录。</Text>
          </View>
        ) : (
          rounds.slice(0, 8).map((rd, idx) => (
            <View
              key={rd.id}
              style={[
                styles.roundRow,
                idx > 0 && { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: palette.divider },
              ]}
            >
              <View style={styles.roundTop}>
                <Text style={{ color: palette.textPrimary, fontSize: 16, fontWeight: '700' }}>{rd.word}</Text>
                <Text style={{ color: palette.textSecondary, fontSize: 12.5, fontVariant: ['tabular-nums'] }}>
                  {rd.decision_source === 'model' ? `风险 ${(rd.p_error * 100).toFixed(1)}%` : '规则路径'}
                </Text>
              </View>
              <Text style={{ color: palette.textMuted, fontSize: 11.5 }}>{rd.round_id}</Text>
              <Text style={{ color: palette.textSecondary, fontSize: 12.5 }}>
                首答：{rd.first_answered ? (rd.first_answer_wrong === 0 ? '正确' : '未命中') : '未提交'} ·{' '}
                {rd.recommended_action}
              </Text>
            </View>
          ))
        )}
      </SurfaceCard>

      {/* 云端地址配置 */}
      <SectionHeader title="云端服务地址" />
      <SurfaceCard style={{ gap: 10 }}>
        <TextInput
          style={[styles.input, { backgroundColor: palette.surfaceElevated, borderColor: palette.border, color: palette.textPrimary }]}
          value={urlDraft}
          onChangeText={setUrlDraft}
          autoCapitalize="none"
          autoCorrect={false}
        />
        <ActionButton title="保存并测试连通性" variant="secondary" icon="pulse-outline" compact onPress={handleSaveUrl} />
      </SurfaceCard>

      <ActionButton title="退出当前账号" variant="danger" icon="log-out-outline" onPress={onLogout} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  content: { paddingHorizontal: SPACING.page, paddingTop: 14, paddingBottom: 32, gap: 16 },
  eyebrow: { fontSize: 11.5, fontWeight: '700', letterSpacing: 1 },
  pageTitle: { fontSize: 28, fontWeight: '800', letterSpacing: -0.6, marginTop: 2 },
  accountRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  avatar: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  avatarText: { fontSize: 20, fontWeight: '800' },
  healthPill: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 10, borderWidth: 1 },
  statsRow: { flexDirection: 'row', gap: 10 },
  statCard: { flex: 1, alignItems: 'center', gap: 4, paddingVertical: 14 },
  statNum: { fontSize: 22, fontWeight: '800', fontVariant: ['tabular-nums'] },
  stepperRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  goalValue: { fontSize: 20, fontWeight: '800', fontVariant: ['tabular-nums'] },
  goalBtnRow: { flexDirection: 'row', gap: 10 },
  themeRow: { flexDirection: 'row', gap: 8 },
  themeChip: {
    flex: 1,
    minHeight: 42,
    borderRadius: 10,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  switchLine: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  roundRow: { padding: 14, gap: 3 },
  roundTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  input: { borderWidth: 1, borderRadius: RADIUS.md, paddingHorizontal: 14, minHeight: 46, fontSize: 14 },
});
