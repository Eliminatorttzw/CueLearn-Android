/** 学习首页（Apple iOS 26 亮色 Liquid Glass 风格：通透大标题、玻璃听学头卡与分组资料列表）。 */
import { Ionicons } from '@expo/vector-icons';
import * as DocumentPicker from 'expo-document-picker';
import { LinearGradient } from 'expo-linear-gradient';
import React, { useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { GlassButton, GlassCard, GlassPill } from '../components/LiquidGlass';
import { persistPickedVideo } from '../services/storage';
import { COLORS, RADIUS } from '../theme/colors';
import type { LocalMediaEntry } from '../types/models';
import { formatSeconds } from '../utils/subtitleParser';

interface Props {
  userId: string;
  mediaList: LocalMediaEntry[];
  vocabCount: number;
  onMediaImported: (entry: LocalMediaEntry) => void;
  onOpenPlayer: (entry: LocalMediaEntry) => void;
  onGoToVocab: () => void;
}

const WAVE_BARS = [10, 20, 30, 16, 26, 36, 22, 14, 28, 38, 22, 16, 32, 24, 16, 28, 18, 12, 24, 30, 18, 12];

export function LearnScreen({
  userId,
  mediaList,
  vocabCount,
  onMediaImported,
  onOpenPlayer,
  onGoToVocab,
}: Props) {
  const [importing, setImporting] = useState(false);
  const latestMedia = mediaList[0] ?? null;

  /** 使用系统文件选择器导入手机本地 MP4 视频并复制到应用持久目录。 */
  const handleImportVideo = async () => {
    setImporting(true);
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: ['video/mp4', 'video/*'],
        copyToCacheDirectory: true,
        multiple: false,
      });
      if (result.canceled || !result.assets?.length) {
        return;
      }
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

  return (
    <ScrollView style={styles.root} contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
      {/* iOS Large Title 顶栏 + 玻璃胶囊导入按钮 */}
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.headerEyebrow}>CUELEARN</Text>
          <Text style={styles.pageTitle}>学习</Text>
        </View>
        <Pressable
          style={({ pressed }) => [styles.importPill, pressed && { opacity: 0.8 }]}
          onPress={handleImportVideo}
          disabled={importing}
        >
          {importing ? (
            <ActivityIndicator size="small" color={COLORS.systemBlue} />
          ) : (
            <>
              <Ionicons name="add-circle" size={18} color={COLORS.systemBlue} />
              <Text style={styles.importPillText}>导入视频</Text>
            </>
          )}
        </Pressable>
      </View>

      {/* 继续学习：液态玻璃听学主卡 */}
      <Text style={styles.sectionLabel}>继续学习</Text>
      <GlassCard variant="elevated" radius={28} contentStyle={styles.heroCardContent}>
        <LinearGradient
          colors={['rgba(0, 136, 255, 0.14)', 'rgba(88, 86, 214, 0.10)', 'rgba(50, 173, 230, 0.12)']}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={styles.heroStage}
        >
          <View style={styles.heroStageTop}>
            <GlassPill label="LISTENING · IN CONTEXT" tone="blue" />
            {latestMedia?.subtitleUri ? <GlassPill label="已关联字幕" tone="green" /> : null}
          </View>

          <Text style={styles.heroHeadline} numberOfLines={2}>
            {latestMedia ? latestMedia.title : 'In context.'}
          </Text>

          <View style={styles.waveRow}>
            {WAVE_BARS.map((h, i) => (
              <LinearGradient
                key={i}
                colors={
                  i < 11
                    ? ['#38B6FF', COLORS.systemBlue]
                    : ['rgba(0, 136, 255, 0.25)', 'rgba(88, 86, 214, 0.18)']
                }
                style={[styles.waveBar, { height: h }]}
              />
            ))}
          </View>
        </LinearGradient>

        {latestMedia ? (
          <View style={styles.continueFooter}>
            <Text style={styles.mediaMeta}>
              本机视频 · 已学到 {formatSeconds(latestMedia.lastPositionSeconds)}
              {latestMedia.durationSeconds > 0
                ? ` / ${formatSeconds(latestMedia.durationSeconds)}`
                : ''}
            </Text>
            <GlassButton
              title="继续播放"
              icon="play"
              onPress={() => onOpenPlayer(latestMedia)}
            />
          </View>
        ) : (
          <View style={styles.continueFooter}>
            <Text style={styles.mediaMeta}>
              导入手机里的英语 MP4 与 SRT 字幕，视频留存本机播放，生词与复习行为实时同步云端。
            </Text>
            <GlassButton
              title="导入本地视频"
              icon="folder-open"
              onPress={handleImportVideo}
              loading={importing}
            />
          </View>
        )}
      </GlassCard>

      {/* 今日复习：通透浅蓝液态玻璃入口卡 */}
      <Text style={styles.sectionLabel}>今日复习</Text>
      <Pressable onPress={onGoToVocab} style={({ pressed }) => [pressed && { opacity: 0.9 }]}>
        <GlassCard variant="tintedBlue" radius={24} contentStyle={styles.reviewRow}>
          <View style={styles.reviewBadgeCircle}>
            <Text style={styles.reviewCount}>{String(vocabCount).padStart(2, '0')}</Text>
          </View>
          <View style={{ flex: 1, gap: 3 }}>
            <Text style={styles.reviewTitle}>个词可开始自适应复习</Text>
            <Text style={styles.reviewSub}>无提示首答 · AI 预测遗忘风险并动态推题</Text>
          </View>
          <View style={styles.chevronGlass}>
            <Ionicons name="chevron-forward" size={18} color={COLORS.systemBlue} />
          </View>
        </GlassCard>
      </Pressable>

      {/* 最近的资料：iOS 分组玻璃列表 */}
      <Text style={styles.sectionLabel}>最近的资料</Text>
      {mediaList.length === 0 ? (
        <GlassCard variant="regular" radius={22}>
          <Text style={styles.emptyText}>
            导入演示短片 cuelearn_demo_context.mp4 后将自动收纳于此。
          </Text>
        </GlassCard>
      ) : (
        <GlassCard variant="regular" radius={24} contentStyle={{ padding: 6 }}>
          {mediaList.map((item, idx) => (
            <Pressable
              key={item.mediaKey}
              style={({ pressed }) => [
                styles.mediaListRow,
                idx > 0 && styles.rowDivider,
                pressed && styles.rowPressed,
              ]}
              onPress={() => onOpenPlayer(item)}
            >
              <LinearGradient
                colors={['#42B4FF', COLORS.systemBlue]}
                style={styles.mediaThumb}
              >
                <Ionicons name="play" size={18} color={COLORS.white} />
              </LinearGradient>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.rowTitle} numberOfLines={1}>
                  {item.title}
                </Text>
                <Text style={styles.rowSub}>
                  本机可播放 · {item.subtitleUri ? '已配字幕' : '进入后可导入 SRT'}
                </Text>
              </View>
              <Ionicons name="chevron-forward" size={18} color={COLORS.labelTertiary} />
            </Pressable>
          ))}
        </GlassCard>
      )}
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
    paddingBottom: 110,
    gap: 14,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-end',
    marginBottom: 4,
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
  importPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: 'rgba(255,255,255,0.82)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.95)',
    borderRadius: RADIUS.pill,
    paddingHorizontal: 14,
    paddingVertical: 9,
    shadowColor: COLORS.shadow,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.08,
    shadowRadius: 10,
    elevation: 3,
  },
  importPillText: {
    color: COLORS.systemBlue,
    fontSize: 14,
    fontWeight: '700',
  },
  sectionLabel: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.labelSecondary,
    paddingLeft: 4,
    marginTop: 4,
  },
  heroCardContent: {
    padding: 14,
    gap: 14,
  },
  heroStage: {
    borderRadius: 20,
    padding: 18,
    gap: 14,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.75)',
  },
  heroStageTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    flexWrap: 'wrap',
    gap: 6,
  },
  heroHeadline: {
    fontSize: 28,
    fontWeight: '800',
    color: COLORS.labelPrimary,
    letterSpacing: -0.6,
  },
  waveRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    height: 40,
  },
  waveBar: {
    width: 4.5,
    borderRadius: 4,
  },
  continueFooter: {
    paddingHorizontal: 4,
    gap: 12,
  },
  mediaMeta: {
    fontSize: 13,
    color: COLORS.labelSecondary,
    lineHeight: 20,
  },
  reviewRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    padding: 16,
  },
  reviewBadgeCircle: {
    width: 56,
    height: 56,
    borderRadius: 20,
    backgroundColor: 'rgba(255,255,255,0.86)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.96)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  reviewCount: {
    fontSize: 24,
    fontWeight: '800',
    color: COLORS.systemBlue,
    fontVariant: ['tabular-nums'],
  },
  reviewTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: COLORS.labelPrimary,
  },
  reviewSub: {
    fontSize: 12.5,
    color: COLORS.labelSecondary,
  },
  chevronGlass: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: 'rgba(255,255,255,0.78)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  emptyText: {
    color: COLORS.labelSecondary,
    fontSize: 14,
    lineHeight: 20,
  },
  mediaListRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingHorizontal: 12,
    paddingVertical: 12,
    borderRadius: 18,
  },
  rowDivider: {
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.separator,
  },
  rowPressed: {
    backgroundColor: 'rgba(0, 136, 255, 0.06)',
  },
  mediaThumb: {
    width: 44,
    height: 44,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
  },
  rowTitle: {
    fontSize: 15.5,
    fontWeight: '700',
    color: COLORS.labelPrimary,
  },
  rowSub: {
    fontSize: 12.5,
    color: COLORS.labelSecondary,
  },
});
