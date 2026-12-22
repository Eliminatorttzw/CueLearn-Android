/** 认证与初次使用页面（光谱书签原创风格：实色分区、清晰数据同步说明、无毛玻璃）。 */
import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { ActionButton, SurfaceCard } from '../components/AppScaffold';
import { fetchAiHealth, loginUser, registerUser } from '../services/api';
import { saveApiBaseUrl } from '../services/storage';
import { RADIUS, SPECTRUM_BANDS, SPACING, useAppTheme } from '../theme/tokens';
import type { AuthSession } from '../types/models';

interface Props {
  baseUrl: string;
  onBaseUrlChange: (url: string) => void;
  onAuthenticated: (session: AuthSession) => void;
}

export function AuthScreen({ baseUrl, onBaseUrlChange, onAuthenticated }: Props) {
  const { palette } = useAppTheme();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [urlInput, setUrlInput] = useState(baseUrl);
  const [showServerConfig, setShowServerConfig] = useState(false);
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async () => {
    setErrorMsg(null);
    setStatusMsg(null);
    if (!email.trim() || !password.trim()) {
      setErrorMsg('请输入邮箱和密码');
      return;
    }
    if (mode === 'register' && password.length < 8) {
      setErrorMsg('注册密码长度至少需要 8 位');
      return;
    }
    setLoading(true);
    try {
      const cleanedUrl = await saveApiBaseUrl(urlInput);
      onBaseUrlChange(cleanedUrl);
      const session =
        mode === 'login'
          ? await loginUser(cleanedUrl, email, password)
          : await registerUser(cleanedUrl, email, password);
      onAuthenticated(session);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '认证失败，请重试');
    } finally {
      setLoading(false);
    }
  };

  const handleTestConnection = async () => {
    setErrorMsg(null);
    setStatusMsg(null);
    setLoading(true);
    try {
      const cleanedUrl = await saveApiBaseUrl(urlInput);
      onBaseUrlChange(cleanedUrl);
      const health = await fetchAiHealth(cleanedUrl);
      setStatusMsg(
        `连接正常 · PB: ${health.pb_connected ? '已连' : '异常'} · 模型: ${
          health.model_loaded ? health.model_version ?? '已加载' : '规则模式'
        }`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '无法连接服务器');
    } finally {
      setLoading(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={[styles.root, { backgroundColor: palette.bg }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
        {/* 原创「光谱书签」品牌字标 */}
        <View style={styles.brandBlock}>
          <View style={styles.spectrumBar}>
            <View style={[styles.specSeg, { backgroundColor: SPECTRUM_BANDS.review.solid }]} />
            <View style={[styles.specSeg, { backgroundColor: SPECTRUM_BANDS.context.solid }]} />
            <View style={[styles.specSeg, { backgroundColor: SPECTRUM_BANDS.transfer.solid }]} />
            <View style={[styles.specSeg, { backgroundColor: SPECTRUM_BANDS.recheck.solid }]} />
          </View>
          <Text style={[styles.brandTitle, { color: palette.textPrimary }]}>CueLearn</Text>
          <Text style={[styles.brandSub, { color: palette.textSecondary }]}>
            把听到的词，带回原句里学 · 自适应复习与光谱学习环
          </Text>
        </View>

        <SurfaceCard style={{ gap: 16 }}>
          <View style={[styles.segTrack, { backgroundColor: palette.surfaceElevated, borderColor: palette.border }]}>
            {(['login', 'register'] as const).map((m) => {
              const active = mode === m;
              return (
                <Pressable
                  key={m}
                  onPress={() => {
                    setMode(m);
                    setErrorMsg(null);
                  }}
                  style={[
                    styles.segItem,
                    active && { backgroundColor: palette.surface, borderColor: palette.border, borderWidth: 1 },
                  ]}
                >
                  <Text style={{ color: active ? palette.textPrimary : palette.textSecondary, fontWeight: active ? '700' : '600' }}>
                    {m === 'login' ? '登录已有账号' : '注册新账号'}
                  </Text>
                </Pressable>
              );
            })}
          </View>

          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: palette.textSecondary }]}>邮箱账号</Text>
            <TextInput
              style={[styles.input, { backgroundColor: palette.surfaceElevated, borderColor: palette.border, color: palette.textPrimary }]}
              value={email}
              onChangeText={setEmail}
              placeholder="student01@cuelearn.edu"
              placeholderTextColor={palette.textMuted}
              autoCapitalize="none"
              keyboardType="email-address"
            />
          </View>

          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: palette.textSecondary }]}>密码（至少 8 位）</Text>
            <TextInput
              style={[styles.input, { backgroundColor: palette.surfaceElevated, borderColor: palette.border, color: palette.textPrimary }]}
              value={password}
              onChangeText={setPassword}
              placeholder="请输入密码"
              placeholderTextColor={palette.textMuted}
              secureTextEntry
            />
          </View>

          {errorMsg ? (
            <View style={[styles.alertBox, { backgroundColor: palette.dangerBg, borderColor: palette.dangerBorder }]}>
              <Ionicons name="alert-circle" size={17} color={palette.danger} />
              <Text style={{ color: palette.danger, fontSize: 13, fontWeight: '600', flex: 1 }}>{errorMsg}</Text>
            </View>
          ) : null}

          {statusMsg ? (
            <View style={[styles.alertBox, { backgroundColor: palette.successBg, borderColor: palette.successBorder }]}>
              <Ionicons name="checkmark-circle" size={17} color={palette.success} />
              <Text style={{ color: palette.success, fontSize: 13, fontWeight: '600', flex: 1 }}>{statusMsg}</Text>
            </View>
          ) : null}

          <ActionButton
            title={mode === 'login' ? '登录并同步学习记录' : '创建账号并开始学习'}
            icon="arrow-forward"
            onPress={handleSubmit}
            loading={loading}
          />

          <Text style={[styles.privacyNote, { color: palette.textMuted }]}>
            同步说明：视频与完整字幕始终保存在手机本机，不上传云端；仅同步生词、选中原句快照与学习复习记录。可在登录后「我的」页随时关闭可选研究数据采集。
          </Text>

          <Pressable onPress={() => setShowServerConfig((v) => !v)} style={styles.serverToggle}>
            <Ionicons name="server-outline" size={15} color={palette.textSecondary} />
            <Text style={{ color: palette.textSecondary, fontSize: 12.5 }} numberOfLines={1}>
              {showServerConfig ? '收起服务节点设置' : `云端节点：${urlInput}`}
            </Text>
          </Pressable>

          {showServerConfig ? (
            <View style={[styles.serverBox, { borderTopColor: palette.divider }]}>
              <Text style={[styles.label, { color: palette.textSecondary }]}>PocketBase + FastAPI 地址</Text>
              <TextInput
                style={[styles.input, { backgroundColor: palette.surfaceElevated, borderColor: palette.border, color: palette.textPrimary }]}
                value={urlInput}
                onChangeText={setUrlInput}
                autoCapitalize="none"
                autoCorrect={false}
              />
              <ActionButton
                title="测试云端连通性"
                variant="secondary"
                icon="pulse-outline"
                compact
                onPress={handleTestConnection}
                disabled={loading}
              />
            </View>
          ) : null}
        </SurfaceCard>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  scrollContent: {
    paddingHorizontal: SPACING.page,
    paddingTop: 42,
    paddingBottom: 36,
    gap: 24,
  },
  brandBlock: { gap: 8 },
  spectrumBar: { flexDirection: 'row', gap: 5, width: 112, height: 6 },
  specSeg: { flex: 1, borderRadius: 3 },
  brandTitle: { fontSize: 34, fontWeight: '800', letterSpacing: -0.8 },
  brandSub: { fontSize: 14.5, lineHeight: 21 },
  segTrack: {
    flexDirection: 'row',
    borderRadius: 12,
    borderWidth: 1,
    padding: 4,
    gap: 4,
  },
  segItem: {
    flex: 1,
    minHeight: 42,
    borderRadius: 9,
    alignItems: 'center',
    justifyContent: 'center',
  },
  fieldGroup: { gap: 6 },
  label: { fontSize: 13, fontWeight: '600' },
  input: {
    borderWidth: 1,
    borderRadius: RADIUS.md,
    paddingHorizontal: 14,
    minHeight: 48,
    fontSize: 15.5,
  },
  alertBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  privacyNote: { fontSize: 12, lineHeight: 18 },
  serverToggle: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    minHeight: 40,
  },
  serverBox: { borderTopWidth: 1, paddingTop: 14, gap: 10 },
});
