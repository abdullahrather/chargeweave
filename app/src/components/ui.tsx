import { Pressable, StyleSheet, Text as Plain, View, type TextProps } from 'react-native';
import Svg, { Path, G } from 'react-native-svg';

import type { PointState } from '@/lib/api/client';
import { fonts, themedStyles, useColors, type Palette } from '@/theme';

const sizes = { title: 28, heading: 19, body: 16, small: 14 };

export function Text({
  size = 'body',
  weight = 'text',
  tone = 'text',
  style,
  ...props
}: TextProps & { size?: keyof typeof sizes; weight?: keyof typeof fonts; tone?: 'text' | 'muted' | 'link' | 'danger' | 'onPrimary' }) {
  const colors = useColors();
  const fontSize = sizes[size];
  return (
    <Plain
      {...props}
      style={[
        { fontFamily: fonts[weight], fontSize, lineHeight: Math.round(fontSize * (size === 'title' ? 1.15 : 1.4)), color: colors[tone] },
        size === 'title' && { letterSpacing: -0.6 },
        style,
      ]}
    />
  );
}

export function Button({ label, onPress, disabled }: { label: string; onPress(): void; disabled?: boolean }) {
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }) => [styles.button, pressed && styles.pressed, disabled && styles.disabled]}
    >
      <Text weight="medium">{label}</Text>
    </Pressable>
  );
}

/** One of several choices, or something to turn on and off. */
export function Chip({ label, chosen, onPress }: { label: string; chosen: boolean; onPress(): void }) {
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected: chosen }}
      onPress={onPress}
      hitSlop={4}
      style={({ pressed }) => [styles.chip, chosen && styles.chosen, pressed && !chosen && styles.pressed]}
    >
      <Text size="small" weight="medium" tone={chosen ? 'onPrimary' : 'text'}>
        {label}
      </Text>
    </Pressable>
  );
}

export const stateColor = (colors: Palette, state: PointState) =>
  ({ free: colors.success, in_use: colors.primary, out_of_order: colors.danger, offline: colors.muted })[state];

export function Dot({ color }: { color: string }) {
  return <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: color }} />;
}

export function Logo({ size }: { size: number }) {
  const colors = useColors();
  return (
    <Svg width={size} height={size} viewBox="5 5 54 54">
      <G transform="rotate(45 32 32)">
        <Path
          fill={colors.mark}
          d="M11 18.5h5v9h-5a4.5 4.5 0 0 1 0-9ZM30 18.5h23a4.5 4.5 0 0 1 0 9H30ZM27.5 11v23h-9V11a4.5 4.5 0 0 1 9 0ZM27.5 48v5a4.5 4.5 0 0 1-9 0v-5ZM11 36.5h23v9H11a4.5 4.5 0 0 1 0-9ZM48 36.5h5a4.5 4.5 0 0 1 0 9h-5Z"
        />
        <Path fill={colors.markCharge} d="M45.5 11v5h-9v-5a4.5 4.5 0 0 1 9 0ZM45.5 30v23a4.5 4.5 0 0 1-9 0V30Z" />
      </G>
    </Svg>
  );
}

const useStyles = themedStyles((c) =>
  StyleSheet.create({
    button: {
      minHeight: 48,
      paddingHorizontal: 20,
      borderRadius: 12,
      borderWidth: 1,
      borderColor: c.line,
      backgroundColor: c.surface,
      alignItems: 'center',
      justifyContent: 'center',
    },
    chip: {
      minHeight: 40,
      paddingHorizontal: 14,
      borderRadius: 20,
      borderWidth: 1,
      borderColor: c.line,
      backgroundColor: c.surface,
      alignItems: 'center',
      justifyContent: 'center',
    },
    chosen: { backgroundColor: c.primary, borderColor: c.primary },
    pressed: { backgroundColor: c.pressed },
    disabled: { opacity: 0.6 },
  }),
);
