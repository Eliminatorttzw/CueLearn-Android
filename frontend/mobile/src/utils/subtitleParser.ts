/** UTF-8 SRT 与 WebVTT 双语字幕解析及时间码格式化工具。 */
import type { SubtitleCue } from '../types/models';

/** 将 HH:MM:SS,mmm 或 MM:SS.mmm 时间码解析为秒数。 */
function parseTimecode(raw: string): number {
  const cleaned = raw.trim().replace(',', '.');
  const parts = cleaned.split(':');
  if (parts.length === 3) {
    const h = Number(parts[0]) || 0;
    const m = Number(parts[1]) || 0;
    const s = Number(parts[2]) || 0;
    return h * 3600 + m * 60 + s;
  }
  if (parts.length === 2) {
    const m = Number(parts[0]) || 0;
    const s = Number(parts[1]) || 0;
    return m * 60 + s;
  }
  return Number(cleaned) || 0;
}

/** 解析 SRT 或 VTT 文本为结构化逐句双语字幕列表。 */
export function parseSubtitleText(content: string): SubtitleCue[] {
  const normalized = content.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  const blocks = normalized.split(/\n{2,}/);
  const cues: SubtitleCue[] = [];

  for (const rawBlock of blocks) {
    const lines = rawBlock
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean);
    if (lines.length === 0) continue;
    if (lines[0].toUpperCase().startsWith('WEBVTT')) continue;

    const arrowIdx = lines.findIndex((line) => line.includes('-->'));
    if (arrowIdx === -1) continue;

    const timeParts = lines[arrowIdx].split('-->');
    if (timeParts.length < 2) continue;
    const startSeconds = parseTimecode(timeParts[0]);
    const endSeconds = parseTimecode(timeParts[1].split(/\s+/)[0]);
    const textLines = lines.slice(arrowIdx + 1);
    if (textLines.length === 0) continue;

    const english = textLines[0];
    const chinese = textLines.length > 1 ? textLines.slice(1).join(' ') : '';
    cues.push({
      index: cues.length + 1,
      startSeconds,
      endSeconds,
      english,
      chinese,
    });
  }
  return cues;
}

/** 将秒数格式化为 MM:SS，供播放进度与字幕时间码展示。 */
export function formatSeconds(sec: number): string {
  const safe = Math.max(0, Math.floor(sec || 0));
  const m = Math.floor(safe / 60);
  const s = safe % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}
