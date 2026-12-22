/** 四段学习进度明细行（光谱书签色条 + 名称 + 真实分子分母 + 48dp 无障碍点击热区）。 */
import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { SPECTRUM_BANDS, useAppTheme } from '../theme/tokens';
import type { SegmentProgressV3 } from '../types/models';

const SEGMENT_SUBTITLES: Record<SegmentProgressV3['kind'], string> = {
  review: '无提示独立诊断首答',
  context: '原句回听与语境巩固',
  transfer: '未见新语境迁移应用',
  recheck: '24 小时独立记忆复测',
};

export function MetricRow({
  segment,
  onPress,
  showDivider = false,
}: {
  segment: SegmentProgressV3;
  onPress: () => void;
  showDivider?: boolean;
}) {
  const { palette } = useAppTheme();
  const band = SPECTRUM_BANDS[segment.kind];
  const ratio = segment.goal > 0 ? Math.min(1, segment.done / segment.goal) : 0;
  const valueText = segment.goal === 0 ? '今日无此任务' : `${segment.done} / ${segment.goal}`;

  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={`${segment.label}，${valueText}，点击查看该区段任务明细`}
      style={({ pressed }) => [
        styles.row,
        showDivider && { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: palette.divider },
        pressed && { opacity: 0.78 },
      ]}
    >
      <View style={[styles.bookmarkBar, { backgroundColor: band.solid }]} />
      <View style={styles.mid}>
        <View style={styles.topLine}>
          <Text style={[styles.label, { color: palette.textPrimary }]}>{segment.label}</Text>
          <Text
            style={[
              styles.value,
              {
                color: segment.goal === 0 ? palette.textMuted : palette.textPrimary,
                fontSize: segment.goal === 0 ? 13 : 16,
              },
            ]}
          >
            {valueText}
          </Text>
        </View>
        <Text style={[styles.sub, { color: palette.textSecondary }]}>
          {SEGMENT_SUBTITLES[segment.kind]}
        </Text>
        {segment.goal > 0 ? (
          <View style={[styles.barTrack, { backgroundColor: palette.ringTrack }]}>
            <View
              style={[
                styles.barFill,
                { width: `${Math.round(ratio * 100)}%`, backgroundColor: band.solid },
              ]}
            />
          </View>
        ) : null}
      </View>
      <Ionicons name="chevron-forward" size={18} color={palette.textMuted} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: 64,
    paddingVertical: 12,
    paddingHorizontal: 16,
    gap: 12,
  },
  bookmarkBar: {
    width: 4,
    height: 36,
    borderRadius: 2,
  },
  mid: {
    flex: 1,
    gap: 4,
  },
  topLine: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  label: {
    fontSize: 16,
    fontWeight: '700',
  },
  value: {
    fontWeight: '700',
    fontVariant: ['tabular-nums'],
  },
  sub: {
    fontSize: 12.5,
  },
  barTrack: {
    height: 5,
    borderRadius: 3,
    overflow: 'hidden',
    marginTop: 4,
  },
  barFill: {
    height: '100%',
    borderRadius: 3,
  },
});
