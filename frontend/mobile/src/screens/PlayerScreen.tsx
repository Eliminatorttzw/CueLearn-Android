/** 本地视频播放与逐句双语字幕页面（Apple iOS 26 亮色 Liquid Glass 风格）。 */
import { Ionicons } from '@expo/vector-icons';
import { BlurView } from 'expo-blur';
import * as DocumentPicker from 'expo-document-picker';
import { LinearGradient } from 'expo-linear-gradient';
import { useVideoPlayer, VideoView } from 'expo-video';
import React, { useEffect, useRef, useState } from 'react';
import {
  Alert,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { GlassButton, GlassCard, GlassPill } from '../components/LiquidGlass';
import { lookupLocalWord, normalizeWord } from '../data/courseDictionary';
import { collectWordWithContext, recordStudyBehavior } from '../services/api';
import {
  persistSubtitleForMedia,
  readLocalSubtitleText,
  updateMediaProgress,
} from '../services/storage';
import { COLORS, RADIUS } from '../theme/colors';
import type { AuthSession, LocalMediaEntry, ReplayTarget, SubtitleCue } from '../types/models';
import { formatSeconds, parseSubtitleText } from '../utils/subtitleParser';

interface Props {
  baseUrl: string;
  session: AuthSession;
  media: LocalMediaEntry;
  replayTarget?: ReplayTarget | null;
  onBack: (replaySucceeded?: boolean) => void;
  onWordCollected: () => void;
  onMediaUpdated: () => void;
}

export function PlayerScreen({
  baseUrl,
  session,
  media,
  replayTarget,
  onBack,
  onWordCollected,
  onMediaUpdated,
}: Props) {
  const [cues, setCues] = useState<SubtitleCue[]>([]);
  const [subtitleHash, setSubtitleHash] = useState(media.subtitleHash);
  const [currentTime, setCurrentTime] = useState(
    replayTarget ? replayTarget.startSeconds : media.lastPositionSeconds
  );
  const [selectedWord, setSelectedWord] = useState<string | null>(null);
  const [selectedMeaning, setSelectedMeaning] = useState('');
  const [selectedPhonetic, setSelectedPhonetic] = useState('');
  const [selectedCue, setSelectedCue] = useState<SubtitleCue | null>(null);
  const [savingWord, setSavingWord] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const wordOpenAtRef = useRef<number>(Date.now());
  const replayConfirmedRef = useRef<boolean>(false);

  const player = useVideoPlayer(media.videoUri, (p) => {
    p.loop = false;
    p.timeUpdateEventInterval = 0.25;
    const initSec = replayTarget ? replayTarget.startSeconds : media.lastPositionSeconds;
    if (initSec > 0) {
      p.currentTime = initSec;
    }
    p.play();
  });

  useEffect(() => {
    let active = true;
    (async () => {
      const txt = await readLocalSubtitleText(media.subtitleUri);
      if (active && txt) {
        setCues(parseSubtitleText(txt));
      }
    })();
    return () => {
      active = false;
    };
  }, [media.subtitleUri]);

  useEffect(() => {
    const sub = player.addListener('timeUpdate', (payload) => {
      const sec = payload.currentTime ?? 0;
      setCurrentTime(sec);
      if (
        replayTarget &&
        !replayConfirmedRef.current &&
        Math.abs(sec - replayTarget.startSeconds) <= 2.5
      ) {
        replayConfirmedRef.current = true;
        recordStudyBehavior(baseUrl, session, {
          word: replayTarget.word,
          eventType: 'context_replay',
          durationMs: Math.max(
            2000,
            Math.round((replayTarget.endSeconds - replayTarget.startSeconds) * 1000)
          ),
        }).catch(() => {});
      }
    });
    return () => {
      sub.remove();
    };
  }, [player, replayTarget, baseUrl, session]);

  const handleLeave = async () => {
    try {
      await updateMediaProgress(session.userId, media.mediaKey, currentTime, player.duration || 0);
      onMediaUpdated();
    } catch {
      // 忽略本地进度保存异常
    }
    onBack(replayConfirmedRef.current);
  };

  /** 导入并关联本地 SRT / VTT 字幕文件。 */
  const handleImportSubtitle = async () => {
    try {
      const res = await DocumentPicker.getDocumentAsync({
        type: ['*/*'],
        copyToCacheDirectory: true,
        multiple: false,
      });
      if (res.canceled || !res.assets?.length) return;
      const asset = res.assets[0];
      const saved = await persistSubtitleForMedia(
        session.userId,
        media.mediaKey,
        asset.uri,
        asset.name
      );
      const parsed = parseSubtitleText(saved.subtitleText);
      if (parsed.length === 0) {
        Alert.alert('字幕解析为空', '请选择标准 UTF-8 编码的 .srt 或 .vtt 字幕文件');
        return;
      }
      setCues(parsed);
      setSubtitleHash(saved.subtitleHash);
      onMediaUpdated();
      setToastMsg(`已导入 ${parsed.length} 句双语字幕`);
    } catch (err) {
      Alert.alert('导入字幕失败', err instanceof Error ? err.message : '请重试');
    }
  };

  /** 点击某条字幕跳转播放并上报原句回听行为。 */
  const handleSeekCue = (cue: SubtitleCue) => {
    player.currentTime = cue.startSeconds;
    player.play();
    setCurrentTime(cue.startSeconds);
    const tokens = cue.english.split(/\s+/);
    for (const tk of tokens) {
      const entry = lookupLocalWord(tk);
      if (entry) {
        recordStudyBehavior(baseUrl, session, {
          word: entry.word,
          eventType: 'context_replay',
          durationMs: Math.max(1500, Math.round((cue.endSeconds - cue.startSeconds) * 1000)),
        }).catch(() => {});
        break;
      }
    }
  };

  /** 点击字幕单词打开液态玻璃词卡并上报查词事件。 */
  const handleTapWord = (rawToken: string, cue: SubtitleCue) => {
    const word = normalizeWord(rawToken);
    if (!word || word.length < 2) return;
    player.pause();
    const dict = lookupLocalWord(word);
    setSelectedWord(word);
    setSelectedPhonetic(dict?.phonetic ?? '');
    setSelectedMeaning(dict?.meaning ?? '');
    setSelectedCue(cue);
    setToastMsg(null);
    wordOpenAtRef.current = Date.now();

    recordStudyBehavior(baseUrl, session, {
      word,
      eventType: 'word_lookup',
      durationMs: 1500,
    }).catch(() => {});
  };

  /** 将单词与原句时间戳同步写入 PocketBase。 */
  const handleCollectWord = async () => {
    if (!selectedWord || !selectedCue) return;
    if (!selectedMeaning.trim()) {
      Alert.alert('请填写词义', '内置词典未收录该词，请手动填写中文释义后再收藏。');
      return;
    }
    setSavingWord(true);
    try {
      const dwellMs = Math.max(1000, Date.now() - wordOpenAtRef.current);
      await collectWordWithContext(baseUrl, session, {
        word: selectedWord,
        meaning: selectedMeaning,
        mediaKey: media.mediaKey,
        mediaTitle: media.title,
        subtitleHash: subtitleHash || 'local',
        sentenceIndex: selectedCue.index,
        startSeconds: selectedCue.startSeconds,
        endSeconds: selectedCue.endSeconds,
        sentence: selectedCue.english,
      });
      await recordStudyBehavior(baseUrl, session, {
        word: selectedWord,
        eventType: 'study_dwell',
        durationMs: dwellMs,
      }).catch(() => {});
      onWordCollected();
      setToastMsg(`已收藏 “${selectedWord}” (${formatSeconds(selectedCue.startSeconds)})`);
      setSelectedWord(null);
      player.play();
    } catch (err) {
      Alert.alert('收藏失败', err instanceof Error ? err.message : '请检查网络后重试');
    } finally {
      setSavingWord(false);
    }
  };

  const activeCueIndex = cues.findIndex(
    (c) => currentTime >= c.startSeconds - 0.15 && currentTime <= c.endSeconds + 0.3
  );

  return (
    <View style={styles.root}>
      {/* iOS 悬浮液态玻璃导航栏 */}
      <View style={styles.topBar}>
        <Pressable style={styles.circleGlassBtn} onPress={handleLeave}>
          <Ionicons name="chevron-back" size={22} color={COLORS.labelPrimary} />
        </Pressable>
        <Text style={styles.topTitle} numberOfLines={1}>
          {replayTarget ? `回听原句 · ${replayTarget.word}` : media.title}
        </Text>
        <Pressable style={styles.subGlassPill} onPress={handleImportSubtitle}>
          <Text style={styles.subGlassPillText}>{cues.length > 0 ? '换字幕' : '导入字幕'}</Text>
        </Pressable>
      </View>

      {/* 圆角玻璃边框 16:9 本地播放器 */}
      <View style={styles.videoShell}>
        <View style={styles.videoWrap}>
          <VideoView player={player} style={styles.video} nativeControls contentFit="contain" />
        </View>
      </View>

      {replayTarget ? (
        <View style={{ paddingHorizontal: 16, marginTop: 10 }}>
          <GlassCard variant="tintedBlue" radius={18} contentStyle={styles.replayNoticeRow}>
            <Text style={styles.replayNoticeText} numberOfLines={2}>
              已定位至 {formatSeconds(replayTarget.startSeconds)}：“{replayTarget.sentence}”
            </Text>
            <GlassButton title="返回练习" compact onPress={handleLeave} />
          </GlassCard>
        </View>
      ) : null}

      {toastMsg ? (
        <View style={{ paddingHorizontal: 16, marginTop: 8 }}>
          <GlassCard variant="tintedGreen" radius={14} contentStyle={{ paddingVertical: 9, paddingHorizontal: 14 }}>
            <Text style={styles.toastText}>{toastMsg}</Text>
          </GlassCard>
        </View>
      ) : null}

      {/* 字幕列表标题栏 */}
      <View style={styles.subHeader}>
        <Text style={styles.subHeaderTitle}>逐句字幕 · 点句回听 · 点词查词</Text>
        <GlassPill label="英 / 中" tone="blue" />
      </View>

      <ScrollView
        style={styles.cueList}
        contentContainerStyle={styles.cueListContent}
        showsVerticalScrollIndicator={false}
      >
        {cues.length === 0 ? (
          <GlassCard variant="regular" radius={22} contentStyle={{ gap: 14 }}>
            <Text style={styles.emptyCueText}>
              当前视频尚未关联字幕。点击右上角“导入字幕”选择 cuelearn_demo_context.srt 即可逐句高亮并点词收藏。
            </Text>
            <GlassButton title="选择本地 SRT / VTT 字幕" variant="glass" icon="document-text-outline" onPress={handleImportSubtitle} />
          </GlassCard>
        ) : (
          cues.map((cue, idx) => {
            const isActive = idx === activeCueIndex;
            const tokens = cue.english.split(/\s+/);
            return (
              <Pressable
                key={cue.index}
                style={[styles.cueRow, isActive && styles.cueRowActive]}
                onPress={() => handleSeekCue(cue)}
              >
                {isActive ? <View style={styles.activeGlowBar} /> : null}
                <Text style={[styles.cueTime, isActive && styles.cueTimeActive]}>
                  {formatSeconds(cue.startSeconds)}
                </Text>
                <View style={{ flex: 1, gap: 4 }}>
                  <View style={styles.tokenWrap}>
                    {tokens.map((tk, tIdx) => {
                      const isKnownTarget = lookupLocalWord(tk) !== null;
                      return (
                        <Pressable
                          key={`${cue.index}-${tIdx}`}
                          onPress={() => handleTapWord(tk, cue)}
                          style={isKnownTarget ? styles.targetTokenChip : styles.plainToken}
                        >
                          <Text
                            style={[
                              styles.cueEnglish,
                              isActive && styles.cueEnglishActive,
                              isKnownTarget && styles.targetTokenText,
                            ]}
                          >
                            {tk}{' '}
                          </Text>
                        </Pressable>
                      );
                    })}
                  </View>
                  {cue.chinese ? <Text style={styles.cueChinese}>{cue.chinese}</Text> : null}
                </View>
              </Pressable>
            );
          })
        )}
      </ScrollView>

      {/* iOS 26 悬浮液态玻璃底部词卡抽屉 */}
      {selectedWord && selectedCue ? (
        <View style={styles.sheetShadowWrap}>
          <View style={styles.sheetClip}>
            <BlurView
              intensity={65}
              tint="light"
              experimentalBlurMethod={Platform.OS === 'android' ? 'dimezisBlurView' : 'none'}
              style={StyleSheet.absoluteFill}
            />
            <LinearGradient
              colors={['rgba(255,255,255,0.94)', 'rgba(244,249,255,0.84)', 'rgba(255,255,255,0.92)']}
              style={StyleSheet.absoluteFill}
            />
            <View style={styles.sheetBody}>
              <View style={styles.sheetHandle} />
              <View style={styles.sheetHeader}>
                <View style={{ gap: 4 }}>
                  <Text style={styles.sheetWord}>{selectedWord}</Text>
                  {selectedPhonetic ? (
                    <GlassPill label={selectedPhonetic} tone="neutral" />
                  ) : null}
                </View>
                <Pressable
                  style={styles.closeGlassBtn}
                  onPress={() => {
                    setSelectedWord(null);
                    player.play();
                  }}
                >
                  <Ionicons name="close" size={18} color={COLORS.labelSecondary} />
                </Pressable>
              </View>

              <TextInput
                style={styles.meaningInput}
                value={selectedMeaning}
                onChangeText={setSelectedMeaning}
                placeholder="输入或编辑中文释义"
                placeholderTextColor={COLORS.labelTertiary}
              />
              <Text style={styles.sheetHint}>
                收藏时会同步保存原句与时间点（{formatSeconds(selectedCue.startSeconds)}）至 PocketBase。
              </Text>

              <GlassButton
                title="收藏这个词和原句"
                icon="bookmark"
                onPress={handleCollectWord}
                loading={savingWord}
              />
            </View>
          </View>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 10,
    gap: 10,
  },
  circleGlassBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: 'rgba(255,255,255,0.82)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.95)',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: COLORS.shadow,
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.08,
    shadowRadius: 8,
    elevation: 2,
  },
  topTitle: {
    fontSize: 17,
    fontWeight: '700',
    color: COLORS.labelPrimary,
    flex: 1,
    textAlign: 'center',
  },
  subGlassPill: {
    backgroundColor: 'rgba(255,255,255,0.82)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.95)',
    paddingHorizontal: 13,
    paddingVertical: 8,
    borderRadius: RADIUS.pill,
  },
  subGlassPillText: {
    color: COLORS.systemBlue,
    fontSize: 13,
    fontWeight: '700',
  },
  videoShell: {
    paddingHorizontal: 16,
  },
  videoWrap: {
    width: '100%',
    aspectRatio: 16 / 9,
    borderRadius: 22,
    overflow: 'hidden',
    backgroundColor: '#0F172A',
    borderWidth: 1.5,
    borderColor: 'rgba(255,255,255,0.88)',
    shadowColor: COLORS.shadow,
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.14,
    shadowRadius: 18,
    elevation: 6,
  },
  video: {
    width: '100%',
    height: '100%',
  },
  replayNoticeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 10,
    padding: 12,
  },
  replayNoticeText: {
    color: COLORS.labelPrimary,
    fontSize: 13,
    fontWeight: '600',
    flex: 1,
  },
  toastText: {
    color: COLORS.systemGreenText,
    fontSize: 13,
    fontWeight: '700',
  },
  subHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 18,
    paddingTop: 12,
    paddingBottom: 8,
  },
  subHeaderTitle: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.labelSecondary,
  },
  cueList: {
    flex: 1,
  },
  cueListContent: {
    paddingHorizontal: 16,
    paddingBottom: 28,
    gap: 8,
  },
  emptyCueText: {
    color: COLORS.labelSecondary,
    fontSize: 14,
    lineHeight: 22,
  },
  cueRow: {
    flexDirection: 'row',
    paddingVertical: 12,
    paddingHorizontal: 14,
    borderRadius: 20,
    gap: 10,
    backgroundColor: 'rgba(255,255,255,0.46)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.65)',
    position: 'relative',
  },
  cueRowActive: {
    backgroundColor: 'rgba(255,255,255,0.88)',
    borderColor: COLORS.systemBlueBorder,
    shadowColor: COLORS.systemBlue,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.12,
    shadowRadius: 14,
    elevation: 3,
  },
  activeGlowBar: {
    position: 'absolute',
    left: 4,
    top: 12,
    bottom: 12,
    width: 4,
    borderRadius: 2,
    backgroundColor: COLORS.systemBlue,
  },
  cueTime: {
    fontSize: 12,
    color: COLORS.labelTertiary,
    width: 40,
    marginTop: 3,
    fontVariant: ['tabular-nums'],
    fontWeight: '600',
  },
  cueTimeActive: {
    color: COLORS.systemBlue,
    fontWeight: '700',
  },
  tokenWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
  },
  plainToken: {
    paddingVertical: 1,
  },
  targetTokenChip: {
    backgroundColor: COLORS.systemBlueGlass,
    borderWidth: 1,
    borderColor: COLORS.systemBlueBorder,
    borderRadius: 8,
    paddingHorizontal: 6,
    paddingVertical: 1,
    marginRight: 3,
    marginVertical: 1,
  },
  cueEnglish: {
    fontSize: 15.5,
    lineHeight: 23,
    color: COLORS.labelPrimary,
  },
  cueEnglishActive: {
    fontWeight: '600',
  },
  targetTokenText: {
    color: COLORS.systemBlueDeep,
    fontWeight: '700',
  },
  cueChinese: {
    fontSize: 13,
    color: COLORS.labelSecondary,
    lineHeight: 19,
  },
  sheetShadowWrap: {
    paddingHorizontal: 12,
    paddingBottom: 10,
    shadowColor: COLORS.shadow,
    shadowOffset: { width: 0, height: -8 },
    shadowOpacity: 0.14,
    shadowRadius: 24,
    elevation: 12,
  },
  sheetClip: {
    borderRadius: 28,
    overflow: 'hidden',
    borderWidth: 1.5,
    borderColor: 'rgba(255,255,255,0.96)',
  },
  sheetBody: {
    padding: 20,
    gap: 12,
  },
  sheetHandle: {
    alignSelf: 'center',
    width: 38,
    height: 4,
    borderRadius: 2,
    backgroundColor: 'rgba(60,60,67,0.22)',
    marginBottom: 2,
  },
  sheetHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  sheetWord: {
    fontSize: 28,
    fontWeight: '800',
    color: COLORS.labelPrimary,
    letterSpacing: -0.6,
  },
  closeGlassBtn: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: 'rgba(118,118,128,0.12)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  meaningInput: {
    backgroundColor: 'rgba(255,255,255,0.85)',
    borderWidth: 1,
    borderColor: COLORS.separator,
    borderRadius: 14,
    paddingHorizontal: 14,
    paddingVertical: 11,
    fontSize: 15,
    color: COLORS.labelPrimary,
  },
  sheetHint: {
    fontSize: 12,
    color: COLORS.labelSecondary,
  },
});
