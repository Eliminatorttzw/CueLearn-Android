/** 首页下一项可执行主任务卡片（高对比主按钮 + 理由说明）。 */
import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { useAppTheme } from '../theme/tokens';
import type { NextActionV3 } from '../types/models';
import { ActionButton, SurfaceCard } from './AppScaffold';

const REASON_LABELS: Record<string, string> = {
  recheck_due_now: '24 小时独立复测已到窗口，优先检验隔天保持',
  prior_independent_error: '该词近期曾独立答错，优先巩固',
  high_now_risk: '模型评估即时出错风险较高，建议优先练习',
  scheduled_review: '今日复习计划中的下一项独立词汇任务',
  context_consolidation: '回听收藏原句并完成语境巩固',
  transfer_challenge: '挑战未见过的新语境句子',
  new_user_no_vocab: '先导入本地英语短视频与字幕，点词即可开启复习',
  daily_plan_completed: '今日计划已全部核销，可回看当日正确率与趋势',
  no_due_tasks: '当前没有到期任务，可在词本中自由练习',
};

export function NextTaskCard({
  next,
  onPress,
}: {
  next: NextActionV3;
  onPress: () => void;
}) {
  const { palette } = useAppTheme();
  const reasonText = REASON_LABELS[next.reason_code] || '按今日学习计划推荐的下一项练习';
  const iconName: keyof typeof Ionicons.glyphMap =
    next.kind === 'import_video'
      ? 'folder-open-outline'
      : next.kind === 'daily_review_done'
        ? 'checkmark-done-circle-outline'
        : next.kind === 'recheck'
          ? 'time-outline'
          : 'play-circle-outline';

  return (
    <SurfaceCard style={{ gap: 12 }}>
      <View style={styles.headerRow}>
        <Text style={[styles.eyebrow, { color: palette.primary }]}>下一步建议</Text>
        {next.word ? (
          <View style={[styles.wordTag, { backgroundColor: palette.primarySoftBg, borderColor: palette.primaryBorder }]}>
            <Text style={[styles.wordTagText, { color: palette.primary }]}>{next.word}</Text>
          </View>
        ) : null}
      </View>
      <Text style={[styles.reason, { color: palette.textSecondary }]}>{reasonText}</Text>
      <ActionButton title={next.label} icon={iconName} onPress={onPress} />
    </SurfaceCard>
  );
}

const styles = StyleSheet.create({
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  eyebrow: {
    fontSize: 13,
    fontWeight: '700',
  },
  wordTag: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 8,
    borderWidth: 1,
  },
  wordTagText: {
    fontSize: 13,
    fontWeight: '700',
  },
  reason: {
    fontSize: 14,
    lineHeight: 21,
  },
});
