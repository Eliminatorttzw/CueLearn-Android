/**
 * Apple iOS 26 Liquid Glass 跨平台核心组件库（基于官方 expo-blur 与 expo-linear-gradient）。
 *
 * 设计要点：
 * 1. LiquidCanvas：在亮色基底上铺设克制的冰蓝/淡紫环境光斑，让前置液态玻璃产生真实通透折射层次。
 * 2. GlassCard：叠加原生 BlurView + 多段渐变玻璃面 + 顶部 1.5px 镜面高光条 + 柔和悬浮阴影。
 * 3. GlassButton：高光胶囊主按钮与半透明磨砂次按钮。
 * 4. FloatingGlassTabBar：iOS 26 标志性底部悬浮液态玻璃胶囊导航栏。
 */
import { Ionicons } from '@expo/vector-icons';
import { BlurView } from 'expo-blur';
import { LinearGradient } from 'expo-linear-gradient';
import React from 'react';
import {
  ActivityIndicator,
  Platform,
  Pressable,
  StyleProp,
  StyleSheet,
  Text,
  View,
  ViewStyle,
} from 'react-native';

import { COLORS, RADIUS } from '../theme/colors';

export type GlassVariant =
  | 'regular'
  | 'elevated'
  | 'clear'
  | 'tintedBlue'
  | 'tintedGreen'
  | 'tintedOrange'
  | 'tintedRed';

/** 液态玻璃亮色氛围画布：提供柔和通透的苹果壁纸级光影背景。 */
export function LiquidCanvas({ children }: { children: React.ReactNode }) {
  return (
    <View style={styles.canvasRoot}>
      <LinearGradient
        colors={['#EEF5FF', '#F3F4FA', '#F6F3FF']}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={StyleSheet.absoluteFill}
      />
      {/* 顶部天蓝光晕 */}
      <LinearGradient
        colors={['rgba(50, 173, 230, 0.24)', 'rgba(0, 136, 255, 0.08)', 'rgba(255, 255, 255, 0)']}
        start={{ x: 0.2, y: 0 }}
        end={{ x: 0.8, y: 1 }}
        style={styles.orbTopRight}
        pointerEvents="none"
      />
      {/* 中左淡紫折射光晕 */}
      <LinearGradient
        colors={['rgba(88, 86, 214, 0.16)', 'rgba(175, 82, 222, 0.06)', 'rgba(255, 255, 255, 0)']}
        start={{ x: 0, y: 0.2 }}
        end={{ x: 1, y: 0.8 }}
        style={styles.orbMidLeft}
        pointerEvents="none"
      />
      {/* 底部青白透光斑 */}
      <LinearGradient
        colors={['rgba(52, 199, 89, 0.10)', 'rgba(50, 173, 230, 0.14)', 'rgba(255, 255, 255, 0)']}
        start={{ x: 0.8, y: 0.8 }}
        end={{ x: 0.1, y: 0.1 }}
        style={styles.orbBottomRight}
        pointerEvents="none"
      />
      {children}
    </View>
  );
}

const VARIANT_GRADIENTS: Record<GlassVariant, readonly [string, string, string]> = {
  regular: ['rgba(255,255,255,0.84)', 'rgba(255,255,255,0.62)', 'rgba(255,255,255,0.74)'],
  elevated: ['rgba(255,255,255,0.92)', 'rgba(248,251,255,0.74)', 'rgba(255,255,255,0.86)'],
  clear: ['rgba(255,255,255,0.62)', 'rgba(255,255,255,0.38)', 'rgba(255,255,255,0.52)'],
  tintedBlue: ['rgba(232,244,255,0.88)', 'rgba(218,238,255,0.68)', 'rgba(236,247,255,0.82)'],
  tintedGreen: ['rgba(230,250,236,0.88)', 'rgba(215,245,224,0.68)', 'rgba(235,252,240,0.82)'],
  tintedOrange: ['rgba(255,244,225,0.90)', 'rgba(255,235,204,0.72)', 'rgba(255,247,232,0.84)'],
  tintedRed: ['rgba(255,235,234,0.90)', 'rgba(255,222,220,0.72)', 'rgba(255,240,239,0.84)'],
};

const VARIANT_BORDERS: Record<GlassVariant, string> = {
  regular: COLORS.glassBorder,
  elevated: 'rgba(255,255,255,0.94)',
  clear: 'rgba(255,255,255,0.65)',
  tintedBlue: 'rgba(0, 136, 255, 0.26)',
  tintedGreen: 'rgba(52, 199, 89, 0.30)',
  tintedOrange: 'rgba(255, 149, 0, 0.32)',
  tintedRed: 'rgba(255, 59, 48, 0.28)',
};

/** 液态玻璃卡片容器：融合原生模糊、渐变玻璃折射层与顶部镜面高光边。 */
export function GlassCard({
  children,
  variant = 'regular',
  radius = RADIUS.card,
  intensity = 38,
  style,
  contentStyle,
}: {
  children: React.ReactNode;
  variant?: GlassVariant;
  radius?: number;
  intensity?: number;
  style?: StyleProp<ViewStyle>;
  contentStyle?: StyleProp<ViewStyle>;
}) {
  return (
    <View style={[styles.glassShadowWrap, { borderRadius: radius }, style]}>
      <View
        style={[
          styles.glassClip,
          {
            borderRadius: radius,
            borderColor: VARIANT_BORDERS[variant],
          },
        ]}
      >
        <BlurView
          intensity={intensity}
          tint="light"
          experimentalBlurMethod={Platform.OS === 'android' ? 'dimezisBlurView' : 'none'}
          style={StyleSheet.absoluteFill}
        />
        <LinearGradient
          colors={VARIANT_GRADIENTS[variant]}
          start={{ x: 0.1, y: 0 }}
          end={{ x: 0.9, y: 1 }}
          style={StyleSheet.absoluteFill}
        />
        {/* 顶部液态镜面高光反射条 */}
        <LinearGradient
          colors={['rgba(255,255,255,0.95)', 'rgba(255,255,255,0.18)', 'rgba(255,255,255,0)']}
          start={{ x: 0.5, y: 0 }}
          end={{ x: 0.5, y: 1 }}
          style={styles.specularTopRim}
          pointerEvents="none"
        />
        <View style={[styles.glassInnerContent, contentStyle]}>{children}</View>
      </View>
    </View>
  );
}

/** 液态玻璃胶囊按钮：支持 iOS 26 亮蓝主按钮、磨砂玻璃次按钮与警示按钮。 */
export function GlassButton({
  title,
  onPress,
  variant = 'primary',
  icon,
  loading = false,
  disabled = false,
  compact = false,
  style,
}: {
  title: string;
  onPress: () => void;
  variant?: 'primary' | 'glass' | 'destructive';
  icon?: keyof typeof Ionicons.glyphMap;
  loading?: boolean;
  disabled?: boolean;
  compact?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const isDisabled = disabled || loading;

  if (variant === 'primary') {
    return (
      <Pressable
        onPress={onPress}
        disabled={isDisabled}
        style={({ pressed }) => [
          styles.primaryBtnShadow,
          pressed && styles.pressedScale,
          isDisabled && styles.disabledOpacity,
          style,
        ]}
      >
        <LinearGradient
          colors={['#2BA0FF', COLORS.systemBlue, '#0070E0']}
          start={{ x: 0.15, y: 0 }}
          end={{ x: 0.85, y: 1 }}
          style={[styles.btnBase, compact && styles.btnCompact]}
        >
          <View style={styles.btnSpecularHighlight} pointerEvents="none" />
          {loading ? (
            <ActivityIndicator color={COLORS.white} size="small" />
          ) : (
            <View style={styles.btnRow}>
              {icon ? <Ionicons name={icon} size={compact ? 16 : 18} color={COLORS.white} /> : null}
              <Text style={[styles.primaryBtnText, compact && styles.btnTextCompact]}>{title}</Text>
            </View>
          )}
        </LinearGradient>
      </Pressable>
    );
  }

  const isDestructive = variant === 'destructive';
  return (
    <Pressable
      onPress={onPress}
      disabled={isDisabled}
      style={({ pressed }) => [
        styles.glassBtnWrap,
        isDestructive && styles.destructiveBtnWrap,
        compact && styles.btnCompact,
        pressed && styles.pressedScale,
        isDisabled && styles.disabledOpacity,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={isDestructive ? COLORS.systemRedText : COLORS.systemBlue} size="small" />
      ) : (
        <View style={styles.btnRow}>
          {icon ? (
            <Ionicons
              name={icon}
              size={compact ? 16 : 18}
              color={isDestructive ? COLORS.systemRedText : COLORS.systemBlue}
            />
          ) : null}
          <Text
            style={[
              styles.glassBtnText,
              isDestructive && styles.destructiveBtnText,
              compact && styles.btnTextCompact,
            ]}
          >
            {title}
          </Text>
        </View>
      )}
    </Pressable>
  );
}

/** 轻量液态玻璃徽章/胶囊标签。 */
export function GlassPill({
  label,
  tone = 'blue',
  style,
}: {
  label: string;
  tone?: 'blue' | 'green' | 'orange' | 'red' | 'neutral';
  style?: StyleProp<ViewStyle>;
}) {
  const toneStyles = {
    blue: { bg: COLORS.systemBlueGlass, border: COLORS.systemBlueBorder, text: COLORS.systemBlueDeep },
    green: { bg: COLORS.systemGreenGlass, border: COLORS.systemGreenBorder, text: COLORS.systemGreenText },
    orange: { bg: COLORS.systemOrangeGlass, border: COLORS.systemOrangeBorder, text: COLORS.systemOrangeText },
    red: { bg: COLORS.systemRedGlass, border: COLORS.systemRedBorder, text: COLORS.systemRedText },
    neutral: { bg: 'rgba(255,255,255,0.68)', border: COLORS.glassBorder, text: COLORS.labelSecondary },
  }[tone];

  return (
    <View
      style={[
        styles.pillContainer,
        { backgroundColor: toneStyles.bg, borderColor: toneStyles.border },
        style,
      ]}
    >
      <Text style={[styles.pillText, { color: toneStyles.text }]} numberOfLines={1}>
        {label}
      </Text>
    </View>
  );
}

export interface GlassTabItem {
  key: 'learn' | 'vocab' | 'profile';
  label: string;
  icon: keyof typeof Ionicons.glyphMap;
  activeIcon: keyof typeof Ionicons.glyphMap;
}

/** iOS 26 标志性底部悬浮液态玻璃胶囊 Tab Bar（选中态呈现通透玻璃透镜胶囊）。 */
export function FloatingGlassTabBar({
  items,
  activeKey,
  onSelect,
}: {
  items: GlassTabItem[];
  activeKey: 'learn' | 'vocab' | 'profile';
  onSelect: (key: 'learn' | 'vocab' | 'profile') => void;
}) {
  return (
    <View style={styles.tabDockOuter} pointerEvents="box-none">
      <View style={styles.tabDockShadow}>
        <View style={styles.tabDockClip}>
          <BlurView
            intensity={55}
            tint="light"
            experimentalBlurMethod={Platform.OS === 'android' ? 'dimezisBlurView' : 'none'}
            style={StyleSheet.absoluteFill}
          />
          <LinearGradient
            colors={['rgba(255,255,255,0.88)', 'rgba(246,249,255,0.74)', 'rgba(255,255,255,0.84)']}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 1 }}
            style={StyleSheet.absoluteFill}
          />
          <View style={styles.tabDockRim} pointerEvents="none" />

          <View style={styles.tabRow}>
            {items.map((item) => {
              const active = item.key === activeKey;
              return (
                <Pressable
                  key={item.key}
                  onPress={() => onSelect(item.key)}
                  style={[styles.tabPill, active && styles.tabPillActive]}
                >
                  <Ionicons
                    name={active ? item.activeIcon : item.icon}
                    size={21}
                    color={active ? COLORS.systemBlue : COLORS.labelSecondary}
                  />
                  <Text style={[styles.tabLabel, active && styles.tabLabelActive]}>
                    {item.label}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  canvasRoot: {
    flex: 1,
    backgroundColor: COLORS.canvasBase,
    overflow: 'hidden',
  },
  orbTopRight: {
    position: 'absolute',
    top: -90,
    right: -70,
    width: 320,
    height: 320,
    borderRadius: 160,
  },
  orbMidLeft: {
    position: 'absolute',
    top: 230,
    left: -110,
    width: 300,
    height: 300,
    borderRadius: 150,
  },
  orbBottomRight: {
    position: 'absolute',
    bottom: -80,
    right: -50,
    width: 280,
    height: 280,
    borderRadius: 140,
  },
  glassShadowWrap: {
    shadowColor: COLORS.shadow,
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.08,
    shadowRadius: 22,
    elevation: 4,
  },
  glassClip: {
    overflow: 'hidden',
    borderWidth: 1,
  },
  specularTopRim: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    height: 26,
  },
  glassInnerContent: {
    padding: 18,
  },
  primaryBtnShadow: {
    borderRadius: RADIUS.pill,
    shadowColor: COLORS.systemBlue,
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.28,
    shadowRadius: 16,
    elevation: 5,
  },
  btnBase: {
    borderRadius: RADIUS.pill,
    paddingVertical: 15,
    paddingHorizontal: 22,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.38)',
  },
  btnCompact: {
    paddingVertical: 10,
    paddingHorizontal: 16,
  },
  btnSpecularHighlight: {
    position: 'absolute',
    top: 1,
    left: 16,
    right: 16,
    height: 12,
    borderRadius: 99,
    backgroundColor: 'rgba(255,255,255,0.28)',
  },
  btnRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  primaryBtnText: {
    color: COLORS.white,
    fontSize: 16,
    fontWeight: '700',
    letterSpacing: -0.2,
  },
  btnTextCompact: {
    fontSize: 14,
  },
  glassBtnWrap: {
    borderRadius: RADIUS.pill,
    paddingVertical: 13,
    paddingHorizontal: 18,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(255,255,255,0.74)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.92)',
    shadowColor: COLORS.shadow,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
    elevation: 2,
  },
  destructiveBtnWrap: {
    backgroundColor: COLORS.systemRedGlass,
    borderColor: COLORS.systemRedBorder,
  },
  glassBtnText: {
    color: COLORS.systemBlue,
    fontSize: 15,
    fontWeight: '700',
    letterSpacing: -0.2,
  },
  destructiveBtnText: {
    color: COLORS.systemRedText,
  },
  pressedScale: {
    opacity: 0.86,
    transform: [{ scale: 0.985 }],
  },
  disabledOpacity: {
    opacity: 0.5,
  },
  pillContainer: {
    paddingHorizontal: 11,
    paddingVertical: 5,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
    alignSelf: 'flex-start',
  },
  pillText: {
    fontSize: 12,
    fontWeight: '700',
    letterSpacing: -0.1,
  },
  tabDockOuter: {
    position: 'absolute',
    left: 20,
    right: 20,
    bottom: 10,
  },
  tabDockShadow: {
    borderRadius: RADIUS.pill,
    shadowColor: COLORS.shadow,
    shadowOffset: { width: 0, height: 12 },
    shadowOpacity: 0.14,
    shadowRadius: 24,
    elevation: 10,
  },
  tabDockClip: {
    borderRadius: RADIUS.pill,
    overflow: 'hidden',
    borderWidth: 1.2,
    borderColor: 'rgba(255,255,255,0.92)',
    padding: 5,
  },
  tabDockRim: {
    position: 'absolute',
    top: 0,
    left: 24,
    right: 24,
    height: 1.5,
    backgroundColor: 'rgba(255,255,255,0.98)',
  },
  tabRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  tabPill: {
    flex: 1,
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 8,
    borderRadius: RADIUS.pill,
    gap: 2,
    minHeight: 52,
  },
  tabPillActive: {
    backgroundColor: COLORS.systemBlueGlass,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.85)',
  },
  tabLabel: {
    fontSize: 11,
    fontWeight: '600',
    color: COLORS.labelSecondary,
  },
  tabLabelActive: {
    color: COLORS.systemBlue,
    fontWeight: '700',
  },
});
