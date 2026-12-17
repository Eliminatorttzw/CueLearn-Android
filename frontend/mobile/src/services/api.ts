/** PocketBase 学习数据采集与 FastAPI AI 推理闭环统一网络客户端。 */
import * as Crypto from 'expo-crypto';

import type {
  AiHealthStatus,
  AuthSession,
  BehaviorEventType,
  ReviewFollowupResponse,
  ReviewRoundRecord,
  ReviewStartResponse,
  ReviewSubmitResponse,
  SelfRating,
  VocabItemRecord,
  WordContextRecord,
} from '../types/models';

/** 统一 JSON 请求封装，非 2xx 时抛出带可读错误信息的异常。 */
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
    const headers: Record<string, string> = {
      Accept: 'application/json',
    };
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
      throw new Error(msg);
    }
    return parsed as T;
  } catch (err) {
    if (err instanceof Error && err.name === 'AbortError') {
      throw new Error('网络请求超时，请检查网络连接或服务状态');
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

/** 探测云端 PocketBase 与 FastAPI 推理服务连通性及模型加载状态。 */
export async function fetchAiHealth(baseUrl: string): Promise<AiHealthStatus> {
  return requestJson<AiHealthStatus>(`${baseUrl}/ai/health`, { timeoutMs: 8000 });
}

/** 在 PocketBase 注册新学习者账号并自动完成登录。 */
export async function registerUser(
  baseUrl: string,
  email: string,
  password: string
): Promise<AuthSession> {
  await requestJson(`${baseUrl}/api/collections/users/records`, {
    method: 'POST',
    body: {
      email: email.trim().toLowerCase(),
      password,
      passwordConfirm: password,
    },
  });
  return loginUser(baseUrl, email, password);
}

/** 使用邮箱与密码登录 PocketBase，获取用户 Token。 */
export async function loginUser(
  baseUrl: string,
  email: string,
  password: string
): Promise<AuthSession> {
  const data = await requestJson<{ token: string; record: { id: string; email: string } }>(
    `${baseUrl}/api/collections/users/auth-with-password`,
    {
      method: 'POST',
      body: {
        identity: email.trim().toLowerCase(),
        password,
      },
    }
  );
  return {
    token: data.token,
    userId: data.record.id,
    email: data.record.email,
  };
}

/** 刷新登录态，验证本地保存的 Token 是否仍然有效。 */
export async function refreshSession(baseUrl: string, token: string): Promise<AuthSession> {
  const data = await requestJson<{ token: string; record: { id: string; email: string } }>(
    `${baseUrl}/api/collections/users/auth-refresh`,
    {
      method: 'POST',
      token,
    }
  );
  return {
    token: data.token,
    userId: data.record.id,
    email: data.record.email,
  };
}

/** 拉取当前用户已收藏的全部生词条目。 */
export async function fetchVocabularyItems(
  baseUrl: string,
  token: string
): Promise<VocabItemRecord[]> {
  const data = await requestJson<{ items: VocabItemRecord[] }>(
    `${baseUrl}/api/collections/vocabulary_items/records?perPage=200`,
    { token }
  );
  return data.items ?? [];
}

/** 拉取当前用户已收藏的全部原句出处记录。 */
export async function fetchWordContexts(
  baseUrl: string,
  token: string
): Promise<WordContextRecord[]> {
  const data = await requestJson<{ items: WordContextRecord[] }>(
    `${baseUrl}/api/collections/word_contexts/records?perPage=200`,
    { token }
  );
  return data.items ?? [];
}

/** 拉取当前用户的全部复习轮次审计记录（用于个人页统计与 round_id 对照）。 */
export async function fetchReviewRounds(
  baseUrl: string,
  token: string
): Promise<ReviewRoundRecord[]> {
  const data = await requestJson<{ items: ReviewRoundRecord[] }>(
    `${baseUrl}/api/collections/review_rounds/records?perPage=200&sort=-started_at`,
    { token }
  );
  return data.items ?? [];
}

/** 实时向 PocketBase 上报作答前学习行为（查词、原句回听、停留时长、收藏）。 */
export async function recordStudyBehavior(
  baseUrl: string,
  session: AuthSession,
  params: {
    word: string;
    wordItemId?: string;
    eventType: BehaviorEventType;
    durationMs?: number;
  }
): Promise<void> {
  const clientEventId = `${params.eventType}_${Crypto.randomUUID()}`;
  const body: Record<string, unknown> = {
    owner: session.userId,
    word: params.word.trim().toLowerCase(),
    event_type: params.eventType,
    duration_ms: Math.max(0, Math.round(params.durationMs ?? 0)),
    client_event_id: clientEventId,
    occurred_at: new Date().toISOString(),
  };
  if (params.wordItemId) {
    body.word_item = params.wordItemId;
  }
  await requestJson(`${baseUrl}/api/collections/study_behaviors/records`, {
    method: 'POST',
    token: session.token,
    body,
  });
}

/** 收藏单词及原句时间戳到 PocketBase（已收藏同词则复用词条并追加出处）。 */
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
    vocab = await requestJson<VocabItemRecord>(
      `${baseUrl}/api/collections/vocabulary_items/records`,
      {
        method: 'POST',
        token: session.token,
        body: {
          owner: session.userId,
          word: normalizedWord,
          meaning: params.meaning.trim(),
        },
      }
    );
  }

  // 保存原句出处（若同句已存在则忽略唯一索引冲突）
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

/** 调用 FastAPI `/ai/review/start` 创建或幂等恢复复习轮次，获取无提示诊断题。 */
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

/** 调用 FastAPI `/ai/review/submit` 提交无提示首答，由服务端判分并返回 AI 动态反馈。 */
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

/** 调用 FastAPI `/ai/review/followup` 提交后续巩固/迁移练习、回听结果与三档自评。 */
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
