/** CueLearn Android v3 主入口（原创「光谱书签」深浅双主题 + 实色固定四栏底栏 + 完整返回栈与账号隔离）。 */
import { StatusBar } from 'expo-status-bar';
import React, { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, BackHandler, StyleSheet, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { type MainTabKey, SolidTabBar } from './src/components/SolidTabBar';
import { AuthScreen } from './src/screens/AuthScreen';
import { LearnScreen } from './src/screens/LearnScreen';
import { PlayerScreen } from './src/screens/PlayerScreen';
import { PriorityWordsScreen } from './src/screens/PriorityWordsScreen';
import { ProfileScreen } from './src/screens/ProfileScreen';
import { type ReviewLaunchRequest, ReviewScreen } from './src/screens/ReviewScreen';
import { TodayScreen } from './src/screens/TodayScreen';
import { TrendDetailScreen } from './src/screens/TrendDetailScreen';
import { VocabScreen } from './src/screens/VocabScreen';
import {
  ensureTodayPlanV3,
  fetchAiHealth,
  fetchPreferencesV3,
  fetchPriorityWordsV3,
  fetchReviewRounds,
  fetchTrendsV3,
  fetchVocabularyItems,
  fetchWordContexts,
  refreshSession,
} from './src/services/api';
import {
  clearSession,
  clearUserVolatileCache,
  DEFAULT_API_BASE_URL,
  loadApiBaseUrl,
  loadCachedSummary,
  loadLocalMediaList,
  loadReducedMotionPref,
  loadSession,
  loadThemePreference,
  saveCachedSummary,
  saveReducedMotionPref,
  saveSession,
  saveThemePreference,
} from './src/services/storage';
import { type ThemePreference, ThemeProvider, useAppTheme } from './src/theme/tokens';
import type {
  AiHealthStatus,
  AuthSession,
  LocalMediaEntry,
  NextActionV3,
  PreferencesV3,
  PriorityWordsResponseV3,
  ReplayTarget,
  ReviewRoundRecord,
  SegmentKind,
  SummaryResponseV3,
  TrendsResponseV3,
  VocabItemRecord,
  WordContextRecord,
} from './src/types/models';
import { shouldAcceptSummaryUpdate } from './src/utils/ringMath';

type SubView =
  | { type: 'none' }
  | { type: 'priority' }
  | { type: 'trends'; kind: SegmentKind | null }
  | { type: 'review'; launch: ReviewLaunchRequest };

function MainAppContent() {
  const { palette, setPreference, setReducedMotion } = useAppTheme();
  const [booting, setBooting] = useState(true);
  const [baseUrl, setBaseUrl] = useState(DEFAULT_API_BASE_URL);
  const [session, setSession] = useState<AuthSession | null>(null);
  const [tab, setTab] = useState<MainTabKey>('today');
  const [subView, setSubView] = useState<SubView>({ type: 'none' });

  const [mediaList, setMediaList] = useState<LocalMediaEntry[]>([]);
  const [vocabList, setVocabList] = useState<VocabItemRecord[]>([]);
  const [contextList, setContextList] = useState<WordContextRecord[]>([]);
  const [rounds, setRounds] = useState<ReviewRoundRecord[]>([]);
  const [aiHealth, setAiHealth] = useState<AiHealthStatus | null>(null);

  const [v3Available, setV3Available] = useState(true);
  const [offlineCached, setOfflineCached] = useState(false);
  const [summary, setSummary] = useState<SummaryResponseV3 | null>(null);
  const [trends7d, setTrends7d] = useState<TrendsResponseV3 | null>(null);
  const [priorityData, setPriorityData] = useState<PriorityWordsResponseV3 | null>(null);
  const [preferences, setPreferences] = useState<PreferencesV3 | null>(null);

  const [activeMedia, setActiveMedia] = useState<LocalMediaEntry | null>(null);
  const [replayTarget, setReplayTarget] = useState<ReplayTarget | null>(null);
  const [replaySucceededCount, setReplaySucceededCount] = useState(0);

  const applyIncomingSummary = useCallback((userId: string, next: SummaryResponseV3) => {
    setSummary((prev) => {
      if (!shouldAcceptSummaryUpdate(prev, next)) return prev;
      saveCachedSummary(userId, next).catch(() => {});
      return next;
    });
  }, []);

  const syncAllData = useCallback(
    async (url: string, activeSession: AuthSession) => {
      const localMedia = await loadLocalMediaList(activeSession.userId);
      setMediaList(localMedia);

      const [vocab, contexts, roundRecords, health] = await Promise.all([
        fetchVocabularyItems(url, activeSession.token).catch(() => []),
        fetchWordContexts(url, activeSession.token).catch(() => []),
        fetchReviewRounds(url, activeSession.token).catch(() => []),
        fetchAiHealth(url).catch(() => null),
      ]);
      setVocabList(vocab);
      setContextList(contexts);
      setRounds(roundRecords);
      setAiHealth(health);

      try {
        const [planSum, tr7, prio, pref] = await Promise.all([
          ensureTodayPlanV3(url, activeSession.token),
          fetchTrendsV3(url, activeSession.token, 7).catch(() => null),
          fetchPriorityWordsV3(url, activeSession.token).catch(() => null),
          fetchPreferencesV3(url, activeSession.token).catch(() => null),
        ]);
        setV3Available(true);
        setOfflineCached(false);
        applyIncomingSummary(activeSession.userId, planSum);
        if (tr7) setTrends7d(tr7);
        if (prio) setPriorityData(prio);
        if (pref) {
          setPreferences(pref);
          if (pref.theme_mode) setPreference(pref.theme_mode);
          setReducedMotion(pref.reduced_motion);
        }
      } catch (err) {
        const status = (err as { status?: number })?.status;
        if (status === 404 || status === 503) {
          setV3Available(false);
          setOfflineCached(false);
        } else {
          // 离线或短暂超时：读取本账号最近一次缓存快照
          const cached = await loadCachedSummary(activeSession.userId);
          if (cached) {
            setSummary(cached);
            setOfflineCached(true);
          }
        }
      }
    },
    [applyIncomingSummary, setPreference, setReducedMotion]
  );

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const savedUrl = await loadApiBaseUrl();
        if (!mounted) return;
        setBaseUrl(savedUrl);

        const savedSession = await loadSession();
        if (savedSession && mounted) {
          try {
            const refreshed = await refreshSession(savedUrl, savedSession.token);
            await saveSession(refreshed);
            if (!mounted) return;
            setSession(refreshed);
            await syncAllData(savedUrl, refreshed);
          } catch {
            if (!mounted) return;
            setSession(savedSession);
            const [localMedia, cached] = await Promise.all([
              loadLocalMediaList(savedSession.userId),
              loadCachedSummary(savedSession.userId),
            ]);
            setMediaList(localMedia);
            if (cached) {
              setSummary(cached);
              setOfflineCached(true);
            }
          }
        }
      } finally {
        if (mounted) setBooting(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, [syncAllData]);

  // 遵循 Android 系统返回键栈
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (activeMedia) {
        setActiveMedia(null);
        setReplayTarget(null);
        return true;
      }
      if (subView.type !== 'none') {
        setSubView({ type: 'none' });
        return true;
      }
      if (tab !== 'today') {
        setTab('today');
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, [activeMedia, subView, tab]);

  const handleAuthenticated = async (newSession: AuthSession) => {
    await saveSession(newSession);
    setSession(newSession);
    setSummary(null);
    setPriorityData(null);
    setTrends7d(null);
    setSubView({ type: 'none' });
    setTab('today');
    await syncAllData(baseUrl, newSession);
  };

  const handleLogout = async () => {
    if (session) {
      await clearUserVolatileCache(session.userId);
    }
    await clearSession();
    setSession(null);
    setVocabList([]);
    setContextList([]);
    setRounds([]);
    setMediaList([]);
    setSummary(null);
    setTrends7d(null);
    setPriorityData(null);
    setPreferences(null);
    setActiveMedia(null);
    setReplayTarget(null);
    setSubView({ type: 'none' });
    setTab('today');
  };

  const handleOpenReplay = (target: ReplayTarget) => {
    const found = mediaList.find((m) => m.mediaKey === target.mediaKey) ?? mediaList[0];
    if (!found) return;
    setReplayTarget(target);
    setActiveMedia(found);
  };

  const handleLaunchReviewByWordId = (
    wordItemId: string,
    extra: { taskId?: string | null; kind?: SegmentKind; anchorId?: string | null } = {}
  ) => {
    const found = vocabList.find((v) => v.id === wordItemId);
    if (!found) {
      setTab('vocab');
      return;
    }
    setSubView({
      type: 'review',
      launch: {
        vocab: found,
        taskId: extra.taskId,
        kind: extra.kind,
        anchorId: extra.anchorId,
      },
    });
  };

  const handlePressNextAction = (next: NextActionV3) => {
    if (next.kind === 'import_video') {
      setTab('learn');
      return;
    }
    if (next.kind === 'free_study') {
      setTab('vocab');
      return;
    }
    if (next.kind === 'daily_review_done') {
      setSubView({ type: 'trends', kind: null });
      return;
    }
    if (next.word_item_id) {
      handleLaunchReviewByWordId(next.word_item_id, { taskId: next.task_id, kind: next.kind });
    } else {
      setTab('vocab');
    }
  };

  return (
    <SafeAreaView style={[styles.safeArea, { backgroundColor: palette.bg }]} edges={['top', 'bottom']}>
      <StatusBar style={palette.mode === 'dark' ? 'light' : 'dark'} />
      {booting ? (
        <View style={styles.bootCenter}>
          <ActivityIndicator size="large" color={palette.primary} />
          <Text style={{ color: palette.textSecondary, fontSize: 14 }}>正在加载 CueLearn...</Text>
        </View>
      ) : !session ? (
        <AuthScreen baseUrl={baseUrl} onBaseUrlChange={setBaseUrl} onAuthenticated={handleAuthenticated} />
      ) : activeMedia ? (
        <PlayerScreen
          baseUrl={baseUrl}
          session={session}
          media={activeMedia}
          replayTarget={replayTarget}
          onBack={(didReplay) => {
            if (didReplay) setReplaySucceededCount((c) => c + 1);
            setActiveMedia(null);
            setReplayTarget(null);
          }}
          onWordCollected={() => {
            syncAllData(baseUrl, session).catch(() => {});
          }}
          onMediaUpdated={() => {
            loadLocalMediaList(session.userId).then(setMediaList).catch(() => {});
          }}
        />
      ) : subView.type === 'review' ? (
        <ReviewScreen
          baseUrl={baseUrl}
          session={session}
          launch={subView.launch}
          context={contextList.find((c) => c.word_item === subView.launch.vocab.id)}
          mediaList={mediaList}
          replaySucceededCount={replaySucceededCount}
          onExit={(updatedSummary) => {
            if (updatedSummary) applyIncomingSummary(session.userId, updatedSummary);
            setSubView({ type: 'none' });
            syncAllData(baseUrl, session).catch(() => {});
          }}
          onReplayContext={handleOpenReplay}
        />
      ) : subView.type === 'priority' ? (
        <PriorityWordsScreen
          data={priorityData}
          onBack={() => setSubView({ type: 'none' })}
          onPracticeWord={(item) =>
            handleLaunchReviewByWordId(item.word_id, {
              taskId: item.next_task_id,
              kind: item.next_task_kind ?? 'review',
              anchorId: item.retention_24h.anchor_id,
            })
          }
        />
      ) : subView.type === 'trends' ? (
        <TrendDetailScreen
          baseUrl={baseUrl}
          session={session}
          initialKind={subView.kind}
          onBack={() => setSubView({ type: 'none' })}
          onStartTask={(task) =>
            handleLaunchReviewByWordId(task.word_item_id, {
              taskId: task.task_id,
              kind: task.kind,
              anchorId: task.anchor_id,
            })
          }
        />
      ) : (
        <View style={{ flex: 1 }}>
          <View style={{ flex: 1 }}>
            {tab === 'today' ? (
              <TodayScreen
                summary={summary}
                trends7d={trends7d}
                v3Available={v3Available}
                offlineCached={offlineCached}
                vocabCount={vocabList.length}
                onRefresh={() => syncAllData(baseUrl, session)}
                onPressCenterPriority={() => setSubView({ type: 'priority' })}
                onPressNextAction={handlePressNextAction}
                onPressSegment={(kind) => setSubView({ type: 'trends', kind })}
                onOpenCalendarTrends={() => setSubView({ type: 'trends', kind: null })}
                onGoImportVideo={() => setTab('learn')}
                onGoVocab={() => setTab('vocab')}
              />
            ) : tab === 'learn' ? (
              <LearnScreen
                userId={session.userId}
                mediaList={mediaList}
                vocabCount={vocabList.length}
                onMediaImported={(entry) => {
                  setMediaList((prev) => [entry, ...prev.filter((m) => m.mediaKey !== entry.mediaKey)]);
                }}
                onOpenPlayer={(entry) => {
                  setReplayTarget(null);
                  setActiveMedia(entry);
                }}
                onGoToVocab={() => setTab('vocab')}
              />
            ) : tab === 'vocab' ? (
              <VocabScreen
                baseUrl={baseUrl}
                session={session}
                vocabList={vocabList}
                contextList={contextList}
                rounds={rounds}
                mediaList={mediaList}
                onRefreshData={() => syncAllData(baseUrl, session)}
                onStartReview={(item) => setSubView({ type: 'review', launch: { vocab: item, kind: 'review' } })}
                onReplayContext={handleOpenReplay}
              />
            ) : (
              <ProfileScreen
                baseUrl={baseUrl}
                session={session}
                vocabList={vocabList}
                rounds={rounds}
                aiHealth={aiHealth}
                preferences={preferences}
                onRefresh={() => syncAllData(baseUrl, session)}
                onPreferencesUpdated={setPreferences}
                onBaseUrlChange={setBaseUrl}
                onLogout={handleLogout}
              />
            )}
          </View>
          <SolidTabBar activeKey={tab} onSelect={setTab} />
        </View>
      )}
    </SafeAreaView>
  );
}

export default function App() {
  const [themePref, setThemePref] = useState<ThemePreference>('system');
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    loadThemePreference().then(setThemePref).catch(() => {});
    loadReducedMotionPref().then(setReducedMotion).catch(() => {});
  }, []);

  const handleSetTheme = (pref: ThemePreference) => {
    setThemePref(pref);
    saveThemePreference(pref).catch(() => {});
  };

  const handleSetReducedMotion = (val: boolean) => {
    setReducedMotion(val);
    saveReducedMotionPref(val).catch(() => {});
  };

  return (
    <SafeAreaProvider>
      <ThemeProvider
        preference={themePref}
        reducedMotion={reducedMotion}
        setPreference={handleSetTheme}
        setReducedMotion={handleSetReducedMotion}
      >
        <MainAppContent />
      </ThemeProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  safeArea: { flex: 1 },
  bootCenter: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12 },
});
