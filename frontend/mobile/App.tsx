/** CueLearn Android 移动端主入口（Apple iOS 26 亮色 Liquid Glass 设计语言 + 悬浮液态玻璃底栏）。 */
import { StatusBar } from 'expo-status-bar';
import React, { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import {
  FloatingGlassTabBar,
  type GlassTabItem,
  LiquidCanvas,
} from './src/components/LiquidGlass';
import { AuthScreen } from './src/screens/AuthScreen';
import { LearnScreen } from './src/screens/LearnScreen';
import { PlayerScreen } from './src/screens/PlayerScreen';
import { ProfileScreen } from './src/screens/ProfileScreen';
import { VocabScreen } from './src/screens/VocabScreen';
import {
  fetchAiHealth,
  fetchReviewRounds,
  fetchVocabularyItems,
  fetchWordContexts,
  refreshSession,
} from './src/services/api';
import {
  clearSession,
  DEFAULT_API_BASE_URL,
  loadApiBaseUrl,
  loadLocalMediaList,
  loadSession,
  saveSession,
} from './src/services/storage';
import { COLORS } from './src/theme/colors';
import type {
  AiHealthStatus,
  AuthSession,
  LocalMediaEntry,
  ReplayTarget,
  ReviewRoundRecord,
  VocabItemRecord,
  WordContextRecord,
} from './src/types/models';

type TabKey = 'learn' | 'vocab' | 'profile';

const TAB_ITEMS: GlassTabItem[] = [
  { key: 'learn', label: '学习', icon: 'sparkles-outline', activeIcon: 'sparkles' },
  { key: 'vocab', label: '词本', icon: 'book-outline', activeIcon: 'book' },
  { key: 'profile', label: '我的', icon: 'person-circle-outline', activeIcon: 'person-circle' },
];

export default function App() {
  const [booting, setBooting] = useState(true);
  const [baseUrl, setBaseUrl] = useState(DEFAULT_API_BASE_URL);
  const [session, setSession] = useState<AuthSession | null>(null);
  const [tab, setTab] = useState<TabKey>('learn');

  const [mediaList, setMediaList] = useState<LocalMediaEntry[]>([]);
  const [vocabList, setVocabList] = useState<VocabItemRecord[]>([]);
  const [contextList, setContextList] = useState<WordContextRecord[]>([]);
  const [rounds, setRounds] = useState<ReviewRoundRecord[]>([]);
  const [aiHealth, setAiHealth] = useState<AiHealthStatus | null>(null);

  const [activeMedia, setActiveMedia] = useState<LocalMediaEntry | null>(null);
  const [replayTarget, setReplayTarget] = useState<ReplayTarget | null>(null);
  const [replaySucceededCount, setReplaySucceededCount] = useState(0);

  /** 拉取云端词本、原句出处、复习轮次、AI 状态及本机媒体索引。 */
  const syncAllData = useCallback(async (url: string, activeSession: AuthSession) => {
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
  }, []);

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
            const localMedia = await loadLocalMediaList(savedSession.userId);
            setMediaList(localMedia);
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

  const handleAuthenticated = async (newSession: AuthSession) => {
    await saveSession(newSession);
    setSession(newSession);
    await syncAllData(baseUrl, newSession);
  };

  const handleLogout = async () => {
    await clearSession();
    setSession(null);
    setVocabList([]);
    setContextList([]);
    setRounds([]);
    setMediaList([]);
    setActiveMedia(null);
    setReplayTarget(null);
    setTab('learn');
  };

  const handleOpenReplay = (target: ReplayTarget) => {
    const found = mediaList.find((m) => m.mediaKey === target.mediaKey) ?? mediaList[0];
    if (!found) return;
    setReplayTarget(target);
    setActiveMedia(found);
  };

  return (
    <SafeAreaProvider>
      <LiquidCanvas>
        <SafeAreaView style={styles.safeArea} edges={['top', 'bottom']}>
          <StatusBar style="dark" />
          {booting ? (
            <View style={styles.bootCenter}>
              <ActivityIndicator size="large" color={COLORS.systemBlue} />
              <Text style={styles.bootText}>正在加载 CueLearn...</Text>
            </View>
          ) : !session ? (
            <AuthScreen
              baseUrl={baseUrl}
              onBaseUrlChange={setBaseUrl}
              onAuthenticated={handleAuthenticated}
            />
          ) : activeMedia ? (
            <PlayerScreen
              baseUrl={baseUrl}
              session={session}
              media={activeMedia}
              replayTarget={replayTarget}
              onBack={(didReplay) => {
                if (didReplay) {
                  setReplaySucceededCount((c) => c + 1);
                }
                setActiveMedia(null);
                setReplayTarget(null);
              }}
              onWordCollected={() => {
                syncAllData(baseUrl, session).catch(() => {});
              }}
              onMediaUpdated={() => {
                loadLocalMediaList(session.userId)
                  .then(setMediaList)
                  .catch(() => {});
              }}
            />
          ) : (
            <View style={styles.mainLayout}>
              <View style={{ flex: 1 }}>
                {tab === 'learn' ? (
                  <LearnScreen
                    userId={session.userId}
                    mediaList={mediaList}
                    vocabCount={vocabList.length}
                    onMediaImported={(entry) => {
                      setMediaList((prev) => [
                        entry,
                        ...prev.filter((m) => m.mediaKey !== entry.mediaKey),
                      ]);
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
                    mediaList={mediaList}
                    replaySucceededCount={replaySucceededCount}
                    onRefreshData={() => syncAllData(baseUrl, session)}
                    onReplayContext={handleOpenReplay}
                  />
                ) : (
                  <ProfileScreen
                    baseUrl={baseUrl}
                    session={session}
                    vocabList={vocabList}
                    rounds={rounds}
                    aiHealth={aiHealth}
                    onRefresh={() => syncAllData(baseUrl, session)}
                    onBaseUrlChange={setBaseUrl}
                    onLogout={handleLogout}
                  />
                )}
              </View>

              {/* iOS 26 悬浮液态玻璃胶囊底部导航栏 */}
              <FloatingGlassTabBar
                items={TAB_ITEMS}
                activeKey={tab}
                onSelect={setTab}
              />
            </View>
          )}
        </SafeAreaView>
      </LiquidCanvas>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: 'transparent',
  },
  bootCenter: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 12,
  },
  bootText: {
    color: COLORS.labelSecondary,
    fontSize: 14,
    fontWeight: '500',
  },
  mainLayout: {
    flex: 1,
  },
});
