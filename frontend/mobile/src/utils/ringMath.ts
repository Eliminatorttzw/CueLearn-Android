/** 彩虹学习环弧段几何计算、光谱颜色插值与快照版本防乱序回退工具（纯 TypeScript，便于自动化单测）。 */
import type { SegmentKind, SegmentProgressV3, SummaryResponseV3 } from '../types/models';

export interface ArcSlice {
  d: string;
  color: string;
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '');
  const num = parseInt(clean, 16);
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

export function interpolateHex(hexA: string, hexB: string, t: number): string {
  const clamped = Math.max(0, Math.min(1, t));
  const [r1, g1, b1] = hexToRgb(hexA);
  const [r2, g2, b2] = hexToRgb(hexB);
  const r = Math.round(r1 + (r2 - r1) * clamped);
  const g = Math.round(g1 + (g2 - g1) * clamped);
  const b = Math.round(b1 + (b2 - b1) * clamped);
  return `#${((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1)}`;
}

/** 极坐标转 SVG 笛卡尔坐标（0° 指向正右，-90° 指向 12 点方向）。 */
export function polarToCartesian(cx: number, cy: number, r: number, angleDeg: number): { x: number; y: number } {
  const rad = (angleDeg * Math.PI) / 180;
  return {
    x: cx + r * Math.cos(rad),
    y: cy + r * Math.sin(rad),
  };
}

/** 生成从 startDeg 到 endDeg 的单段 SVG 圆弧路径（严格避免 360° 起终点重合）。 */
export function describeArcPath(
  cx: number,
  cy: number,
  r: number,
  startDeg: number,
  endDeg: number
): string {
  const sweep = Math.min(Math.max(endDeg - startDeg, 0), 359.8);
  if (sweep <= 0.01) return '';
  const start = polarToCartesian(cx, cy, r, startDeg);
  const end = polarToCartesian(cx, cy, r, startDeg + sweep);
  const largeArc = sweep > 180 ? 1 : 0;
  return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r.toFixed(2)} ${r.toFixed(2)} 0 ${largeArc} 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
}

/** 按弧度分段插值构建顺着圆周变化的光谱色弧段，避免线性渐变在圆环上的投影失真。 */
export function buildGradientArcSlices(
  cx: number,
  cy: number,
  r: number,
  startDeg: number,
  fillDeg: number,
  startHex: string,
  endHex: string,
  steps = 12
): ArcSlice[] {
  if (fillDeg <= 0.05) return [];
  const count = Math.max(2, Math.min(steps, Math.ceil(fillDeg / 10)));
  const clampedFill = Math.min(fillDeg, 359.6);
  const stepAngle = clampedFill / count;
  const slices: ArcSlice[] = [];
  for (let i = 0; i < count; i++) {
    const a0 = startDeg + i * stepAngle;
    // 略微重叠 0.6° 消除相邻小弧之间的抗锯齿缝隙
    const a1 = Math.min(startDeg + clampedFill, a0 + stepAngle + 0.6);
    const d = describeArcPath(cx, cy, r, a0, a1);
    if (!d) continue;
    const t = count === 1 ? 0.5 : i / (count - 1);
    slices.push({ d, color: interpolateHex(startHex, endHex, t) });
  }
  return slices;
}

/** 防止乱序晚到的旧汇总快照覆盖较新版本（T09 乱序保护）。 */
export function shouldAcceptSummaryUpdate(
  current: SummaryResponseV3 | null,
  incoming: SummaryResponseV3
): boolean {
  if (!current) return true;
  if (current.date !== incoming.date) return true;
  if (incoming.plan_version > current.plan_version) return true;
  if (incoming.plan_version < current.plan_version) return false;
  return incoming.summary_version >= current.summary_version;
}

/** 格式化百分比（分母为 0 或 null 时返回“暂无数据”，严禁显示虚构 0%）。 */
export function formatRatioLabel(rate: number | null): string {
  if (rate === null || Number.isNaN(rate)) return '暂无数据';
  return `${Math.round(rate * 100)}%`;
}

/** 汇总四段中某个区段的文本描述（供 TalkBack 无障碍朗读与文本等价视图使用）。 */
export function buildRingAccessibilitySummary(summary: SummaryResponseV3): string {
  if (summary.total.goal === 0) {
    return `${summary.date} 暂无到期任务，重点复习 ${summary.priority_count} 词。`;
  }
  const segTexts = summary.segments
    .filter((s: SegmentProgressV3) => s.goal > 0)
    .map((s: SegmentProgressV3) => `${s.label} ${s.done}/${s.goal}`)
    .join('，');
  const nowRisk = summary.risk.now;
  const riskPart =
    nowRisk.scored > 0
      ? `即时风险已评估 ${nowRisk.scored}/${nowRisk.eligible} 词，高风险 ${nowRisk.high ?? 0} 词`
      : '即时风险正在积累记录';
  return `${summary.date} 今日完成 ${summary.total.done}/${summary.total.goal} 项，重点复习 ${summary.priority_count} 词。明细：${segTexts}。${riskPart}。`;
}

export const SEGMENT_ORDER: SegmentKind[] = ['review', 'context', 'transfer', 'recheck'];
