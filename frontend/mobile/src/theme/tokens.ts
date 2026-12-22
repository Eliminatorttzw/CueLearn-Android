/** CueLearn v3「光谱书签」原创设计令牌系统（深浅双主题 + 四段彩虹学习环色带）。
 *
 * 严格遵循第 2.1 节无障碍与排版规范：
 * - 常规正文对比度 >= 4.5:1，关键图形 >= 3:1；
 * - 4 dp 间距网格，页面边距 20 dp，区块间距 24 dp，内容面圆角 16 dp；
 * - 不使用毛玻璃模糊、折射光斑或漂浮胶囊底栏，全部采用实色分区与细分隔线。
 */
import React, { createContext, useContext } from 'react';
import { useColorScheme } from 'react-native';

export type ThemePreference = 'system' | 'dark' | 'light';

export interface ThemePalette {
  mode: 'dark' | 'light';
  bg: string;
  surface: string;
  surfaceElevated: string;
  border: string;
  divider: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  primary: string;
  primaryText: string;
  primarySoftBg: string;
  primaryBorder: string;
  ringTrack: string;
  ringTick: string;
  danger: string;
  dangerBg: string;
  dangerBorder: string;
  warning: string;
  warningBg: string;
  warningBorder: string;
  success: string;
  successBg: string;
  successBorder: string;
  info: string;
  infoBg: string;
  infoBorder: string;
  tabBarBg: string;
  tabInactive: string;
}

export const DARK_PALETTE: ThemePalette = {
  mode: 'dark',
  bg: '#10131B',
  surface: '#1B2130',
  surfaceElevated: '#232B3E',
  border: '#2B3449',
  divider: '#252E42',
  textPrimary: '#F5F7FB',
  textSecondary: '#A8B3C9',
  textMuted: '#7E8BA6',
  primary: '#76E4CC',
  primaryText: '#081C18',
  primarySoftBg: '#162C2B',
  primaryBorder: '#2C5C56',
  ringTrack: '#262F42',
  ringTick: '#10131B',
  danger: '#FF7A7A',
  dangerBg: '#2F1B22',
  dangerBorder: '#5E2B35',
  warning: '#FFB85C',
  warningBg: '#302418',
  warningBorder: '#614626',
  success: '#5EE2A0',
  successBg: '#162E25',
  successBorder: '#295D48',
  info: '#7CB8FF',
  infoBg: '#19263D',
  infoBorder: '#2D4875',
  tabBarBg: '#141925',
  tabInactive: '#8995AE',
};

export const LIGHT_PALETTE: ThemePalette = {
  mode: 'light',
  bg: '#F5F6FA',
  surface: '#FFFFFF',
  surfaceElevated: '#EEF1F7',
  border: '#DCE2EE',
  divider: '#E6EAF2',
  textPrimary: '#172036',
  textSecondary: '#4B5873',
  textMuted: '#6E7C98',
  primary: '#006B5F',
  primaryText: '#FFFFFF',
  primarySoftBg: '#E6F4F1',
  primaryBorder: '#B3DDD5',
  ringTrack: '#E2E7F0',
  ringTick: '#FFFFFF',
  danger: '#C62828',
  dangerBg: '#FDECEC',
  dangerBorder: '#F5C2C2',
  warning: '#A65200',
  warningBg: '#FFF4E5',
  warningBorder: '#F3D2A2',
  success: '#0E7A4B',
  successBg: '#E8F7EF',
  successBorder: '#B5E3CB',
  info: '#1558B0',
  infoBg: '#EAF2FF',
  infoBorder: '#BFD7FA',
  tabBarBg: '#FFFFFF',
  tabInactive: '#66738E',
};

/** 彩虹学习环四段光谱色带（仅用于学习环圆弧与对应图例刻度）。 */
export const SPECTRUM_BANDS = {
  review: { start: '#FF5E62', end: '#FF9A44', solid: '#FF7852', label: '复习' },
  context: { start: '#F6C026', end: '#2BD2A8', solid: '#46C989', label: '语境' },
  transfer: { start: '#22C3A6', end: '#5B6EF5', solid: '#3E95D2', label: '迁移' },
  recheck: { start: '#6366F1', end: '#D946EF', solid: '#9C55F0', label: '回访' },
} as const;

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  page: 20,
  section: 24,
  xl: 32,
} as const;

export const RADIUS = {
  sm: 8,
  md: 12,
  card: 16,
  pill: 999,
} as const;

export interface ThemeContextValue {
  palette: ThemePalette;
  preference: ThemePreference;
  reducedMotion: boolean;
  setPreference: (pref: ThemePreference) => void;
  setReducedMotion: (val: boolean) => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  palette: DARK_PALETTE,
  preference: 'system',
  reducedMotion: false,
  setPreference: () => {},
  setReducedMotion: () => {},
});

export function ThemeProvider({
  preference,
  reducedMotion,
  setPreference,
  setReducedMotion,
  children,
}: {
  preference: ThemePreference;
  reducedMotion: boolean;
  setPreference: (pref: ThemePreference) => void;
  setReducedMotion: (val: boolean) => void;
  children: React.ReactNode;
}) {
  const sys = useColorScheme();
  const resolved = preference === 'system' ? (sys === 'light' ? 'light' : 'dark') : preference;
  const palette = resolved === 'light' ? LIGHT_PALETTE : DARK_PALETTE;
  return React.createElement(
    ThemeContext.Provider,
    { value: { palette, preference, reducedMotion, setPreference, setReducedMotion } },
    children
  );
}

export function useAppTheme(): ThemeContextValue {
  return useContext(ThemeContext);
}
