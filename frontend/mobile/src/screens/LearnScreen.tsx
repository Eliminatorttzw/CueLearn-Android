/** 「学习」本地视频库与导入页面（实色分区，支持视频+字幕顺序导入、失效检测与重新关联）。 */
import { Ionicons } from '@expo/vector-icons';
import * as DocumentPicker from 'expo-document-picker';
import React, { useState } from 'react';
import { Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { ActionButton, EmptyStateBox, SectionHeader, SurfaceCard } from '../components/AppScaffold';
import { isLocalFileAvailable, persistPickedVideo, persistSubtitleForMedia } from '../services/storage';
import { SPACING, useAppTheme } from '../theme/tokens';
import type { LocalMediaEntry } from '../types/models';
import { formatSeconds, parseSubtitleText } from '../utils/subtitleParser';

interface Props {
  userId: string;
  mediaList: LocalMediaEntry[];
  vocabCount: number;
  onMediaImported: (entry: LocalMediaEntry) => void;
  onOpenPlayer: (entry: LocalMediaEntry) => void;
  onGoToVocab: () => void;
}

export function LearnScreen({
  userId,
  mediaList,
  vocabCount,
  onMediaImported,
  onOpenPlayer,
  onGoToVocab,
}: Props) {
  const { palette } = useAppTheme();
  const [importing, setImporting] = useState(false);
  const latestMedia = mediaList[0] ?? null;

  const handleImportVideo = async () => {
    setImporting(true);
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: ['video/mp4', 'video/*'],
        copyToCacheDirectory: true,
        multiple: false,
      });
      if (result.canceled || !result.assets?.length) return;
      const asset = result.assets[0];
      const entry = await persistPickedVideo(userId, asset.uri, asset.name, asset.size);
      onMediaImported(entry);
      onOpenPlayer(entry);
    } catch (err) {
      Alert.alert('导入视频失败', err instanceof Error ? err.message : '请重新选择本地 MP4 文件');
    } finally {
      setImporting(false);
    }
  };

  const handleAttachSubtitle = async (entry: LocalMediaEntry) => {
    try {
      const res = await DocumentPicker.getDocumentAsync({
        type: ['*/*'],
        copyToCacheDirectory: true,
        multiple: false,
      });
      if (res.canceled || !res.assets?.length) return;
      const asset = res.assets[0];
      const saved = await persistSubtitleForMedia(userId, entry.mediaKey, asset.uri, asset.name);
      const parsed = parseSubtitleText(saved.subtitleText);
      if (parsed.length === 0) {
        Alert.alert('字幕解析为空', '请选择 UTF-8 编码的标准 .srt 或 .vtt 字幕文件');
        return;
      }
      onMediaImported({ ...entry, subtitleUri: saved.subtitleUri, subtitleHash: saved.subtitleHash });
      Alert.alert('字幕已关联', `已匹配 ${parsed.length} 句双语字幕，点击视频即可进入学习。`);
    } catch (err) {
      Alert.alert('关联字幕失败', err instanceof Error ? err.message : '请重试');
    }
  };

  return (
    <ScrollView
      style={[styles.root, { backgroundColor: palette.bg }]}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
    >
      <View style={styles.topRow}>
        <View>
          <Text style={[styles.eyebrow, { color: palette.primary }]}>LOCAL MEDIA</Text>
          <Text style={[styles.pageTitle, { color: palette.textPrimary }]}>学习</Text>
        </View>
        <ActionButton
          title="导入视频"
          icon="add-circle-outline"
          compact
          loading={importing}
          onPress={handleImportVideo}
        />
      </View>

      {/* 最近播放 */}
      <SectionHeader title="继续播放" />
      {latestMedia ? (
        <SurfaceCard style={{ gap: 12 }}>
          <View style={styles.heroTop}>
            <View style={[styles.badge, { backgroundColor: palette.primarySoftBg, borderColor: palette.primaryBorder }]}>
              <Text style={{ color: palette.primary, fontSize: 12, fontWeight: '700' }}>
                {latestMedia.subtitleUri ? '已配双语字幕' : '待关联字幕'}
              </Text>
            </View>
            <Text style={{ color: palette.textSecondary, fontSize: 12.5, fontVariant: ['tabular-nums'] }}>
              {formatSeconds(latestMedia.lastPositionSeconds)}
              {latestMedia.durationSeconds > 0 ? ` / ${formatSeconds(latestMedia.durationSeconds)}` : ''}
            </Text>
          </View>
          <Text style={[styles.heroTitle, { color: palette.textPrimary }]} numberOfLines={2}>
            {latestMedia.title}
          </Text>
          {!isLocalFileAvailable(latestMedia.videoUri) ? (
            <Text style={{ color: palette.danger, fontSize: 13 }}>
              本机媒体文件已移动或清理，请点击右上角「导入视频」重新关联。
            </Text>
          ) : null}
          <View style={styles.heroActions}>
            <ActionButton
              title="继续播放"
              icon="play"
              style={{ flex: 1 }}
              onPress={() => onOpenPlayer(latestMedia)}
            />
            <ActionButton
              title={latestMedia.subtitleUri ? '换字幕' : '配字幕'}
              variant="secondary"
              icon="document-text-outline"
              onPress={() => handleAttachSubtitle(latestMedia)}
            />
          </View>
        </SurfaceCard>
      ) : (
        <EmptyStateBox
          icon="film-outline"
          title="尚未导入本地视频"
          description="选择手机中的英语 MP4 与 SRT 字幕（如 cuelearn_demo_context.mp4）。视频留在本机播放，不消耗云端流量。"
          actionTitle="导入第一个视频"
          onAction={handleImportVideo}
        />
      )}

      {/* 词本直达入口（保留旧版学习页快捷复习入口） */}
      <Pressable onPress={onGoToVocab} accessibilityRole="button" accessibilityLabel={`前往词本，共 ${vocabCount} 个词`}>
        <SurfaceCard style={styles.vocabBanner}>
          <View style={[styles.vocabNumBox, { backgroundColor: palette.primarySoftBg, borderColor: palette.primaryBorder }]}>
            <Text style={[styles.vocabNum, { color: palette.primary }]}>{String(vocabCount).padStart(2, '0')}</Text>
          </View>
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={{ color: palette.textPrimary, fontSize: 16, fontWeight: '700' }}>词本与语境复习</Text>
            <Text style={{ color: palette.textSecondary, fontSize: 13 }}>查看全部收藏原句或自选词条开始复习</Text>
          </View>
          <Ionicons name="chevron-forward" size={18} color={palette.textMuted} />
        </SurfaceCard>
      </Pressable>

      {/* 视频资料列表 */}
      <SectionHeader title={`全部本机资料 (${mediaList.length})`} />
      {mediaList.length === 0 ? (
        <SurfaceCard>
          <Text style={{ color: palette.textSecondary, fontSize: 14 }}>导入后的视频将按最近使用顺序保存在这里。</Text>
        </SurfaceCard>
      ) : (
        <SurfaceCard padded={false}>
          {mediaList.map((item, idx) => {
            const exists = isLocalFileAvailable(item.videoUri);
            return (
              <Pressable
                key={item.mediaKey}
                onPress={() => onOpenPlayer(item)}
                style={({ pressed }) => [
                  styles.mediaRow,
                  idx > 0 && { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: palette.divider },
                  pressed && { opacity: 0.78 },
                ]}
              >
                <View style={[styles.thumb, { backgroundColor: palette.surfaceElevated }]}>
                  <Ionicons name={exists ? 'play' : 'warning-outline'} size={18} color={exists ? palette.primary : palette.danger} />
                </View>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={{ color: palette.textPrimary, fontSize: 15.5, fontWeight: '700' }} numberOfLines={1}>
                    {item.title}
                  </Text>
                  <Text style={{ color: exists ? palette.textSecondary : palette.danger, fontSize: 12.5 }}>
                    {exists
                      ? `${item.subtitleUri ? '已配字幕' : '未配字幕'} · 上次看到 ${formatSeconds(item.lastPositionSeconds)}`
                      : '本机文件缺失，点击重新导入恢复'}
                  </Text>
                </View>
                <Ionicons name="chevron-forward" size={18} color={palette.textMuted} />
              </Pressable>
            );
          })}
        </SurfaceCard>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  content: { paddingHorizontal: SPACING.page, paddingTop: 14, paddingBottom: 28, gap: 18 },
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-end' },
  eyebrow: { fontSize: 11.5, fontWeight: '700', letterSpacing: 1 },
  pageTitle: { fontSize: 28, fontWeight: '800', letterSpacing: -0.6, marginTop: 2 },
  heroTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  badge: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 8, borderWidth: 1 },
  heroTitle: { fontSize: 22, fontWeight: '800' },
  heroActions: { flexDirection: 'row', gap: 10 },
  vocabBanner: { flexDirection: 'row', alignItems: 'center', gap: 14 },
  vocabNumBox: {
    width: 50,
    height: 50,
    borderRadius: 12,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  vocabNum: { fontSize: 22, fontWeight: '800', fontVariant: ['tabular-nums'] },
  mediaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 14,
    minHeight: 64,
    gap: 12,
  },
  thumb: { width: 42, height: 42, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
});
