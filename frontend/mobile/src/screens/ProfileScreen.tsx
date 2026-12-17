/** 个人记录与全链路审计页面（Apple iOS 26 亮色 Liquid Glass 风格）。 */
import { LinearGradient } from 'expo-linear-gradient';
import React, { useState } from 'react';
import {
  Alert,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { GlassButton, GlassCard, GlassPill } from '../components/LiquidGlass';
import { fetchAiHealth } from '../services/api';
import { saveApiBaseUrl } from '../services/storage';
import { COLORS, RADIUS } from '../theme/colors';
import type {
  AiHealthStatus,
  AuthSession,
  ReviewRoundRecord,
  VocabItemRecord,
} from '../types/models';

interface Props {
  baseUrl: string;
  session: AuthSession;
  vocabList: VocabItemRecord[];
  rounds: ReviewRoundRecord[];
  aiHealth: AiHealthStatus | null;
  onRefresh: () => Promise<void>;
  onBaseUrlChange: (url: string) => void;
  onLogout: () => void;
}

export function ProfileScreen({
  baseUrl,
  session,
  vocabList,
  rounds,
  aiHealth,
  onRefresh,
  onBaseUrlChange,
  onLogout,
}: Props) {
  const [refreshing, setRefreshing] = useState(false);
  const [urlDraft, setUrlDraft] = useState(baseUrl);

  const completedRounds = rounds.filter((r) => r.first_answered);
  const correctRounds = completedRounds.filter((r) => r.first_answer_wrong === 0);
  const accuracyPct =
    completedRounds.length > 0
      ? Math.round((correctRounds.length / completedRounds.length) * 100)
      : 0;

  const avatarChar = (session.email[0] || 'C').toUpperCase();

  const handleSaveUrl = async () => {
    try {
      const cleaned = await saveApiBaseUrl(urlDraft);
      onBaseUrlChange(cleaned);
      const health = await fetchAiHealth(cleaned);
      Alert.alert(
        '服务地址已更新',
        `PB 连通：${health.pb_connected ? '正常' : '异常'}\n模型：${
          health.model_loaded ? health.model_version ?? '已加载' : '采集模式(default)'
        }`
      );
      await onRefresh();
    } catch (err) {
      Alert.alert('连接检测失败', err instanceof Error ? err.message : '请检查地址');
    }
  };

  return (
    <ScrollView
      style={styles.root}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          tintColor={COLORS.systemBlue}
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
        <Text style={styles.headerEyebrow}>PROFILE</Text>
        <Text style={styles.pageTitle}>我的</Text>
      </View>

      {/* 液态玻璃账号身份与 AI 模型状态卡 */}
      <GlassCard variant="elevated" radius={26} contentStyle={{ gap: 14 }}>
        <View style={styles.profileRow}>
          <LinearGradient
            colors={['#42B4FF', COLORS.systemBlue, COLORS.systemIndigo]}
            style={styles.avatarCircle}
          >
            <Text style={styles.avatarLetter}>{avatarChar}</Text>
          </LinearGradient>
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={styles.accountEmail} numberOfLines={1}>
              {session.email}
            </Text>
            <Text style={styles.accountId}>ID: {session.userId}</Text>
          </View>
        </View>

        <GlassPill
          label={
            aiHealth
              ? aiHealth.model_loaded
                ? `AI 推理在线 · ${aiHealth.model_version} (阈值 ${aiHealth.threshold})`
                : 'AI 采集模式 (decision_source=default)'
              : '未获取 AI 状态（下拉刷新）'
          }
          tone={aiHealth?.model_loaded ? 'green' : 'blue'}
        />
      </GlassCard>

      {/* 3 格液态玻璃数据指标卡 */}
      <View style={styles.statsRow}>
        <GlassCard variant="regular" radius={22} style={{ flex: 1 }} contentStyle={styles.statContent}>
          <Text style={styles.statNum}>{vocabList.length}</Text>
          <Text style={styles.statLabel}>收藏词汇</Text>
        </GlassCard>
        <GlassCard variant="regular" radius={22} style={{ flex: 1 }} contentStyle={styles.statContent}>
          <Text style={styles.statNum}>{completedRounds.length}</Text>
          <Text style={styles.statLabel}>有效首答</Text>
        </GlassCard>
        <GlassCard variant="tintedBlue" radius={22} style={{ flex: 1 }} contentStyle={styles.statContent}>
          <Text style={[styles.statNum, { color: COLORS.systemBlue }]}>{accuracyPct}%</Text>
          <Text style={styles.statLabel}>首答正确率</Text>
        </GlassCard>
      </View>

      {/* 最近复习轮次审计列表 */}
      <Text style={styles.sectionTitle}>最近复习轮次（全链路核对）</Text>
      {rounds.length === 0 ? (
        <GlassCard variant="regular" radius={22}>
          <Text style={styles.mutedText}>
            暂无复习轮次记录，完成一次词本复习后会在这里展示 round_id 与模型风险值。
          </Text>
        </GlassCard>
      ) : (
        <GlassCard variant="regular" radius={24} contentStyle={{ padding: 6 }}>
          {rounds.slice(0, 12).map((rd, idx) => (
            <View key={rd.id} style={[styles.roundRow, idx > 0 && styles.rowDivider]}>
              <View style={styles.roundTop}>
                <Text style={styles.roundWord}>{rd.word}</Text>
                <GlassPill
                  label={
                    rd.decision_source === 'model'
                      ? `风险 ${(rd.p_error * 100).toFixed(1)}%`
                      : `默认 (${rd.fallback_reason || 'default'})`
                  }
                  tone={
                    rd.decision_source !== 'model'
                      ? 'neutral'
                      : rd.p_error >= 0.5
                        ? 'orange'
                        : 'green'
                  }
                />
              </View>
              <Text style={styles.roundMeta}>round_id: {rd.round_id}</Text>
              <Text style={styles.roundMeta}>
                首答：{rd.first_answered ? (rd.first_answer_wrong === 0 ? '✓ 对' : '✗ 错') : '未提交'} ·
                推荐：{rd.recommended_action}
                {rd.self_rating ? ` · 自评：${rd.self_rating}` : ''}
              </Text>
            </View>
          ))}
        </GlassCard>
      )}

      {/* 云端地址配置 */}
      <Text style={styles.sectionTitle}>云端服务地址</Text>
      <GlassCard variant="regular" radius={24} contentStyle={{ gap: 12 }}>
        <TextInput
          style={styles.input}
          value={urlDraft}
          onChangeText={setUrlDraft}
          autoCapitalize="none"
          autoCorrect={false}
        />
        <GlassButton
          title="保存并测试连通性"
          variant="glass"
          icon="pulse"
          compact
          onPress={handleSaveUrl}
        />
      </GlassCard>

      <GlassButton
        title="退出当前账号"
        variant="destructive"
        icon="log-out-outline"
        onPress={onLogout}
        style={{ marginTop: 4 }}
      />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  content: {
    paddingHorizontal: 20,
    paddingTop: 12,
    paddingBottom: 112,
    gap: 14,
  },
  headerEyebrow: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.systemBlue,
    letterSpacing: 1.2,
  },
  pageTitle: {
    fontSize: 34,
    fontWeight: '800',
    color: COLORS.labelPrimary,
    letterSpacing: -0.8,
  },
  profileRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
  },
  avatarCircle: {
    width: 54,
    height: 54,
    borderRadius: 27,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1.5,
    borderColor: 'rgba(255,255,255,0.85)',
  },
  avatarLetter: {
    color: COLORS.white,
    fontSize: 22,
    fontWeight: '800',
  },
  accountEmail: {
    fontSize: 17,
    fontWeight: '700',
    color: COLORS.labelPrimary,
  },
  accountId: {
    fontSize: 12,
    color: COLORS.labelSecondary,
  },
  statsRow: {
    flexDirection: 'row',
    gap: 10,
  },
  statContent: {
    paddingVertical: 14,
    paddingHorizontal: 8,
    alignItems: 'center',
    gap: 4,
  },
  statNum: {
    fontSize: 24,
    fontWeight: '800',
    color: COLORS.labelPrimary,
    fontVariant: ['tabular-nums'],
  },
  statLabel: {
    fontSize: 12,
    color: COLORS.labelSecondary,
    fontWeight: '600',
  },
  sectionTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.labelSecondary,
    paddingLeft: 4,
    marginTop: 4,
  },
  mutedText: {
    color: COLORS.labelSecondary,
    fontSize: 13.5,
    lineHeight: 20,
  },
  roundRow: {
    paddingHorizontal: 14,
    paddingVertical: 12,
    gap: 4,
  },
  rowDivider: {
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.separator,
  },
  roundTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 8,
  },
  roundWord: {
    fontSize: 17,
    fontWeight: '700',
    color: COLORS.labelPrimary,
  },
  roundMeta: {
    fontSize: 12,
    color: COLORS.labelSecondary,
  },
  input: {
    backgroundColor: COLORS.glassInputFill,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.95)',
    borderRadius: RADIUS.input,
    paddingHorizontal: 14,
    paddingVertical: 11,
    fontSize: 14,
    color: COLORS.labelPrimary,
  },
});
