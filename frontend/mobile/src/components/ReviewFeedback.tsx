/** 7 级差异化教学反馈卡片（图标 + 标题 + 客观判分 + 真实证据列表 + 易混对比 + 替代动作）。 */
import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { RADIUS, useAppTheme } from '../theme/tokens';
import type { AlternativeActionV3, ReviewSubmitResponseV3 } from '../types/models';

export function ReviewFeedback({
  result,
  onSelectAlternative,
}: {
  result: ReviewSubmitResponseV3;
  onSelectAlternative?: (alt: AlternativeActionV3) => void;
}) {
  const { palette } = useAppTheme();

  const isError = result.first_answer_wrong === 1;
  const isWarning =
    !isError &&
    (result.branch_code === 'P4_high_risk_or_low_conf' ||
      result.branch_code === 'P3_assisted_correct' ||
      result.branch_code === 'P5_transfer_weak');
  const isSuccess = !isError && result.branch_code === 'P6_low_risk_transfer';

  const bg = isError
    ? palette.dangerBg
    : isWarning
      ? palette.warningBg
      : isSuccess
        ? palette.successBg
        : palette.infoBg;

  const border = isError
    ? palette.dangerBorder
    : isWarning
      ? palette.warningBorder
      : isSuccess
        ? palette.successBorder
        : palette.infoBorder;

  const accent = isError
    ? palette.danger
    : isWarning
      ? palette.warning
      : isSuccess
        ? palette.success
        : palette.info;

  const iconName: keyof typeof Ionicons.glyphMap = isError
    ? 'close-circle'
    : isWarning
      ? 'alert-circle'
      : isSuccess
        ? 'checkmark-circle'
        : 'information-circle';

  return (
    <View style={[styles.card, { backgroundColor: bg, borderColor: border }]}>
      <View style={styles.topRow}>
        <View style={styles.titleWrap}>
          <Ionicons name={iconName} size={22} color={accent} />
          <Text style={[styles.title, { color: palette.textPrimary }]}>{result.feedback_title}</Text>
        </View>
        {result.p_error !== null ? (
          <View style={[styles.probPill, { borderColor: border, backgroundColor: palette.surface }]}>
            <Text style={[styles.probText, { color: accent }]}>
              风险 {(result.p_error * 100).toFixed(1)}%
            </Text>
          </View>
        ) : null}
      </View>

      <Text style={[styles.message, { color: palette.textPrimary }]}>{result.feedback_message}</Text>

      <View style={[styles.gradeBox, { backgroundColor: palette.surface, borderColor: palette.border }]}>
        <Text style={[styles.gradeLine, { color: palette.textPrimary }]}>
          客观判分：{result.first_answer_wrong === 0 ? '答对' : '答错'} · 正确答案{' '}
          {String.fromCharCode(65 + result.correct_index)}
          {!result.is_independent ? '（辅助作答）' : ''}
        </Text>
        <Text style={[styles.explanation, { color: palette.textSecondary }]}>
          解析：{result.explanation}
        </Text>
        {result.contrast_hint ? (
          <Text style={[styles.contrast, { color: palette.primary }]}>
            辨析提示：{result.contrast_hint}
          </Text>
        ) : null}
      </View>

      {result.evidence_texts.length > 0 ? (
        <View style={styles.evidenceList}>
          <Text style={[styles.evidenceHeading, { color: palette.textSecondary }]}>
            推荐依据（{result.model_version ? `模型 ${result.model_version}` : '规则策略'}）
          </Text>
          {result.evidence_texts.map((ev, idx) => (
            <View key={idx} style={styles.evidenceItem}>
              <View style={[styles.bullet, { backgroundColor: accent }]} />
              <Text style={[styles.evidenceText, { color: palette.textSecondary }]}>{ev}</Text>
            </View>
          ))}
        </View>
      ) : null}

      {result.recheck_scheduled ? (
        <View style={[styles.recheckBanner, { backgroundColor: palette.surface, borderColor: palette.border }]}>
          <Ionicons name="calendar-outline" size={16} color={palette.primary} />
          <Text style={[styles.recheckText, { color: palette.textSecondary }]}>
            已安排 24 小时后独立复测，次日返回验证真实记忆保持。
          </Text>
        </View>
      ) : null}

      {result.alternative_actions.length > 0 && onSelectAlternative ? (
        <View style={styles.altWrap}>
          <Text style={[styles.altHeading, { color: palette.textMuted }]}>也可以选择其他安排：</Text>
          <View style={styles.altRow}>
            {result.alternative_actions.map((alt) => (
              <Pressable
                key={alt.action_code}
                onPress={() => onSelectAlternative(alt)}
                accessibilityRole="button"
                accessibilityLabel={`${alt.label}，${alt.description}`}
                style={({ pressed }) => [
                  styles.altChip,
                  {
                    backgroundColor: palette.surface,
                    borderColor: palette.border,
                    opacity: pressed ? 0.75 : 1,
                  },
                ]}
              >
                <Text style={[styles.altChipText, { color: palette.textPrimary }]}>{alt.label}</Text>
              </Pressable>
            ))}
          </View>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: RADIUS.card,
    borderWidth: 1,
    padding: 16,
    gap: 12,
  },
  topRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
    flexWrap: 'wrap',
  },
  titleWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    flex: 1,
  },
  title: {
    fontSize: 18,
    fontWeight: '800',
    flex: 1,
  },
  probPill: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 8,
    borderWidth: 1,
  },
  probText: {
    fontSize: 12.5,
    fontWeight: '700',
    fontVariant: ['tabular-nums'],
  },
  message: {
    fontSize: 14.5,
    lineHeight: 21,
  },
  gradeBox: {
    borderRadius: 12,
    borderWidth: 1,
    padding: 12,
    gap: 6,
  },
  gradeLine: {
    fontSize: 14,
    fontWeight: '700',
  },
  explanation: {
    fontSize: 13.5,
    lineHeight: 20,
  },
  contrast: {
    fontSize: 13,
    lineHeight: 19,
    fontWeight: '600',
  },
  evidenceList: {
    gap: 4,
  },
  evidenceHeading: {
    fontSize: 12.5,
    fontWeight: '700',
  },
  evidenceItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  bullet: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  evidenceText: {
    fontSize: 13,
    flex: 1,
    lineHeight: 19,
  },
  recheckBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    padding: 10,
    borderRadius: 10,
    borderWidth: 1,
  },
  recheckText: {
    fontSize: 12.5,
    flex: 1,
    lineHeight: 18,
  },
  altWrap: {
    gap: 8,
  },
  altHeading: {
    fontSize: 12,
    fontWeight: '600',
  },
  altRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  altChip: {
    paddingHorizontal: 12,
    paddingVertical: 9,
    borderRadius: 10,
    borderWidth: 1,
    minHeight: 40,
    justifyContent: 'center',
  },
  altChipText: {
    fontSize: 13,
    fontWeight: '600',
  },
});
