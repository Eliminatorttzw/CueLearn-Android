/** CueLearn v3「光谱书签」实色容器、分区标题、标准主按钮与空态组件。 */
import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

import { RADIUS, SPACING, useAppTheme } from '../theme/tokens';

export function SurfaceCard({
  children,
  style,
  padded = true,
}: {
  children: React.ReactNode;
  style?: StyleProp<ViewStyle>;
  padded?: boolean;
}) {
  const { palette } = useAppTheme();
  return (
    <View
      style={[
        {
          backgroundColor: palette.surface,
          borderRadius: RADIUS.card,
          borderWidth: 1,
          borderColor: palette.border,
          padding: padded ? SPACING.lg : 0,
        },
        style,
      ]}
    >
      {children}
    </View>
  );
}

export function SectionHeader({
  title,
  actionLabel,
  onAction,
}: {
  title: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  const { palette } = useAppTheme();
  return (
    <View style={styles.sectionHeader}>
      <Text style={[styles.sectionTitle, { color: palette.textPrimary }]}>{title}</Text>
      {actionLabel && onAction ? (
        <Pressable
          onPress={onAction}
          accessibilityRole="button"
          accessibilityLabel={actionLabel}
          hitSlop={8}
          style={({ pressed }) => [styles.sectionActionBtn, pressed && { opacity: 0.7 }]}
        >
          <Text style={[styles.sectionActionText, { color: palette.primary }]}>{actionLabel}</Text>
          <Ionicons name="chevron-forward" size={16} color={palette.primary} />
        </Pressable>
      ) : null}
    </View>
  );
}

export function ActionButton({
  title,
  onPress,
  icon,
  variant = 'primary',
  loading = false,
  disabled = false,
  compact = false,
  style,
}: {
  title: string;
  onPress: () => void;
  icon?: keyof typeof Ionicons.glyphMap;
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
  loading?: boolean;
  disabled?: boolean;
  compact?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const { palette } = useAppTheme();
  const isDisabled = disabled || loading;

  const bgColor =
    variant === 'primary'
      ? palette.primary
      : variant === 'secondary'
        ? palette.surfaceElevated
        : variant === 'danger'
          ? palette.dangerBg
          : 'transparent';

  const borderColor =
    variant === 'primary'
      ? palette.primary
      : variant === 'secondary'
        ? palette.border
        : variant === 'danger'
          ? palette.dangerBorder
          : palette.border;

  const fgColor =
    variant === 'primary'
      ? palette.primaryText
      : variant === 'danger'
        ? palette.danger
        : palette.textPrimary;

  return (
    <Pressable
      onPress={onPress}
      disabled={isDisabled}
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityState={{ disabled: isDisabled, busy: loading }}
      style={({ pressed }) => [
        styles.buttonBase,
        {
          backgroundColor: bgColor,
          borderColor,
          minHeight: compact ? 44 : 50,
          paddingHorizontal: compact ? 14 : 18,
          opacity: isDisabled ? 0.5 : pressed ? 0.82 : 1,
        },
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator size="small" color={fgColor} />
      ) : (
        <>
          {icon ? <Ionicons name={icon} size={compact ? 17 : 19} color={fgColor} /> : null}
          <Text style={[styles.buttonText, { color: fgColor, fontSize: compact ? 14 : 16 }]}>
            {title}
          </Text>
        </>
      )}
    </Pressable>
  );
}

export function EmptyStateBox({
  icon,
  title,
  description,
  actionTitle,
  onAction,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  title: string;
  description: string;
  actionTitle?: string;
  onAction?: () => void;
}) {
  const { palette } = useAppTheme();
  return (
    <SurfaceCard style={{ gap: 12 }}>
      <View style={styles.emptyRow}>
        <View style={[styles.emptyIconWrap, { backgroundColor: palette.surfaceElevated }]}>
          <Ionicons name={icon} size={22} color={palette.primary} />
        </View>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={[styles.emptyTitle, { color: palette.textPrimary }]}>{title}</Text>
          <Text style={[styles.emptyDesc, { color: palette.textSecondary }]}>{description}</Text>
        </View>
      </View>
      {actionTitle && onAction ? (
        <ActionButton title={actionTitle} onPress={onAction} compact />
      ) : null}
    </SurfaceCard>
  );
}

const styles = StyleSheet.create({
  sectionHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    minHeight: 32,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '700',
    letterSpacing: -0.3,
  },
  sectionActionBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: 40,
    paddingLeft: 8,
    gap: 2,
  },
  sectionActionText: {
    fontSize: 14,
    fontWeight: '600',
  },
  buttonBase: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: RADIUS.md,
    borderWidth: 1,
    gap: 8,
  },
  buttonText: {
    fontWeight: '700',
  },
  emptyRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
  },
  emptyIconWrap: {
    width: 44,
    height: 44,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
  },
  emptyTitle: {
    fontSize: 16,
    fontWeight: '700',
  },
  emptyDesc: {
    fontSize: 14,
    lineHeight: 20,
  },
});
