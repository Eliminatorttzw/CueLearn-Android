/** 实色固定四栏底部导航栏（今日 / 学习 / 词本 / 我的；48dp 最小热区，无毛玻璃与漂浮胶囊）。 */
import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useAppTheme } from '../theme/tokens';

export type MainTabKey = 'today' | 'learn' | 'vocab' | 'profile';

interface TabConfig {
  key: MainTabKey;
  label: string;
  icon: keyof typeof Ionicons.glyphMap;
  activeIcon: keyof typeof Ionicons.glyphMap;
}

const TABS: TabConfig[] = [
  { key: 'today', label: '今日', icon: 'aperture-outline', activeIcon: 'aperture' },
  { key: 'learn', label: '学习', icon: 'play-circle-outline', activeIcon: 'play-circle' },
  { key: 'vocab', label: '词本', icon: 'book-outline', activeIcon: 'book' },
  { key: 'profile', label: '我的', icon: 'person-outline', activeIcon: 'person' },
];

export function SolidTabBar({
  activeKey,
  onSelect,
}: {
  activeKey: MainTabKey;
  onSelect: (key: MainTabKey) => void;
}) {
  const { palette } = useAppTheme();

  return (
    <View
      style={[
        styles.bar,
        {
          backgroundColor: palette.tabBarBg,
          borderTopColor: palette.border,
        },
      ]}
    >
      {TABS.map((item) => {
        const active = item.key === activeKey;
        const color = active ? palette.primary : palette.tabInactive;
        return (
          <Pressable
            key={item.key}
            onPress={() => onSelect(item.key)}
            accessibilityRole="tab"
            accessibilityState={{ selected: active }}
            accessibilityLabel={item.label}
            style={styles.tabItem}
          >
            <Ionicons name={active ? item.activeIcon : item.icon} size={22} color={color} />
            <Text style={[styles.tabLabel, { color, fontWeight: active ? '700' : '500' }]}>
              {item.label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row',
    borderTopWidth: 1,
    paddingTop: 6,
    paddingBottom: 6,
    minHeight: 58,
  },
  tabItem: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 48,
    gap: 3,
  },
  tabLabel: {
    fontSize: 12,
  },
});
