/** CueLearn 原创「光谱书签」四段彩虹学习环（直径 216 dp、轨宽 18 dp、弧段插值渐变）。
 *
 * 严格遵循第 2.1 / 2.3 / 6.1 节设计规则：
 * - 单条连续圆形轨道按任务份额分为四段，从 12 点方向（-90°）顺时针填充；
 * - 零目标段不占角度，进度为零不画端点，整圆自动防 360° 起终点重合；
 * - 环心显示「重点复习 X 词」，下方独立展示「今日 D/G 项」与「已评估 scored/eligible 词」，严禁混用进度与风险；
 * - 大字号（fontScale >= 1.4）时自动将环心数字移至环外，并提供 TalkBack 等价文本摘要。
 */
import React from 'react';
import { PixelRatio, Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Line, Path } from 'react-native-svg';

import { SPECTRUM_BANDS, useAppTheme } from '../theme/tokens';
import type { SummaryResponseV3 } from '../types/models';
import {
  buildGradientArcSlices,
  buildRingAccessibilitySummary,
  polarToCartesian,
} from '../utils/ringMath';

interface Props {
  summary: SummaryResponseV3;
  size?: number;
  strokeWidth?: number;
  onPressCenter: () => void;
}

export function SpectrumLoop({
  summary,
  size = 216,
  strokeWidth = 18,
  onPressCenter,
}: Props) {
  const { palette } = useAppTheme();
  const fontScale = PixelRatio.getFontScale();
  const moveCenterOutside = fontScale >= 1.4;

  const cx = size / 2;
  const cy = size / 2;
  const radius = (size - strokeWidth - 6) / 2;
  const activeSegments = summary.segments.filter((s) => s.goal > 0 && s.start_deg !== null);

  const a11ySummary = buildRingAccessibilitySummary(summary);
  const nowRisk = summary.risk.now;
  const riskLine =
    nowRisk.eligible === 0
      ? '暂无可评估词'
      : nowRisk.scored > 0
        ? `已评估 ${nowRisk.scored}/${nowRisk.eligible} 词`
        : `待积累记录 (${nowRisk.eligible} 词)`;

  const totalLine =
    summary.total.goal === 0
      ? summary.empty_message || '暂无计划'
      : `今日 ${summary.total.done}/${summary.total.goal} 项`;

  return (
    <View style={styles.wrap}>
      <Pressable
        onPress={onPressCenter}
        accessibilityRole="button"
        accessibilityLabel={`${a11ySummary} 点击查看优先复习词表`}
        style={({ pressed }) => [styles.ringPressable, pressed && { opacity: 0.88 }]}
      >
        <Svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
          {/* 低对比底轨 */}
          <Circle
            cx={cx}
            cy={cy}
            r={radius}
            stroke={palette.ringTrack}
            strokeWidth={strokeWidth}
            fill="none"
          />

          {/* 按弧段插值绘制顺着圆周变化的光谱完成弧 */}
          {activeSegments.map((seg) => {
            if (seg.fill_deg <= 0 || seg.start_deg === null) return null;
            const band = SPECTRUM_BANDS[seg.kind];
            const slices = buildGradientArcSlices(
              cx,
              cy,
              radius,
              seg.start_deg,
              seg.fill_deg,
              band.start,
              band.end,
              14
            );
            return slices.map((sl, idx) => (
              <Path
                key={`${seg.kind}-${idx}`}
                d={sl.d}
                stroke={sl.color}
                strokeWidth={strokeWidth}
                strokeLinecap={idx === 0 || idx === slices.length - 1 ? 'round' : 'butt'}
                fill="none"
              />
            ));
          })}

          {/* 清晰的分段书签刻度线（仅在存在多个非零区段时绘制） */}
          {activeSegments.length > 1
            ? activeSegments.map((seg) => {
                if (seg.start_deg === null) return null;
                const inner = polarToCartesian(cx, cy, radius - strokeWidth / 2 - 2, seg.start_deg);
                const outer = polarToCartesian(cx, cy, radius + strokeWidth / 2 + 2, seg.start_deg);
                return (
                  <Line
                    key={`tick-${seg.kind}`}
                    x1={inner.x}
                    y1={inner.y}
                    x2={outer.x}
                    y2={outer.y}
                    stroke={palette.ringTick}
                    strokeWidth={3}
                  />
                );
              })
            : null}
        </Svg>

        {/* 常规字号下环心独立数字区 */}
        {!moveCenterOutside ? (
          <View style={styles.centerOverlay} pointerEvents="none">
            <Text style={[styles.centerLabel, { color: palette.textSecondary }]}>重点复习</Text>
            <Text style={[styles.centerNumber, { color: palette.textPrimary }]}>
              {summary.priority_count}
              <Text style={[styles.centerUnit, { color: palette.textSecondary }]}> 词</Text>
            </Text>
            <Text style={[styles.centerHint, { color: palette.primary }]}>
              {summary.total.closed ? '今日计划已闭环' : '点击查看依据'}
            </Text>
          </View>
        ) : null}
      </Pressable>

      {/* 大字号无障碍适配：将中心数字移至环外避免裁切 */}
      {moveCenterOutside ? (
        <Pressable onPress={onPressCenter} style={styles.outsideCenter}>
          <Text style={[styles.outsideNumber, { color: palette.textPrimary }]}>
            重点复习 {summary.priority_count} 词
          </Text>
        </Pressable>
      ) : null}

      {/* 环下独立展示今日总任务与风险覆盖（严格分离进度与风险） */}
      <View style={styles.metaRow}>
        <View style={[styles.metaChip, { backgroundColor: palette.surfaceElevated, borderColor: palette.border }]}>
          <Text style={[styles.metaText, { color: palette.textPrimary }]}>{totalLine}</Text>
        </View>
        <View style={[styles.metaChip, { backgroundColor: palette.surfaceElevated, borderColor: palette.border }]}>
          <Text style={[styles.metaText, { color: palette.textSecondary }]}>{riskLine}</Text>
        </View>
      </View>

      {/* 光谱区段图例（与四段色带一一对应） */}
      <View style={styles.legendRow}>
        {summary.segments.map((seg) => {
          const band = SPECTRUM_BANDS[seg.kind];
          return (
            <View key={seg.kind} style={styles.legendItem}>
              <View style={[styles.legendDot, { backgroundColor: band.solid }]} />
              <Text style={[styles.legendText, { color: palette.textSecondary }]}>
                {seg.label}
              </Text>
            </View>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    alignItems: 'center',
    gap: 14,
  },
  ringPressable: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  centerOverlay: {
    position: 'absolute',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 18,
  },
  centerLabel: {
    fontSize: 13,
    fontWeight: '600',
  },
  centerNumber: {
    fontSize: 40,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
    letterSpacing: -1,
    marginVertical: 2,
  },
  centerUnit: {
    fontSize: 16,
    fontWeight: '600',
  },
  centerHint: {
    fontSize: 12,
    fontWeight: '600',
    marginTop: 2,
  },
  outsideCenter: {
    paddingVertical: 6,
  },
  outsideNumber: {
    fontSize: 22,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  metaRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'center',
    gap: 8,
  },
  metaChip: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 999,
    borderWidth: 1,
  },
  metaText: {
    fontSize: 13,
    fontWeight: '600',
    fontVariant: ['tabular-nums'],
  },
  legendRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'center',
    gap: 14,
  },
  legendItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  legendDot: {
    width: 10,
    height: 10,
    borderRadius: 3,
  },
  legendText: {
    fontSize: 12.5,
    fontWeight: '600',
  },
});
