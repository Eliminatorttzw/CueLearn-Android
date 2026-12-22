/** CueLearn v3 移动端完整类型契约（100% 向下兼容 v2 + 新增彩虹环、7 级教学、次日复测与趋势结构）。 */

export type SelfRating = 'forgot' | 'unsure' | 'remembered';
export type PreConfidence = 'low' | 'medium' | 'high' | 'skipped';
export type SegmentKind = 'review' | 'context' | 'transfer' | 'recheck';
export type ThemeMode = 'system' | 'dark' | 'light';

export type BehaviorEventType =
  | 'word_lookup'
  | 'context_replay'
  | 'context_replay_completed'
  | 'study_dwell'
  | 'collect_word'
  | 'hint_opened'
  | 'exercise_skipped'
  | 'recommendation_selected';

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
  stage: 'diagnostic' | 'consolidation' | 'transfer' | 'recheck';
  item_version: string;
  difficulty_level: number;
  prompt: string;
  options: string[];
  format?: string;
  context_id?: string;
  sense_id?: string;
  is_recheck?: boolean;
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
  [extraKey: string]: unknown;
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
  recommended_action: string;
  feedback_mode: string;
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
  recommended_action: string;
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

// ==================== v3 彩虹环、双目标风险与 7 级教学契约 ====================

export interface SegmentProgressV3 {
  kind: SegmentKind;
  label: string;
  done: number;
  goal: number;
  start_deg: number | null;
  span_deg: number;
  fill_deg: number;
}

export interface TotalProgressV3 {
  done: number;
  goal: number;
  progress: number | null;
  closed: boolean;
}

export interface RiskTargetSummaryV3 {
  status: 'ready' | 'partial' | 'insufficient_data' | 'unavailable';
  eligible: number;
  scored: number;
  high: number | null;
  model_version: string | null;
  threshold: number | null;
  unavailable_reason: string;
}

export interface DualRiskSummaryV3 {
  now: RiskTargetSummaryV3;
  retention_24h: RiskTargetSummaryV3;
}

export interface NextActionV3 {
  task_id: string | null;
  kind: SegmentKind | 'import_video' | 'daily_review_done' | 'free_study';
  word_item_id: string | null;
  word: string | null;
  reason_code: string;
  label: string;
}

export interface SummaryResponseV3 {
  schema_version: number;
  date: string;
  timezone: string;
  as_of: string;
  plan_id: string;
  plan_version: number;
  summary_version: number;
  segments: SegmentProgressV3[];
  total: TotalProgressV3;
  priority_count: number;
  risk: DualRiskSummaryV3;
  next: NextActionV3;
  extra_completed_count: number;
  more_due_recheck_count: number;
  policy_version: string;
  stale: boolean;
  empty_message: string | null;
}

export interface TrendDayV3 {
  date: string;
  done: number | null;
  goal: number | null;
  completion_rate: number | null;
  accuracy_num: number;
  accuracy_den: number;
  accuracy_rate: number | null;
  transfer_num: number;
  transfer_den: number;
  transfer_rate: number | null;
  retention_24h_num: number;
  retention_24h_den: number;
  retention_24h_rate: number | null;
  model_version: string | null;
  unavailable_reason: string | null;
}

export interface TrendsResponseV3 {
  days: number;
  timezone: string;
  as_of: string;
  interval_completion_done: number;
  interval_completion_goal: number;
  interval_completion_rate: number | null;
  interval_accuracy_num: number;
  interval_accuracy_den: number;
  interval_accuracy_rate: number | null;
  interval_transfer_num: number;
  interval_transfer_den: number;
  interval_transfer_rate: number | null;
  interval_retention_24h_num: number;
  interval_retention_24h_den: number;
  interval_retention_24h_rate: number | null;
  points: TrendDayV3[];
}

export interface TargetPredictionDetailV3 {
  target: 'now' | 'retention_24h';
  probability: number | null;
  band: 'high' | 'low' | 'unknown';
  as_of: string;
  valid_until: string | null;
  model_version: string | null;
  unavailable_reason: string;
  anchor_id: string | null;
  window_start: string | null;
  window_end: string | null;
}

export interface PriorityWordItemV3 {
  word_id: string;
  display_word: string;
  meaning: string;
  reason_codes: string[];
  evidence: string[];
  next_task_id: string | null;
  next_task_kind: SegmentKind | null;
  now: TargetPredictionDetailV3;
  retention_24h: TargetPredictionDetailV3;
}

export interface PriorityWordsResponseV3 {
  date: string;
  summary_version: number;
  as_of: string;
  priority_count: number;
  risk: DualRiskSummaryV3;
  items: PriorityWordItemV3[];
  total_items: number;
  page: number;
  per_page: number;
}

export interface PlanTaskItemV3 {
  task_id: string;
  plan_id: string;
  plan_version: number;
  kind: SegmentKind;
  word_item_id: string;
  word: string;
  meaning: string;
  status: 'pending' | 'completed' | 'replaced' | 'expired';
  completed: boolean;
  is_extra: boolean;
  reason_codes: string[];
  evidence: string[];
  anchor_id: string | null;
  due_at: string | null;
  window_start: string | null;
  window_end: string | null;
  completion_round_id: string | null;
}

export interface TasksResponseV3 {
  date: string;
  kind: string | null;
  summary_version: number;
  items: PlanTaskItemV3[];
  more_due_rechecks: PlanTaskItemV3[];
  extra_items: PlanTaskItemV3[];
}

export interface AlternativeActionV3 {
  action_code: string;
  label: string;
  description: string;
}

export interface ReviewStartResponseV3 {
  round_id: string;
  task_id: string | null;
  kind: SegmentKind;
  word_item_id: string;
  word: string;
  question: QuestionView;
  decision_source: 'default' | 'model';
  model_version: string | null;
  policy_version: string;
  is_recheck: boolean;
  anchor_id: string | null;
  resumed: boolean;
}

export interface ReviewSubmitResponseV3 {
  round_id: string;
  task_id: string | null;
  decision_id: string;
  word: string;
  is_independent: boolean;
  first_answer_wrong: number;
  selected_index: number;
  correct_index: number;
  explanation: string;
  contrast_hint: string;
  decision_source: 'default' | 'model';
  fallback_reason: string;
  model_version: string | null;
  policy_version: string;
  p_error: number | null;
  threshold: number;
  branch_code: string;
  recommended_action: string;
  feedback_mode: string;
  feedback_title: string;
  feedback_message: string;
  evidence_codes: string[];
  evidence_texts: string[];
  alternative_actions: AlternativeActionV3[];
  next_task: QuestionView | null;
  recheck_scheduled: boolean;
  recheck_window_start: string | null;
  recheck_window_end: string | null;
  features_used: FeatureSnapshot;
  duplicate_submit: boolean;
  summary_version: number;
  summary: SummaryResponseV3 | null;
}

export interface ReviewFollowupResponseV3 {
  round_id: string;
  actual_action: string;
  replay_succeeded: boolean;
  followup_answered: boolean;
  followup_correct: boolean | null;
  followup_explanation: string | null;
  self_rating: SelfRating;
  anchor_invalidated: boolean;
  summary_version: number;
  summary: SummaryResponseV3 | null;
}

export interface PreferencesV3 {
  daily_goal: number;
  pending_daily_goal: number | null;
  pending_goal_effective_date: string | null;
  timezone: string;
  theme_mode: ThemeMode;
  reduced_motion: boolean;
  haptics_enabled: boolean;
  allow_research_events: boolean;
  allow_model_training: boolean;
  consent_updated_at: string | null;
}
