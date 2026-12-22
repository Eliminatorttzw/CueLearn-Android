/** 专注复习页（v3 两阶段无泄题诊断 + 答前可选自信度 + 7 级差异化反馈 + 自动兼容旧版 v2 后端）。 */
import { Ionicons } from '@expo/vector-icons';
import React, { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { ActionButton, SurfaceCard } from '../components/AppScaffold';
import { ReviewFeedback } from '../components/ReviewFeedback';
import {
  sendV3EventBatch,
  startAdaptiveReview,
  startReviewV3,
  submitFirstAnswer,
  submitFollowupV3,
  submitReviewFollowup,
  submitReviewV3,
} from '../services/api';
import { SPACING, useAppTheme } from '../theme/tokens';
import type {
  AlternativeActionV3,
  AuthSession,
  LocalMediaEntry,
  PreConfidence,
  ReplayTarget,
  ReviewStartResponseV3,
  ReviewSubmitResponseV3,
  SegmentKind,
  SelfRating,
  SummaryResponseV3,
  VocabItemRecord,
  WordContextRecord,
} from '../types/models';
import { formatSeconds } from '../utils/subtitleParser';

export interface ReviewLaunchRequest {
  vocab: VocabItemRecord;
  taskId?: string | null;
  kind?: SegmentKind;
  anchorId?: string | null;
}

interface Props {
  baseUrl: string;
  session: AuthSession;
  launch: ReviewLaunchRequest;
  context?: WordContextRecord;
  mediaList: LocalMediaEntry[];
  replaySucceededCount: number;
  onExit: (updatedSummary?: SummaryResponseV3 | null) => void;
  onReplayContext: (target: ReplayTarget) => void;
}

const CONF_OPTIONS: Array<{ key: PreConfidence; label: string }> = [
  { key: 'low', label: '不太确定' },
  { key: 'medium', label: '比较有印象' },
  { key: 'high', label: '很有把握' },
];

export function ReviewScreen({
  baseUrl,
  session,
  launch,
  context,
  mediaList,
  replaySucceededCount,
  onExit,
  onReplayContext,
}: Props) {
  const { palette } = useAppTheme();
  const [booting, setBooting] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [usingLegacyV2, setUsingLegacyV2] = useState(false);

  const [started, setStarted] = useState<ReviewStartResponseV3 | null>(null);
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const [preConfidence, setPreConfidence] = useState<PreConfidence>('skipped');
  const [usedHint, setUsedHint] = useState(false);
  const [hintRevealed, setHintRevealed] = useState(false);

  const [submitRes, setSubmitRes] = useState<ReviewSubmitResponseV3 | null>(null);
  const [followupIdx, setFollowupIdx] = useState<number | null>(null);
  const [selectedAltAction, setSelectedAltAction] = useState<string | null>(null);
  const [doneBanner, setDoneBanner] = useState<string | null>(null);
  const [latestSummary, setLatestSummary] = useState<SummaryResponseV3 | null>(null);

  const shownAtRef = useRef<number>(Date.now());
  const replayBaseRef = useRef<number>(replaySucceededCount);

  useEffect(() => {
    let active = true;
    (async () => {
      setBooting(true);
      try {
        const res = await startReviewV3(baseUrl, session.token, {
          wordItemId: launch.vocab.id,
          taskId: launch.taskId,
          kind: launch.kind,
          anchorId: launch.anchorId,
        });
        if (!active) return;
        setStarted(res);
        setUsingLegacyV2(false);
        shownAtRef.current = Date.now();
        replayBaseRef.current = replaySucceededCount;
      } catch (err) {
        // 兼容旧后端（T13）：当 /ai/v3/review/start 返回 404/503 时平滑回退到 v2 /ai/review/start
        const status = (err as { status?: number })?.status;
        if (status === 404 || status === 503) {
          try {
            const v2 = await startAdaptiveReview(baseUrl, session.token, launch.vocab.id);
            if (!active) return;
            setUsingLegacyV2(true);
            setStarted({
              round_id: v2.round_id,
              task_id: null,
              kind: 'review',
              word_item_id: v2.word_item_id,
              word: v2.word,
              question: v2.question,
              decision_source: v2.decision_source,
              model_version: v2.model_version,
              policy_version: 'v2-legacy-fallback',
              is_recheck: false,
              anchor_id: null,
              resumed: v2.resumed,
            });
            shownAtRef.current = Date.now();
            return;
          } catch (inner) {
            if (active) {
              Alert.alert('无法开始复习', inner instanceof Error ? inner.message : '请稍后重试');
              onExit();
            }
            return;
          }
        }
        if (active) {
          Alert.alert('无法开始复习', err instanceof Error ? err.message : '请检查网络或题库配置');
          onExit();
        }
      } finally {
        if (active) setBooting(false);
      }
    })();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [baseUrl, session.token, launch.vocab.id, launch.taskId]);

  const handleOpenHint = () => {
    if (!started) return;
    setUsedHint(true);
    setHintRevealed(true);
    if (!usingLegacyV2) {
      sendV3EventBatch(baseUrl, session.token, [
        {
          client_event_id: `hint_${started.round_id}_${Date.now()}`,
          event_type: 'hint_opened',
          word: started.word,
          word_item_id: started.word_item_id,
          round_id: started.round_id,
          task_id: started.task_id ?? undefined,
          occurred_at: new Date().toISOString(),
        },
      ]).catch(() => {});
    }
  };

  const handleSubmit = async () => {
    if (!started || selectedIdx === null || submitting) return;
    setSubmitting(true);
    try {
      const responseMs = Math.max(0, Date.now() - shownAtRef.current);
      if (usingLegacyV2) {
        const v2 = await submitFirstAnswer(baseUrl, session.token, started.round_id, selectedIdx);
        setSubmitRes({
          round_id: v2.round_id,
          task_id: null,
          decision_id: `v2_${v2.round_id}`,
          word: v2.word,
          is_independent: !usedHint,
          first_answer_wrong: v2.first_answer_wrong,
          selected_index: v2.selected_index,
          correct_index: v2.correct_index,
          explanation: v2.explanation,
          contrast_hint: '',
          decision_source: v2.decision_source,
          fallback_reason: v2.fallback_reason,
          model_version: v2.model_version,
          policy_version: 'v2-legacy-fallback',
          p_error: v2.p_error,
          threshold: v2.threshold,
          branch_code:
            v2.first_answer_wrong === 1
              ? 'P2_independent_error'
              : v2.recommended_action === 'replay_context'
                ? 'P4_high_risk_or_low_conf'
                : v2.recommended_action === 'transfer_challenge'
                  ? 'P6_low_risk_transfer'
                  : 'P7_insufficient_evidence',
          recommended_action: v2.recommended_action,
          feedback_mode: v2.feedback_mode,
          feedback_title: v2.feedback_title,
          feedback_message: v2.feedback_message,
          evidence_codes: [],
          evidence_texts: [],
          alternative_actions: [],
          next_task: v2.next_task,
          recheck_scheduled: false,
          recheck_window_start: null,
          recheck_window_end: null,
          features_used: v2.features_used,
          duplicate_submit: v2.duplicate_submit,
          summary_version: 0,
          summary: null,
        });
      } else {
        const res = await submitReviewV3(baseUrl, session.token, {
          roundId: started.round_id,
          selectedIndex: selectedIdx,
          usedHint,
          preConfidence,
          responseMs,
        });
        setSubmitRes(res);
        if (res.summary) setLatestSummary(res.summary);
      }
    } catch (err) {
      Alert.alert('提交失败', err instanceof Error ? err.message : '请检查网络后重试');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReplay = () => {
    if (!context) {
      Alert.alert('暂无原句出处', '该词尚未绑定视频原句，可直接查看词义并完成下方文字练习。');
      return;
    }
    const media = mediaList.find((m) => m.mediaKey === context.media_key) ?? mediaList[0];
    if (!media) {
      Alert.alert('本机未找到视频', '请前往「学习」页重新关联该视频文件；缺片时仍可完成文字巩固。');
      return;
    }
    onReplayContext({
      mediaKey: media.mediaKey,
      startSeconds: context.start_seconds,
      endSeconds: context.end_seconds,
      sentence: context.sentence,
      word: launch.vocab.word,
      returnToReview: true,
    });
  };

  const handleSelectAlternative = (alt: AlternativeActionV3) => {
    setSelectedAltAction(alt.action_code);
    if (alt.action_code === 'replay_context') {
      handleReplay();
    } else if (alt.action_code === 'defer_later') {
      Alert.alert('已记录选择', '请选择下方自评即可保存并退出本轮。');
    }
  };

  const handleFinish = async (rating: SelfRating) => {
    if (!submitRes || submitting) return;
    setSubmitting(true);
    try {
      const didReplay = replaySucceededCount > replayBaseRef.current;
      const actualAction =
        selectedAltAction ||
        (followupIdx !== null
          ? submitRes.next_task?.stage === 'transfer'
            ? 'transfer_completed'
            : 'consolidation_completed'
          : didReplay
            ? 'replay_only'
            : 'rated_and_deferred');

      if (usingLegacyV2) {
        const res = await submitReviewFollowup(baseUrl, session.token, {
          roundId: submitRes.round_id,
          actionTaken: actualAction,
          replaySucceeded: didReplay,
          followupSelectedIndex: followupIdx ?? undefined,
          followupStage: submitRes.next_task?.stage === 'transfer' ? 'transfer' : 'consolidation',
          followupItemVersion: submitRes.next_task?.item_version,
          selfRating: rating,
        });
        setDoneBanner(
          `已同步至云端（${res.round_id}）${
            res.followup_answered ? ` · 后续题${res.followup_correct ? '答对' : '答错'}` : ''
          }`
        );
      } else {
        const res = await submitFollowupV3(baseUrl, session.token, {
          roundId: submitRes.round_id,
          decisionId: submitRes.decision_id,
          actualAction,
          altReason: selectedAltAction ? 'user_selected_alternative' : '',
          replaySucceeded: didReplay,
          followupSelectedIndex: followupIdx ?? undefined,
          followupStage:
            submitRes.next_task?.stage === 'transfer'
              ? 'transfer'
              : submitRes.next_task?.stage === 'recheck'
                ? 'recheck'
                : 'consolidation',
          followupItemVersion: submitRes.next_task?.item_version,
          selfRating: rating,
        });
        if (res.summary) setLatestSummary(res.summary);
        const progressNote = res.summary
          ? ` · 今日进度 ${res.summary.total.done}/${res.summary.total.goal}`
          : '';
        setDoneBanner(
          `已完成同步${progressNote}${
            res.followup_answered ? `\n后续练习：${res.followup_correct ? '答对' : '答错'}（${res.followup_explanation ?? ''}）` : ''
          }`
        );
      }
    } catch (err) {
      Alert.alert('保存失败', err instanceof Error ? err.message : '请稍后重试');
    } finally {
      setSubmitting(false);
    }
  };

  const didReplay = replaySucceededCount > replayBaseRef.current;

  return (
    <View style={[styles.root, { backgroundColor: palette.bg }]}>
      <View style={[styles.topBar, { borderBottomColor: palette.border, backgroundColor: palette.surface }]}>
        <Pressable
          onPress={() => onExit(latestSummary)}
          accessibilityRole="button"
          accessibilityLabel="退出复习并返回"
          style={styles.backBtn}
        >
          <Ionicons name="chevron-back" size={22} color={palette.primary} />
          <Text style={[styles.backText, { color: palette.primary }]}>返回</Text>
        </Pressable>
        <Text style={[styles.topTitle, { color: palette.textPrimary }]}>
          {started?.is_recheck ? '24h 独立复测' : '专注复习'}
        </Text>
        <Text style={[styles.roundBadge, { color: palette.textMuted }]} numberOfLines={1}>
          {started ? started.question.item_version : ''}
        </Text>
      </View>

      {booting || !started ? (
        <View style={styles.centerBox}>
          <ActivityIndicator size="large" color={palette.primary} />
          <Text style={{ color: palette.textSecondary, marginTop: 10 }}>正在冻结特征并加载题目...</Text>
        </View>
      ) : (
        <ScrollView contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
          {!submitRes ? (
            <SurfaceCard style={{ gap: 16 }}>
              <View style={styles.metaRow}>
                <Text style={[styles.tagText, { color: palette.primary }]}>
                  {started.is_recheck ? '次日独立复测 · 隐藏词义' : `无提示诊断 · 难度 L${started.question.difficulty_level}`}
                </Text>
                {!started.is_recheck && !hintRevealed ? (
                  <Pressable onPress={handleOpenHint} hitSlop={8}>
                    <Text style={[styles.hintTrigger, { color: palette.textSecondary }]}>需要提示</Text>
                  </Pressable>
                ) : null}
              </View>

              <Text style={[styles.wordLarge, { color: palette.textPrimary }]}>{started.word}</Text>
              <Text style={[styles.prompt, { color: palette.textPrimary }]}>{started.question.prompt}</Text>

              {hintRevealed ? (
                <View style={[styles.hintBox, { backgroundColor: palette.warningBg, borderColor: palette.warningBorder }]}>
                  <Text style={{ color: palette.warning, fontSize: 12.5, fontWeight: '700' }}>
                    已使用提示（本轮将标为辅助练习，不计入独立首答）
                  </Text>
                  <Text style={{ color: palette.textPrimary, fontSize: 13.5, marginTop: 4 }}>
                    原句线索：{context ? context.sentence : '结合句中前后搭配判断词义'}
                  </Text>
                </View>
              ) : null}

              <View style={{ gap: 10 }}>
                {started.question.options.map((opt, idx) => {
                  const chosen = selectedIdx === idx;
                  return (
                    <Pressable
                      key={idx}
                      onPress={() => setSelectedIdx(idx)}
                      accessibilityRole="radio"
                      accessibilityState={{ selected: chosen }}
                      style={[
                        styles.optionRow,
                        {
                          backgroundColor: chosen ? palette.primarySoftBg : palette.surfaceElevated,
                          borderColor: chosen ? palette.primary : palette.border,
                        },
                      ]}
                    >
                      <View
                        style={[
                          styles.optLetterBox,
                          { backgroundColor: chosen ? palette.primary : palette.surface },
                        ]}
                      >
                        <Text style={{ color: chosen ? palette.primaryText : palette.textSecondary, fontWeight: '700' }}>
                          {String.fromCharCode(65 + idx)}
                        </Text>
                      </View>
                      <Text style={[styles.optText, { color: palette.textPrimary }]}>{opt}</Text>
                    </Pressable>
                  );
                })}
              </View>

              {/* 答前可选自信度（揭晓答案前采集，可跳过） */}
              <View style={{ gap: 8 }}>
                <Text style={[styles.confLabel, { color: palette.textSecondary }]}>
                  答前把握度（可选，用于元认知偏差校准）
                </Text>
                <View style={styles.confRow}>
                  {CONF_OPTIONS.map((c) => {
                    const active = preConfidence === c.key;
                    return (
                      <Pressable
                        key={c.key}
                        onPress={() => setPreConfidence(active ? 'skipped' : c.key)}
                        style={[
                          styles.confChip,
                          {
                            backgroundColor: active ? palette.primarySoftBg : palette.surfaceElevated,
                            borderColor: active ? palette.primary : palette.border,
                          },
                        ]}
                      >
                        <Text
                          style={{
                            color: active ? palette.primary : palette.textSecondary,
                            fontSize: 13,
                            fontWeight: active ? '700' : '500',
                          }}
                        >
                          {c.label}
                        </Text>
                      </Pressable>
                    );
                  })}
                </View>
              </View>

              <ActionButton
                title="提交答案"
                icon="checkmark-circle-outline"
                onPress={handleSubmit}
                loading={submitting}
                disabled={selectedIdx === null}
              />
            </SurfaceCard>
          ) : (
            <View style={{ gap: 16 }}>
              <ReviewFeedback result={submitRes} onSelectAlternative={handleSelectAlternative} />

              {/* 原句回忆与回听 */}
              <SurfaceCard style={{ gap: 10 }}>
                <View style={styles.metaRow}>
                  <Text style={{ color: palette.textSecondary, fontSize: 12.5, fontWeight: '700' }}>原句与词义</Text>
                  {context ? (
                    <Text style={{ color: palette.primary, fontSize: 12.5, fontWeight: '700' }}>
                      {formatSeconds(context.start_seconds)}
                    </Text>
                  ) : null}
                </View>
                <Text style={[styles.wordMid, { color: palette.textPrimary }]}>{launch.vocab.word}</Text>
                <Text style={{ color: palette.textPrimary, fontSize: 15, fontWeight: '600' }}>
                  {launch.vocab.meaning || '暂无释义'}
                </Text>
                <Text style={{ color: palette.textSecondary, fontSize: 14, lineHeight: 21 }}>
                  {context ? context.sentence : '该词条为纯文字收藏，暂未绑定视频原句。'}
                </Text>
                <ActionButton
                  title={didReplay ? '已回听原句 · 再次回听' : '回听收藏原句'}
                  icon="volume-medium-outline"
                  variant="secondary"
                  compact
                  onPress={handleReplay}
                />
              </SurfaceCard>

              {/* 后续巩固/迁移题 */}
              {submitRes.next_task ? (
                <SurfaceCard style={{ gap: 12 }}>
                  <Text style={{ color: palette.primary, fontSize: 13, fontWeight: '700' }}>
                    {submitRes.next_task.stage === 'transfer' ? '推荐练习 · 新语境迁移' : '推荐练习 · 语境辨析巩固'}
                  </Text>
                  <Text style={[styles.prompt, { color: palette.textPrimary }]}>{submitRes.next_task.prompt}</Text>
                  <View style={{ gap: 8 }}>
                    {submitRes.next_task.options.map((opt, idx) => {
                      const chosen = followupIdx === idx;
                      return (
                        <Pressable
                          key={idx}
                          onPress={() => setFollowupIdx(idx)}
                          style={[
                            styles.optionRow,
                            {
                              backgroundColor: chosen ? palette.primarySoftBg : palette.surfaceElevated,
                              borderColor: chosen ? palette.primary : palette.border,
                            },
                          ]}
                        >
                          <View
                            style={[
                              styles.optLetterBox,
                              { backgroundColor: chosen ? palette.primary : palette.surface },
                            ]}
                          >
                            <Text style={{ color: chosen ? palette.primaryText : palette.textSecondary, fontWeight: '700' }}>
                              {String.fromCharCode(65 + idx)}
                            </Text>
                          </View>
                          <Text style={[styles.optText, { color: palette.textPrimary }]}>{opt}</Text>
                        </Pressable>
                      );
                    })}
                  </View>
                </SurfaceCard>
              ) : null}

              {/* 三档自评 / 完成返回 */}
              {doneBanner ? (
                <SurfaceCard style={{ gap: 12, borderColor: palette.successBorder, backgroundColor: palette.successBg }}>
                  <Text style={{ color: palette.textPrimary, fontSize: 14.5, fontWeight: '700', lineHeight: 21 }}>
                    {doneBanner}
                  </Text>
                  <ActionButton
                    title="返回查看最新学习环"
                    icon="aperture-outline"
                    onPress={() => onExit(latestSummary)}
                  />
                </SurfaceCard>
              ) : (
                <SurfaceCard style={{ gap: 12 }}>
                  <Text style={{ color: palette.textPrimary, fontSize: 14.5, fontWeight: '700' }}>
                    记录本次回忆感受并更新进度：
                  </Text>
                  <View style={styles.ratingRow}>
                    <Pressable
                      onPress={() => handleFinish('forgot')}
                      disabled={submitting}
                      style={[styles.ratingBtn, { backgroundColor: palette.dangerBg, borderColor: palette.dangerBorder }]}
                    >
                      <Text style={{ color: palette.danger, fontWeight: '700', fontSize: 15 }}>忘记</Text>
                    </Pressable>
                    <Pressable
                      onPress={() => handleFinish('unsure')}
                      disabled={submitting}
                      style={[styles.ratingBtn, { backgroundColor: palette.warningBg, borderColor: palette.warningBorder }]}
                    >
                      <Text style={{ color: palette.warning, fontWeight: '700', fontSize: 15 }}>模糊</Text>
                    </Pressable>
                    <Pressable
                      onPress={() => handleFinish('remembered')}
                      disabled={submitting}
                      style={[styles.ratingBtn, { backgroundColor: palette.successBg, borderColor: palette.successBorder }]}
                    >
                      <Text style={{ color: palette.success, fontWeight: '700', fontSize: 15 }}>记得</Text>
                    </Pressable>
                  </View>
                </SurfaceCard>
              )}
            </View>
          )}
        </ScrollView>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 14,
    minHeight: 54,
    borderBottomWidth: 1,
  },
  backBtn: { flexDirection: 'row', alignItems: 'center', minWidth: 64, minHeight: 44, gap: 2 },
  backText: { fontSize: 15, fontWeight: '700' },
  topTitle: { fontSize: 17, fontWeight: '800' },
  roundBadge: { fontSize: 12, width: 64, textAlign: 'right' },
  centerBox: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  content: { padding: SPACING.page, gap: 16, paddingBottom: 36 },
  metaRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  tagText: { fontSize: 13, fontWeight: '700' },
  hintTrigger: { fontSize: 13, fontWeight: '600', textDecorationLine: 'underline' },
  wordLarge: { fontSize: 32, fontWeight: '800', letterSpacing: -0.6 },
  wordMid: { fontSize: 24, fontWeight: '800' },
  prompt: { fontSize: 16, lineHeight: 24, fontWeight: '500' },
  hintBox: { padding: 12, borderRadius: 12, borderWidth: 1 },
  optionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 13,
    minHeight: 52,
    borderRadius: 12,
    borderWidth: 1,
  },
  optLetterBox: {
    width: 28,
    height: 28,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  optText: { flex: 1, fontSize: 15, lineHeight: 22 },
  confLabel: { fontSize: 12.5, fontWeight: '600' },
  confRow: { flexDirection: 'row', gap: 8 },
  confChip: {
    flex: 1,
    minHeight: 40,
    borderRadius: 10,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  ratingRow: { flexDirection: 'row', gap: 10 },
  ratingBtn: {
    flex: 1,
    minHeight: 48,
    borderRadius: 12,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
