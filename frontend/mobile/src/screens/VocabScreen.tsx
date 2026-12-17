/** 词本与自适应复习闭环页面（Apple iOS 26 亮色 Liquid Glass 风格）。 */
import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import {
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { GlassButton, GlassCard, GlassPill, type GlassVariant } from '../components/LiquidGlass';
import {
  startAdaptiveReview,
  submitFirstAnswer,
  submitReviewFollowup,
} from '../services/api';
import { COLORS, RADIUS } from '../theme/colors';
import type {
  AuthSession,
  LocalMediaEntry,
  ReplayTarget,
  ReviewStartResponse,
  ReviewSubmitResponse,
  SelfRating,
  VocabItemRecord,
  WordContextRecord,
} from '../types/models';
import { formatSeconds } from '../utils/subtitleParser';

interface Props {
  baseUrl: string;
  session: AuthSession;
  vocabList: VocabItemRecord[];
  contextList: WordContextRecord[];
  mediaList: LocalMediaEntry[];
  replaySucceededCount: number;
  onRefreshData: () => Promise<void>;
  onReplayContext: (target: ReplayTarget) => void;
}

export function VocabScreen({
  baseUrl,
  session,
  vocabList,
  contextList,
  mediaList,
  replaySucceededCount,
  onRefreshData,
  onReplayContext,
}: Props) {
  const [refreshing, setRefreshing] = useState(false);
  const [loading, setLoading] = useState(false);

  const [activeVocab, setActiveVocab] = useState<VocabItemRecord | null>(null);
  const [roundStart, setRoundStart] = useState<ReviewStartResponse | null>(null);
  const [selectedFirstIdx, setSelectedFirstIdx] = useState<number | null>(null);
  const [submitResult, setSubmitResult] = useState<ReviewSubmitResponse | null>(null);

  const [followupChoice, setFollowupChoice] = useState<number | null>(null);
  const [followupDoneMsg, setFollowupDoneMsg] = useState<string | null>(null);
  const [replayCountBaseline, setReplayCountBaseline] = useState(0);

  const findContextForWord = (wordItemId: string): WordContextRecord | undefined =>
    contextList.find((c) => c.word_item === wordItemId);

  /** 发起一轮自适应复习：调用 FastAPI /ai/review/start 获取无提示诊断题。 */
  const handleStartReview = async (item: VocabItemRecord) => {
    setLoading(true);
    try {
      const started = await startAdaptiveReview(baseUrl, session.token, item.id);
      setActiveVocab(item);
      setRoundStart(started);
      setSelectedFirstIdx(null);
      setSubmitResult(null);
      setFollowupChoice(null);
      setFollowupDoneMsg(null);
      setReplayCountBaseline(replaySucceededCount);
    } catch (err) {
      Alert.alert('无法开始复习', err instanceof Error ? err.message : '请检查网络或题库配置');
    } finally {
      setLoading(false);
    }
  };

  /** 提交无提示首答：调用 /ai/review/submit 服务端判分并揭示 AI 预测与动态反馈。 */
  const handleSubmitFirst = async () => {
    if (!roundStart || selectedFirstIdx === null) return;
    setLoading(true);
    try {
      const res = await submitFirstAnswer(
        baseUrl,
        session.token,
        roundStart.round_id,
        selectedFirstIdx
      );
      setSubmitResult(res);
    } catch (err) {
      Alert.alert('提交首答失败', err instanceof Error ? err.message : '请重试');
    } finally {
      setLoading(false);
    }
  };

  /** 点击“听原句”检查本机视频并跳转秒级定位回听。 */
  const handleTriggerReplay = (vocab: VocabItemRecord) => {
    const ctx = findContextForWord(vocab.id);
    if (!ctx) {
      Alert.alert('暂无原句出处', '该词尚未绑定视频原句，可直接查看词义并完成文字练习。');
      return;
    }
    const localMedia = mediaList.find((m) => m.mediaKey === ctx.media_key) ?? mediaList[0];
    if (!localMedia) {
      Alert.alert('本机未找到视频', '请先在“学习”页重新导入该视频文件；缺片时仍可继续完成文字复习。');
      return;
    }
    onReplayContext({
      mediaKey: localMedia.mediaKey,
      startSeconds: ctx.start_seconds,
      endSeconds: ctx.end_seconds,
      sentence: ctx.sentence,
      word: vocab.word,
      returnToReview: true,
    });
  };

  /** 提交三档自评与后续巩固/迁移题结果。 */
  const handleFinishRound = async (rating: SelfRating) => {
    if (!submitResult) return;
    setLoading(true);
    try {
      const didReplay = replaySucceededCount > replayCountBaseline;
      const actionTaken =
        submitResult.feedback_mode === 'low_risk_transfer'
          ? followupChoice !== null
            ? 'transfer_completed'
            : 'transfer_skipped'
          : didReplay
            ? 'replay_and_consolidate'
            : followupChoice !== null
              ? 'consolidate_only'
              : 'skipped_to_rating';

      const res = await submitReviewFollowup(baseUrl, session.token, {
        roundId: submitResult.round_id,
        actionTaken,
        replaySucceeded: didReplay,
        followupSelectedIndex: followupChoice ?? undefined,
        followupStage: submitResult.next_task?.stage === 'transfer' ? 'transfer' : 'consolidation',
        followupItemVersion: submitResult.next_task?.item_version,
        selfRating: rating,
      });
      await onRefreshData();
      const extra =
        res.followup_answered && res.followup_correct !== null
          ? `\n后续练习：${res.followup_correct ? '答对' : '答错'}（${res.followup_explanation ?? ''}）`
          : '';
      setFollowupDoneMsg(`已同步至 PocketBase（round_id: ${res.round_id}）${extra}`);
    } catch (err) {
      Alert.alert('保存失败', err instanceof Error ? err.message : '请重试');
    } finally {
      setLoading(false);
    }
  };

  const handleExitReview = () => {
    setActiveVocab(null);
    setRoundStart(null);
    setSubmitResult(null);
    setFollowupChoice(null);
    setFollowupDoneMsg(null);
  };

  // ==================== 自适应复习详情页 ====================
  if (activeVocab && roundStart) {
    const ctx = findContextForWord(activeVocab.id);
    const didReplay = replaySucceededCount > replayCountBaseline;

    const feedbackVariant: GlassVariant =
      submitResult?.feedback_mode === 'error_remediation'
        ? 'tintedRed'
        : submitResult?.feedback_mode === 'high_risk_replay'
          ? 'tintedOrange'
          : submitResult?.feedback_mode === 'low_risk_transfer'
            ? 'tintedGreen'
            : 'tintedBlue';

    const feedbackTone =
      submitResult?.feedback_mode === 'error_remediation'
        ? 'red'
        : submitResult?.feedback_mode === 'high_risk_replay'
          ? 'orange'
          : submitResult?.feedback_mode === 'low_risk_transfer'
            ? 'green'
            : 'blue';

    return (
      <ScrollView
        style={styles.root}
        contentContainerStyle={styles.content}
        showsVerticalScrollIndicator={false}
      >
        {/* 顶栏返回与 round_id 胶囊 */}
        <View style={styles.reviewTopBar}>
          <Pressable style={styles.backGlassPill} onPress={handleExitReview}>
            <Ionicons name="chevron-back" size={18} color={COLORS.systemBlue} />
            <Text style={styles.backGlassText}>语境复习</Text>
          </Pressable>
          <GlassPill label={roundStart.round_id} tone="neutral" />
        </View>

        {/* 步骤 1：无提示首答诊断题 */}
        {!submitResult ? (
          <GlassCard variant="elevated" radius={28} contentStyle={{ gap: 14 }}>
            <View style={styles.pillRow}>
              <GlassPill
                label={`无提示诊断首答 · ${roundStart.question.item_version}`}
                tone="blue"
              />
              <GlassPill label={`难度 L${roundStart.question.difficulty_level}`} tone="neutral" />
            </View>

            <Text style={styles.targetWordLarge}>{roundStart.word}</Text>
            <Text style={styles.promptText}>{roundStart.question.prompt}</Text>

            <View style={styles.optionList}>
              {roundStart.question.options.map((opt, idx) => {
                const chosen = selectedFirstIdx === idx;
                return (
                  <Pressable
                    key={idx}
                    style={[styles.optionGlassRow, chosen && styles.optionGlassRowSelected]}
                    onPress={() => setSelectedFirstIdx(idx)}
                  >
                    <View style={[styles.optionBadge, chosen && styles.optionBadgeSelected]}>
                      <Text
                        style={[styles.optionLetter, chosen && styles.optionLetterSelected]}
                      >
                        {String.fromCharCode(65 + idx)}
                      </Text>
                    </View>
                    <Text style={[styles.optionText, chosen && styles.optionTextSelected]}>
                      {opt}
                    </Text>
                  </Pressable>
                );
              })}
            </View>

            <GlassButton
              title="提交无提示首答"
              icon="checkmark-circle"
              onPress={handleSubmitFirst}
              loading={loading}
              disabled={selectedFirstIdx === null}
              style={{ marginTop: 4 }}
            />
          </GlassCard>
        ) : (
          /* 步骤 2：AI 预测液态玻璃反馈卡 + 原句回忆 + 动态巩固/迁移 + 三档自评 */
          <View style={{ gap: 14 }}>
            <GlassCard variant={feedbackVariant} radius={26} contentStyle={{ gap: 10 }}>
              <View style={styles.pillRow}>
                <GlassPill
                  label={
                    submitResult.decision_source === 'model'
                      ? `AI 模型预测 · ${submitResult.model_version ?? 'Orange'}`
                      : `默认路径 · ${submitResult.fallback_reason || 'default'}`
                  }
                  tone={feedbackTone}
                />
                {submitResult.p_error !== null ? (
                  <GlassPill
                    label={`出错风险 ${(submitResult.p_error * 100).toFixed(1)}%`}
                    tone={feedbackTone}
                  />
                ) : null}
              </View>

              <Text style={styles.feedbackTitle}>{submitResult.feedback_title}</Text>
              <Text style={styles.feedbackMessage}>{submitResult.feedback_message}</Text>

              <View style={styles.gradePanel}>
                <Text style={styles.gradeLine}>
                  首答判分：{submitResult.first_answer_wrong === 0 ? '✓ 答对' : '✗ 答错'} · 正确答案：
                  {String.fromCharCode(65 + submitResult.correct_index)}
                </Text>
                <Text style={styles.explanationText}>解析：{submitResult.explanation}</Text>
              </View>
            </GlassCard>

            {/* 原句回忆与词义液态玻璃卡 */}
            <GlassCard variant="elevated" radius={26} contentStyle={{ gap: 10 }}>
              <View style={styles.pillRow}>
                <Text style={styles.recallEyebrow}>原句回忆</Text>
                {ctx ? <GlassPill label={formatSeconds(ctx.start_seconds)} tone="blue" /> : null}
              </View>
              <Text style={styles.targetWordLarge}>{activeVocab.word}</Text>
              <Text style={styles.recallSentence}>
                {ctx ? ctx.sentence : '该词条为纯文字收藏，暂未绑定视频原句。'}
              </Text>

              <View style={styles.meaningInline}>
                <Text style={styles.meaningLabel}>词义</Text>
                <Text style={styles.meaningValue}>{activeVocab.meaning || '暂无释义'}</Text>
              </View>

              <GlassButton
                title={didReplay ? '已回听原句 · 再次回听' : '听原句'}
                variant="glass"
                icon="play-circle"
                onPress={() => handleTriggerReplay(activeVocab)}
              />
            </GlassCard>

            {/* AI 动态推荐下一步练习 */}
            {submitResult.next_task ? (
              <GlassCard variant="regular" radius={26} contentStyle={{ gap: 12 }}>
                <GlassPill
                  label={
                    submitResult.next_task.stage === 'transfer'
                      ? 'AI 推荐 · 新语境迁移挑战'
                      : 'AI 推荐 · 原句巩固练习'
                  }
                  tone={submitResult.next_task.stage === 'transfer' ? 'green' : 'blue'}
                />
                <Text style={styles.promptText}>{submitResult.next_task.prompt}</Text>
                <View style={styles.optionList}>
                  {submitResult.next_task.options.map((opt, idx) => {
                    const chosen = followupChoice === idx;
                    return (
                      <Pressable
                        key={idx}
                        style={[styles.optionGlassRow, chosen && styles.optionGlassRowSelected]}
                        onPress={() => setFollowupChoice(idx)}
                      >
                        <View style={[styles.optionBadge, chosen && styles.optionBadgeSelected]}>
                          <Text
                            style={[styles.optionLetter, chosen && styles.optionLetterSelected]}
                          >
                            {String.fromCharCode(65 + idx)}
                          </Text>
                        </View>
                        <Text style={[styles.optionText, chosen && styles.optionTextSelected]}>
                          {opt}
                        </Text>
                      </Pressable>
                    );
                  })}
                </View>
              </GlassCard>
            ) : null}

            {/* 三档玻璃自评胶囊 */}
            {followupDoneMsg ? (
              <GlassCard variant="tintedGreen" radius={24} contentStyle={{ gap: 12 }}>
                <Text style={styles.doneText}>{followupDoneMsg}</Text>
                <GlassButton title="返回词本继续复习" icon="book" onPress={handleExitReview} />
              </GlassCard>
            ) : (
              <GlassCard variant="regular" radius={24} contentStyle={{ gap: 12 }}>
                <Text style={styles.ratingPrompt}>这次回忆得怎么样？（点选完成并同步云端）</Text>
                <View style={styles.ratingRow}>
                  <Pressable
                    style={[
                      styles.ratingGlassBtn,
                      { backgroundColor: COLORS.systemRedGlass, borderColor: COLORS.systemRedBorder },
                    ]}
                    onPress={() => handleFinishRound('forgot')}
                    disabled={loading}
                  >
                    <Text style={[styles.ratingBtnText, { color: COLORS.systemRedText }]}>忘记</Text>
                  </Pressable>
                  <Pressable
                    style={[
                      styles.ratingGlassBtn,
                      {
                        backgroundColor: COLORS.systemOrangeGlass,
                        borderColor: COLORS.systemOrangeBorder,
                      },
                    ]}
                    onPress={() => handleFinishRound('unsure')}
                    disabled={loading}
                  >
                    <Text style={[styles.ratingBtnText, { color: COLORS.systemOrangeText }]}>
                      模糊
                    </Text>
                  </Pressable>
                  <Pressable
                    style={[
                      styles.ratingGlassBtn,
                      {
                        backgroundColor: COLORS.systemGreenGlass,
                        borderColor: COLORS.systemGreenBorder,
                      },
                    ]}
                    onPress={() => handleFinishRound('remembered')}
                    disabled={loading}
                  >
                    <Text style={[styles.ratingBtnText, { color: COLORS.systemGreenText }]}>
                      记得
                    </Text>
                  </Pressable>
                </View>
              </GlassCard>
            )}
          </View>
        )}
      </ScrollView>
    );
  }

  // ==================== 默认词本列表视图 ====================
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
              await onRefreshData();
            } finally {
              setRefreshing(false);
            }
          }}
        />
      }
    >
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.headerEyebrow}>VOCABULARY</Text>
          <Text style={styles.pageTitle}>词本</Text>
        </View>
        <GlassPill label={`共 ${vocabList.length} 词`} tone="blue" />
      </View>

      {vocabList.length === 0 ? (
        <GlassCard variant="regular" radius={24} contentStyle={{ gap: 8 }}>
          <Text style={styles.emptyTitle}>词本还是空的</Text>
          <Text style={styles.emptySub}>
            去“学习”页导入演示视频和 SRT 字幕，点字幕中的蓝色高亮目标词即可收藏并开启 AI 自适应复习。
          </Text>
        </GlassCard>
      ) : (
        vocabList.map((item) => {
          const ctx = findContextForWord(item.id);
          return (
            <GlassCard key={item.id} variant="elevated" radius={24} contentStyle={{ gap: 8 }}>
              <View style={styles.vocabTop}>
                <Text style={styles.vocabWord}>{item.word}</Text>
                {ctx ? <GlassPill label={formatSeconds(ctx.start_seconds)} tone="blue" /> : null}
              </View>
              <Text style={styles.vocabMeaning}>{item.meaning || '暂无释义'}</Text>
              {ctx ? (
                <Text style={styles.vocabSentence} numberOfLines={2}>
                  “{ctx.sentence}”
                </Text>
              ) : null}
              <View style={styles.vocabActions}>
                {ctx ? (
                  <GlassButton
                    title="听原句"
                    variant="glass"
                    icon="volume-medium"
                    compact
                    onPress={() => handleTriggerReplay(item)}
                  />
                ) : null}
                <GlassButton
                  title="开始复习"
                  icon="sparkles"
                  compact
                  onPress={() => handleStartReview(item)}
                  disabled={loading}
                />
              </View>
            </GlassCard>
          );
        })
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
    paddingBottom: 112,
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
  emptyTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: COLORS.labelPrimary,
  },
  emptySub: {
    fontSize: 14,
    color: COLORS.labelSecondary,
    lineHeight: 22,
  },
  vocabTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  vocabWord: {
    fontSize: 25,
    fontWeight: '800',
    color: COLORS.labelPrimary,
    letterSpacing: -0.5,
  },
  vocabMeaning: {
    fontSize: 14.5,
    color: COLORS.labelPrimary,
    fontWeight: '600',
  },
  vocabSentence: {
    fontSize: 13,
    color: COLORS.labelSecondary,
    lineHeight: 20,
  },
  vocabActions: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    gap: 10,
    marginTop: 6,
  },
  reviewTopBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 8,
  },
  backGlassPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: 'rgba(255,255,255,0.82)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.95)',
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: RADIUS.pill,
  },
  backGlassText: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.systemBlue,
  },
  pillRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: 8,
  },
  targetWordLarge: {
    fontSize: 34,
    fontWeight: '800',
    color: COLORS.labelPrimary,
    letterSpacing: -0.8,
  },
  promptText: {
    fontSize: 16,
    color: COLORS.labelPrimary,
    lineHeight: 24,
    fontWeight: '500',
  },
  optionList: {
    gap: 10,
  },
  optionGlassRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 14,
    borderRadius: 18,
    backgroundColor: 'rgba(255,255,255,0.72)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.92)',
  },
  optionGlassRowSelected: {
    backgroundColor: COLORS.systemBlueGlass,
    borderColor: COLORS.systemBlue,
  },
  optionBadge: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: 'rgba(118,118,128,0.12)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  optionBadgeSelected: {
    backgroundColor: COLORS.systemBlue,
  },
  optionLetter: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.labelSecondary,
  },
  optionLetterSelected: {
    color: COLORS.white,
  },
  optionText: {
    fontSize: 15,
    color: COLORS.labelPrimary,
    flex: 1,
  },
  optionTextSelected: {
    fontWeight: '700',
    color: COLORS.systemBlueDeep,
  },
  feedbackTitle: {
    fontSize: 21,
    fontWeight: '800',
    color: COLORS.labelPrimary,
    letterSpacing: -0.4,
  },
  feedbackMessage: {
    fontSize: 14.5,
    color: COLORS.labelPrimary,
    lineHeight: 21,
  },
  gradePanel: {
    backgroundColor: 'rgba(255,255,255,0.62)',
    borderRadius: 16,
    padding: 12,
    gap: 4,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.85)',
  },
  gradeLine: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.labelPrimary,
  },
  explanationText: {
    fontSize: 13,
    color: COLORS.labelSecondary,
    lineHeight: 20,
  },
  recallEyebrow: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.labelSecondary,
  },
  recallSentence: {
    fontSize: 16,
    color: COLORS.labelPrimary,
    lineHeight: 23,
  },
  meaningInline: {
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.separator,
    paddingTop: 10,
    gap: 2,
  },
  meaningLabel: {
    fontSize: 12,
    color: COLORS.labelSecondary,
    fontWeight: '600',
  },
  meaningValue: {
    fontSize: 18,
    fontWeight: '700',
    color: COLORS.labelPrimary,
  },
  ratingPrompt: {
    fontSize: 14.5,
    fontWeight: '700',
    color: COLORS.labelPrimary,
  },
  ratingRow: {
    flexDirection: 'row',
    gap: 10,
  },
  ratingGlassBtn: {
    flex: 1,
    paddingVertical: 14,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
    alignItems: 'center',
  },
  ratingBtnText: {
    fontSize: 15.5,
    fontWeight: '700',
  },
  doneText: {
    color: COLORS.systemGreenText,
    fontSize: 14,
    lineHeight: 21,
    fontWeight: '700',
  },
});
