/** CueLearn 移动端核心数据结构定义（与 PocketBase 及 FastAPI 契约对齐）。 */

export type SelfRating = 'forgot' | 'unsure' | 'remembered';

export type BehaviorEventType = 'word_lookup' | 'context_replay' | 'study_dwell' | 'collect_word';

export interface AuthSession {
  token: string;
  userId: string;
  email: string;
}

export interface SubtitleCue {
  index: number;
  startSeconds: number;
  endSeconds: number;
  english: string;
  chinese: string;
}

export interface LocalMediaEntry {
  mediaKey: string;
  title: string;
  videoUri: string;
  subtitleUri?: string;
  subtitleHash: string;
  lastPositionSeconds: number;
  durationSeconds: number;
  importedAt: string;
}

export interface VocabItemRecord {
  id: string;
  owner: string;
  word: string;
  meaning: string;
}

export interface WordContextRecord {
  id: string;
  owner: string;
  word_item: string;
  media_key: string;
  media_title: string;
  subtitle_hash: string;
  sentence_index: number;
  start_seconds: number;
  end_seconds: number;
  sentence: string;
}

export interface QuestionView {
  word: string;
  stage: 'diagnostic' | 'consolidation' | 'transfer';
  item_version: string;
  difficulty_level: number;
  prompt: string;
  options: string[];
}

export interface FeatureSnapshot {
  prior_review_count: number;
  hours_since_last_review: number | null;
  prior_unaided_count: number;
  prior_unaided_accuracy: number | null;
  last_rating: 'forgot' | 'unsure' | 'remembered' | 'none';
  pre_word_lookup_count: number;
  pre_context_replay_count: number;
  pre_study_seconds: number;
  word_difficulty_level: number;
}

export interface ReviewStartResponse {
  round_id: string;
  word_item_id: string;
  word: string;
  question: QuestionView;
  decision_source: 'default' | 'model';
  model_version: string | null;
  resumed: boolean;
}

export interface ReviewSubmitResponse {
  round_id: string;
  word: string;
  first_answer_wrong: number;
  selected_index: number;
  correct_index: number;
  explanation: string;
  decision_source: 'default' | 'model';
  fallback_reason: string;
  model_version: string | null;
  p_error: number | null;
  threshold: number;
  recommended_action: 'normal_review' | 'replay_context' | 'transfer_challenge';
  feedback_mode: 'error_remediation' | 'high_risk_replay' | 'low_risk_transfer' | 'normal_review';
  feedback_title: string;
  feedback_message: string;
  next_task: QuestionView | null;
  features_used: FeatureSnapshot;
  duplicate_submit: boolean;
}

export interface ReviewFollowupResponse {
  round_id: string;
  action_taken: string;
  replay_succeeded: boolean;
  followup_answered: boolean;
  followup_correct: boolean | null;
  followup_explanation: string | null;
  self_rating: SelfRating;
}

export interface ReviewRoundRecord {
  id: string;
  round_id: string;
  word_item: string;
  word: string;
  item_version: string;
  started_at: string;
  submitted_at?: string;
  first_answered: boolean;
  first_answer_wrong: number;
  decision_source: 'default' | 'model';
  fallback_reason: string;
  model_version: string;
  has_prediction: boolean;
  p_error: number;
  recommended_action: 'normal_review' | 'replay_context' | 'transfer_challenge';
  self_rating?: string;
}

export interface AiHealthStatus {
  status: 'ok';
  pb_connected: boolean;
  model_loaded: boolean;
  model_version: string | null;
  threshold: number;
}

export interface ReplayTarget {
  mediaKey: string;
  startSeconds: number;
  endSeconds: number;
  sentence: string;
  word: string;
  returnToReview?: boolean;
}
