/** PocketBase 学习数据采集与 FastAPI v2/v3 自适应推理统一网络客户端。 */
import * as Crypto from 'expo-crypto';

import type {
  AiHealthStatus,
  AuthSession,
  BehaviorEventType,
  PreConfidence,
  PreferencesV3,
  PriorityWordsResponseV3,
  ReviewFollowupResponse,
  ReviewFollowupResponseV3,
  ReviewRoundRecord,
  ReviewStartResponse,
  ReviewStartResponseV3,
  ReviewSubmitResponse,
  ReviewSubmitResponseV3,
  SegmentKind,
  SelfRating,
  SummaryResponseV3,
  TasksResponseV3,
  ThemeMode,
  TrendsResponseV3,
  VocabItemRecord,
  WordContextRecord,
} from '../types/models';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function getDeviceTimezone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'Asia/Shanghai';
  } catch {
    return 'Asia/Shanghai';
  }
}

async function requestJson<T>(
  url: string,
  options: {
    method?: string;
    token?: string;
    body?: unknown;
    timeoutMs?: number;
  } = {}
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? 12000);
  try {
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
    }
    if (options.token) {
      headers.Authorization = `Bearer ${options.token}`;
    }
    const resp = await fetch(url, {
      method: options.method ?? 'GET',
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });
    const text = await resp.text();
    let parsed: Record<string, unknown> = {};
    try {
      parsed = text ? (JSON.parse(text) as Record<string, unknown>) : {};
    } catch {
      parsed = { message: text };
    }
    if (!resp.ok) {
      const msg =
        (typeof parsed.detail === 'string' && parsed.detail) ||
        (typeof parsed.message === 'string' && parsed.message) ||
        `请求失败 (HTTP ${resp.status})`;
      throw new ApiError(msg, resp.status);
    }
    return parsed as T;
  } catch (err) {
    if (err instanceof Error && err.name === 'AbortError') {
      throw new ApiError('网络请求超时，请检查网络连接或服务状态', 0);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

// ==================== v2 保留与认证/数据基础接口 ====================

export async function fetchAiHealth(baseUrl: string): Promise<AiHealthStatus> {
  return requestJson<AiHealthStatus>(`${baseUrl}/ai/health`, { timeoutMs: 8000 });
}

export async function registerUser(baseUrl: string, email: string, password: string): Promise<AuthSession> {
  await requestJson(`${baseUrl}/api/collections/users/records`, {
    method: 'POST',
    body: { email: email.trim().toLowerCase(), password, passwordConfirm: password },
  });
  return loginUser(baseUrl, email, password);
}

export async function loginUser(baseUrl: string, email: string, password: string): Promise<AuthSession> {
  const data = await requestJson<{ token: string; record: { id: string; email: string } }>(
    `${baseUrl}/api/collections/users/auth-with-password`,
    { method: 'POST', body: { identity: email.trim().toLowerCase(), password } }
  );
  return { token: data.token, userId: data.record.id, email: data.record.email };
}

export async function refreshSession(baseUrl: string, token: string): Promise<AuthSession> {
  const data = await requestJson<{ token: string; record: { id: string; email: string } }>(
    `${baseUrl}/api/collections/users/auth-refresh`,
    { method: 'POST', token }
  );
  return { token: data.token, userId: data.record.id, email: data.record.email };
}

export async function fetchVocabularyItems(baseUrl: string, token: string): Promise<VocabItemRecord[]> {
  const data = await requestJson<{ items: VocabItemRecord[] }>(
    `${baseUrl}/api/collections/vocabulary_items/records?perPage=200`,
    { token }
  );
  return data.items ?? [];
}

export async function fetchWordContexts(baseUrl: string, token: string): Promise<WordContextRecord[]> {
  const data = await requestJson<{ items: WordContextRecord[] }>(
    `${baseUrl}/api/collections/word_contexts/records?perPage=200`,
    { token }
  );
  return data.items ?? [];
}

export async function fetchReviewRounds(baseUrl: string, token: string): Promise<ReviewRoundRecord[]> {
  const data = await requestJson<{ items: ReviewRoundRecord[] }>(
    `${baseUrl}/api/collections/review_rounds/records?perPage=200&sort=-started_at`,
    { token }
  );
  return data.items ?? [];
}

export async function deleteVocabularyItem(baseUrl: string, token: string, wordItemId: string): Promise<void> {
  await requestJson(`${baseUrl}/api/collections/vocabulary_items/records/${encodeURIComponent(wordItemId)}`, {
    method: 'DELETE',
    token,
  });
}

export async function recordStudyBehavior(
  baseUrl: string,
  session: AuthSession,
  params: { word: string; wordItemId?: string; eventType: BehaviorEventType; durationMs?: number }
): Promise<void> {
  const clientEventId = `${params.eventType}_${Crypto.randomUUID()}`;
  const legacyTypes = new Set(['word_lookup', 'context_replay', 'study_dwell', 'collect_word']);
  if (legacyTypes.has(params.eventType)) {
    const body: Record<string, unknown> = {
      owner: session.userId,
      word: params.word.trim().toLowerCase(),
      event_type: params.eventType,
      duration_ms: Math.max(0, Math.round(params.durationMs ?? 0)),
      client_event_id: clientEventId,
      occurred_at: new Date().toISOString(),
    };
    if (params.wordItemId) body.word_item = params.wordItemId;
    await requestJson(`${baseUrl}/api/collections/study_behaviors/records`, {
      method: 'POST',
      token: session.token,
      body,
    });
    return;
  }
  await sendV3EventBatch(baseUrl, session.token, [
    {
      client_event_id: clientEventId,
      event_type: params.eventType,
      word: params.word.trim().toLowerCase(),
      word_item_id: params.wordItemId,
      duration_ms: Math.max(0, Math.round(params.durationMs ?? 0)),
      occurred_at: new Date().toISOString(),
    },
  ]);
}

export async function collectWordWithContext(
  baseUrl: string,
  session: AuthSession,
  params: {
    word: string;
    meaning: string;
    mediaKey: string;
    mediaTitle: string;
    subtitleHash: string;
    sentenceIndex: number;
    startSeconds: number;
    endSeconds: number;
    sentence: string;
  }
): Promise<VocabItemRecord> {
  const normalizedWord = params.word.trim().toLowerCase();
  const existingList = await fetchVocabularyItems(baseUrl, session.token);
  let vocab = existingList.find((item) => item.word.toLowerCase() === normalizedWord);

  if (!vocab) {
    vocab = await requestJson<VocabItemRecord>(`${baseUrl}/api/collections/vocabulary_items/records`, {
      method: 'POST',
      token: session.token,
      body: { owner: session.userId, word: normalizedWord, meaning: params.meaning.trim() },
    });
  }

  try {
    await requestJson(`${baseUrl}/api/collections/word_contexts/records`, {
      method: 'POST',
      token: session.token,
      body: {
        owner: session.userId,
        word_item: vocab.id,
        media_key: params.mediaKey,
        media_title: params.mediaTitle,
        subtitle_hash: params.subtitleHash,
        sentence_index: params.sentenceIndex,
        start_seconds: params.startSeconds,
        end_seconds: Math.max(params.endSeconds, params.startSeconds + 1),
        sentence: params.sentence,
      },
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : '';
    if (!msg.toLowerCase().includes('unique') && !msg.includes('validation_not_unique')) {
      throw err;
    }
  }

  await recordStudyBehavior(baseUrl, session, {
    word: normalizedWord,
    wordItemId: vocab.id,
    eventType: 'collect_word',
    durationMs: 0,
  });

  return vocab;
}

// ==================== v2 兜底复习接口（兼容旧后端降级 T13） ====================

export async function startAdaptiveReview(
  baseUrl: string,
  token: string,
  wordItemId: string
): Promise<ReviewStartResponse> {
  return requestJson<ReviewStartResponse>(`${baseUrl}/ai/review/start`, {
    method: 'POST',
    token,
    body: { word_item_id: wordItemId },
  });
}

export async function submitFirstAnswer(
  baseUrl: string,
  token: string,
  roundId: string,
  selectedIndex: number
): Promise<ReviewSubmitResponse> {
  return requestJson<ReviewSubmitResponse>(`${baseUrl}/ai/review/submit`, {
    method: 'POST',
    token,
    body: {
      round_id: roundId,
      selected_index: selectedIndex,
      client_event_id: `submit_${roundId}_${Crypto.randomUUID().slice(0, 8)}`,
    },
  });
}

export async function submitReviewFollowup(
  baseUrl: string,
  token: string,
  params: {
    roundId: string;
    actionTaken: string;
    replaySucceeded: boolean;
    followupSelectedIndex?: number;
    followupStage?: 'consolidation' | 'transfer';
    followupItemVersion?: string;
    selfRating: SelfRating;
  }
): Promise<ReviewFollowupResponse> {
  return requestJson<ReviewFollowupResponse>(`${baseUrl}/ai/review/followup`, {
    method: 'POST',
    token,
    body: {
      round_id: params.roundId,
      action_taken: params.actionTaken,
      replay_succeeded: params.replaySucceeded,
      followup_selected_index: params.followupSelectedIndex,
      followup_stage: params.followupStage,
      followup_item_version: params.followupItemVersion,
      self_rating: params.selfRating,
    },
  });
}

// ==================== v3 彩虹学习环、趋势、优先词、7 级复习与偏好接口 ====================

export async function ensureTodayPlanV3(
  baseUrl: string,
  token: string,
  options: { rebalance?: boolean; expectedPlanVersion?: number } = {}
): Promise<SummaryResponseV3> {
  return requestJson<SummaryResponseV3>(`${baseUrl}/ai/v3/plans/today`, {
    method: 'POST',
    token,
    body: {
      timezone: getDeviceTimezone(),
      rebalance: options.rebalance ?? false,
      expected_plan_version: options.expectedPlanVersion,
    },
  });
}

export async function fetchSummaryV3(
  baseUrl: string,
  token: string,
  date?: string
): Promise<SummaryResponseV3> {
  const tz = encodeURIComponent(getDeviceTimezone());
  const dateParam = date ? `&date=${encodeURIComponent(date)}` : '';
  return requestJson<SummaryResponseV3>(`${baseUrl}/ai/v3/me/summary?timezone=${tz}${dateParam}`, {
    token,
  });
}

export async function fetchTrendsV3(
  baseUrl: string,
  token: string,
  days: 7 | 30 = 7
): Promise<TrendsResponseV3> {
  const tz = encodeURIComponent(getDeviceTimezone());
  return requestJson<TrendsResponseV3>(`${baseUrl}/ai/v3/me/trends?days=${days}&timezone=${tz}`, {
    token,
  });
}

export async function fetchTasksV3(
  baseUrl: string,
  token: string,
  params: { date?: string; kind?: SegmentKind } = {}
): Promise<TasksResponseV3> {
  const tz = encodeURIComponent(getDeviceTimezone());
  const d = params.date ? `&date=${encodeURIComponent(params.date)}` : '';
  const k = params.kind ? `&kind=${encodeURIComponent(params.kind)}` : '';
  return requestJson<TasksResponseV3>(`${baseUrl}/ai/v3/me/tasks?timezone=${tz}${d}${k}`, { token });
}

export async function fetchPriorityWordsV3(
  baseUrl: string,
  token: string,
  date?: string
): Promise<PriorityWordsResponseV3> {
  const tz = encodeURIComponent(getDeviceTimezone());
  const d = date ? `&date=${encodeURIComponent(date)}` : '';
  return requestJson<PriorityWordsResponseV3>(`${baseUrl}/ai/v3/me/priority-words?timezone=${tz}${d}`, {
    token,
  });
}

export async function startReviewV3(
  baseUrl: string,
  token: string,
  params: { wordItemId: string; taskId?: string | null; kind?: SegmentKind; anchorId?: string | null }
): Promise<ReviewStartResponseV3> {
  return requestJson<ReviewStartResponseV3>(`${baseUrl}/ai/v3/review/start`, {
    method: 'POST',
    token,
    body: {
      word_item_id: params.wordItemId,
      task_id: params.taskId ?? undefined,
      kind: params.kind ?? undefined,
      anchor_id: params.anchorId ?? undefined,
      timezone: getDeviceTimezone(),
    },
  });
}

export async function submitReviewV3(
  baseUrl: string,
  token: string,
  params: {
    roundId: string;
    selectedIndex: number;
    usedHint: boolean;
    preConfidence: PreConfidence;
    responseMs: number;
    clientEventId?: string;
  }
): Promise<ReviewSubmitResponseV3> {
  return requestJson<ReviewSubmitResponseV3>(`${baseUrl}/ai/v3/review/submit`, {
    method: 'POST',
    token,
    body: {
      round_id: params.roundId,
      selected_index: params.selectedIndex,
      used_hint: params.usedHint,
      pre_confidence: params.preConfidence,
      response_ms: Math.max(0, Math.round(params.responseMs)),
      client_event_id: params.clientEventId ?? `sub3_${params.roundId}_${Crypto.randomUUID().slice(0, 8)}`,
      timezone: getDeviceTimezone(),
    },
  });
}

export async function submitFollowupV3(
  baseUrl: string,
  token: string,
  params: {
    roundId: string;
    decisionId?: string;
    actualAction: string;
    altReason?: string;
    replaySucceeded: boolean;
    followupSelectedIndex?: number;
    followupStage?: 'consolidation' | 'transfer' | 'recheck';
    followupItemVersion?: string;
    selfRating: SelfRating;
  }
): Promise<ReviewFollowupResponseV3> {
  return requestJson<ReviewFollowupResponseV3>(`${baseUrl}/ai/v3/review/followup`, {
    method: 'POST',
    token,
    body: {
      round_id: params.roundId,
      decision_id: params.decisionId,
      actual_action: params.actualAction,
      alt_reason: params.altReason ?? '',
      replay_succeeded: params.replaySucceeded,
      followup_selected_index: params.followupSelectedIndex,
      followup_stage: params.followupStage,
      followup_item_version: params.followupItemVersion,
      self_rating: params.selfRating,
      timezone: getDeviceTimezone(),
    },
  });
}

export async function sendV3EventBatch(
  baseUrl: string,
  token: string,
  events: Array<{
    client_event_id: string;
    event_type: BehaviorEventType;
    word?: string;
    word_item_id?: string;
    round_id?: string;
    task_id?: string;
    duration_ms?: number;
    occurred_at: string;
    payload?: Record<string, unknown>;
  }>
): Promise<void> {
  await requestJson(`${baseUrl}/ai/v3/events/batch`, {
    method: 'POST',
    token,
    body: { events },
  });
}

export async function fetchPreferencesV3(baseUrl: string, token: string): Promise<PreferencesV3> {
  return requestJson<PreferencesV3>(`${baseUrl}/ai/v3/me/preferences`, { token });
}

export async function patchPreferencesV3(
  baseUrl: string,
  token: string,
  patch: {
    daily_goal?: number;
    apply_goal_today?: boolean;
    timezone?: string;
    theme_mode?: ThemeMode;
    reduced_motion?: boolean;
    haptics_enabled?: boolean;
    allow_research_events?: boolean;
    allow_model_training?: boolean;
  }
): Promise<PreferencesV3> {
  return requestJson<PreferencesV3>(`${baseUrl}/ai/v3/me/preferences`, {
    method: 'PATCH',
    token,
    body: patch,
  });
}
