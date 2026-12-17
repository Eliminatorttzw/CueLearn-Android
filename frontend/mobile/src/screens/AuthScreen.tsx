/** 登录与注册页面（Apple iOS 26 亮色 Liquid Glass 风格）。 */
import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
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

import { GlassButton, GlassCard, GlassPill } from '../components/LiquidGlass';
import { fetchAiHealth, loginUser, registerUser } from '../services/api';
import { saveApiBaseUrl } from '../services/storage';
import { COLORS, RADIUS } from '../theme/colors';
import type { AuthSession } from '../types/models';

interface Props {
  baseUrl: string;
  onBaseUrlChange: (url: string) => void;
  onAuthenticated: (session: AuthSession) => void;
}

export function AuthScreen({ baseUrl, onBaseUrlChange, onAuthenticated }: Props) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [urlInput, setUrlInput] = useState(baseUrl);
  const [showServerConfig, setShowServerConfig] = useState(false);
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  /** 提交登录或注册，并同步持久化云端服务入口地址。 */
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

  /** 探测当前服务地址的 PocketBase 与 FastAPI 连通状态。 */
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
          health.model_loaded ? health.model_version ?? '已加载' : '采集模式(default)'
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
      style={styles.root}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
        {/* iOS 26 液态玻璃品牌标识区 */}
        <View style={styles.brandBlock}>
          <View style={styles.appIconShadow}>
            <LinearGradient
              colors={['#42B4FF', COLORS.systemBlue, '#5856D6']}
              start={{ x: 0.1, y: 0 }}
              end={{ x: 0.9, y: 1 }}
              style={styles.appIcon}
            >
              <View style={styles.appIconHighlight} />
              <Ionicons name="sparkles" size={32} color={COLORS.white} />
            </LinearGradient>
          </View>
          <Text style={styles.brandTitle}>CueLearn</Text>
          <Text style={styles.brandSubtitle}>把听到的词，带回原句里学</Text>
          <GlassPill label="Adaptive Review · Liquid Glass" tone="blue" style={{ alignSelf: 'center', marginTop: 4 }} />
        </View>

        {/* 主登录磨砂玻璃卡 */}
        <GlassCard variant="elevated" radius={28} contentStyle={styles.formContent}>
          {/* iOS 胶囊分段控件 */}
          <View style={styles.segmentedTrack}>
            <Pressable
              style={[styles.segmentItem, mode === 'login' && styles.segmentItemActive]}
              onPress={() => {
                setMode('login');
                setErrorMsg(null);
              }}
            >
              <Text style={[styles.segmentText, mode === 'login' && styles.segmentTextActive]}>
                登录
              </Text>
            </Pressable>
            <Pressable
              style={[styles.segmentItem, mode === 'register' && styles.segmentItemActive]}
              onPress={() => {
                setMode('register');
                setErrorMsg(null);
              }}
            >
              <Text style={[styles.segmentText, mode === 'register' && styles.segmentTextActive]}>
                注册新账号
              </Text>
            </Pressable>
          </View>

          <View style={styles.fieldGroup}>
            <Text style={styles.label}>邮箱账号</Text>
            <TextInput
              style={styles.input}
              value={email}
              onChangeText={setEmail}
              placeholder="student01@cuelearn.edu"
              placeholderTextColor={COLORS.labelTertiary}
              autoCapitalize="none"
              keyboardType="email-address"
            />
          </View>

          <View style={styles.fieldGroup}>
            <Text style={styles.label}>密码（至少 8 位）</Text>
            <TextInput
              style={styles.input}
              value={password}
              onChangeText={setPassword}
              placeholder="请输入密码"
              placeholderTextColor={COLORS.labelTertiary}
              secureTextEntry
            />
          </View>

          {errorMsg ? (
            <View style={styles.errorBox}>
              <Ionicons name="alert-circle" size={16} color={COLORS.systemRedText} />
              <Text style={styles.errorText}>{errorMsg}</Text>
            </View>
          ) : null}

          {statusMsg ? (
            <View style={styles.statusBox}>
              <Ionicons name="checkmark-circle" size={16} color={COLORS.systemGreenText} />
              <Text style={styles.statusText}>{statusMsg}</Text>
            </View>
          ) : null}

          <GlassButton
            title={mode === 'login' ? '登录并同步词本' : '创建账号并开始学习'}
            icon="arrow-forward"
            onPress={handleSubmit}
            loading={loading}
            style={{ marginTop: 4 }}
          />

          <Pressable
            style={styles.serverToggle}
            onPress={() => setShowServerConfig((prev) => !prev)}
          >
            <Ionicons name="cloud-outline" size={14} color={COLORS.labelSecondary} />
            <Text style={styles.serverToggleText} numberOfLines={1}>
              {showServerConfig ? '收起云端节点配置' : `云端节点：${urlInput}`}
            </Text>
          </Pressable>

          {showServerConfig ? (
            <View style={styles.serverBox}>
              <Text style={styles.label}>云端服务地址（PocketBase + FastAPI）</Text>
              <TextInput
                style={styles.input}
                value={urlInput}
                onChangeText={setUrlInput}
                autoCapitalize="none"
                autoCorrect={false}
              />
              <GlassButton
                title="测试云端连通性"
                variant="glass"
                icon="pulse"
                compact
                onPress={handleTestConnection}
                disabled={loading}
              />
            </View>
          ) : null}
        </GlassCard>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  scrollContent: {
    paddingHorizontal: 22,
    paddingTop: 34,
    paddingBottom: 36,
    gap: 24,
  },
  brandBlock: {
    alignItems: 'center',
    gap: 8,
  },
  appIconShadow: {
    shadowColor: COLORS.systemBlue,
    shadowOffset: { width: 0, height: 12 },
    shadowOpacity: 0.28,
    shadowRadius: 20,
    elevation: 8,
    marginBottom: 4,
  },
  appIcon: {
    width: 72,
    height: 72,
    borderRadius: 22,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
    borderWidth: 1.5,
    borderColor: 'rgba(255,255,255,0.65)',
  },
  appIconHighlight: {
    position: 'absolute',
    top: 2,
    left: 10,
    right: 10,
    height: 18,
    borderRadius: 12,
    backgroundColor: 'rgba(255,255,255,0.28)',
  },
  brandTitle: {
    fontSize: 34,
    fontWeight: '800',
    color: COLORS.labelPrimary,
    letterSpacing: -0.8,
  },
  brandSubtitle: {
    fontSize: 15,
    color: COLORS.labelSecondary,
    fontWeight: '500',
  },
  formContent: {
    padding: 20,
    gap: 14,
  },
  segmentedTrack: {
    flexDirection: 'row',
    backgroundColor: 'rgba(118, 118, 128, 0.12)',
    borderRadius: RADIUS.pill,
    padding: 4,
  },
  segmentItem: {
    flex: 1,
    paddingVertical: 10,
    alignItems: 'center',
    borderRadius: RADIUS.pill,
  },
  segmentItemActive: {
    backgroundColor: COLORS.white,
    shadowColor: COLORS.shadow,
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.1,
    shadowRadius: 6,
    elevation: 2,
  },
  segmentText: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.labelSecondary,
  },
  segmentTextActive: {
    color: COLORS.labelPrimary,
    fontWeight: '700',
  },
  fieldGroup: {
    gap: 6,
  },
  label: {
    fontSize: 13,
    fontWeight: '600',
    color: COLORS.labelSecondary,
    paddingLeft: 4,
  },
  input: {
    backgroundColor: COLORS.glassInputFill,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.92)',
    borderRadius: RADIUS.input,
    paddingHorizontal: 15,
    paddingVertical: 13,
    fontSize: 16,
    color: COLORS.labelPrimary,
  },
  errorBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: COLORS.systemRedGlass,
    borderWidth: 1,
    borderColor: COLORS.systemRedBorder,
    borderRadius: 14,
    padding: 11,
  },
  errorText: {
    color: COLORS.systemRedText,
    fontSize: 13,
    fontWeight: '600',
    flex: 1,
  },
  statusBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: COLORS.systemGreenGlass,
    borderWidth: 1,
    borderColor: COLORS.systemGreenBorder,
    borderRadius: 14,
    padding: 11,
  },
  statusText: {
    color: COLORS.systemGreenText,
    fontSize: 13,
    fontWeight: '600',
    flex: 1,
  },
  serverToggle: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    paddingVertical: 6,
  },
  serverToggleText: {
    fontSize: 12,
    color: COLORS.labelSecondary,
  },
  serverBox: {
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.separator,
    paddingTop: 14,
    gap: 10,
  },
});
