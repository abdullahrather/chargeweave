import { Pressable, StyleSheet, Text as Plain, TextInput, View, type TextInputProps, type TextProps } from 'react-native';
import Svg, { Path, G } from 'react-native-svg';

import { fonts, themedStyles, useColors } from '@/theme';

const sizes = { title: 28, heading: 19, body: 16, small: 14 };

export function Text({
  size = 'body',
  weight = 'text',
  tone = 'text',
  style,
  ...props
}: TextProps & { size?: keyof typeof sizes; weight?: keyof typeof fonts; tone?: 'text' | 'muted' | 'link' | 'success' | 'danger' | 'onPrimary' }) {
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

export function Button({
  label,
  name,
  onPress,
  disabled,
  kind = 'plain',
}: {
  label: string;
  /** What a screen reader says, if several have the same label. */
  name?: string;
  onPress(): void;
  disabled?: boolean;
  kind?: 'plain' | 'primary' | 'danger';
}) {
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={name}
      accessibilityState={{ disabled }}
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }) => [styles.button, kind === 'primary' && styles.chosen, pressed && (kind === 'primary' ? styles.dimmed : styles.pressed), disabled && styles.disabled]}
    >
      <Text weight="medium" tone={({ plain: 'text', primary: 'onPrimary', danger: 'danger' } as const)[kind]}>
        {label}
      </Text>
    </Pressable>
  );
}

/** Something to write into, with its name above and what to know about it below. */
export function Field({ label, hint, problem, style, ...props }: TextInputProps & { label: string; hint?: string; problem?: string }) {
  const colors = useColors();
  const styles = useStyles();
  return (
    <View style={styles.field}>
      <Text weight="medium">{label}</Text>
      <TextInput
        {...props}
        accessibilityLabel={props.accessibilityLabel ?? label}
        accessibilityHint={problem ?? hint}
        style={[styles.input, props.multiline && styles.tall, problem !== undefined && { borderColor: colors.danger }, style]}
      />
      {(problem ?? hint) && (
        <Text size="small" tone={problem ? 'danger' : 'muted'} accessibilityRole={problem ? 'alert' : undefined}>
          {problem ?? hint}
        </Text>
      )}
    </View>
  );
}

/** One of several choices, or something to turn on and off. */
export function Chip({ label, name, chosen, disabled, onPress }: { label: string; name?: string; chosen: boolean; disabled?: boolean; onPress(): void }) {
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={name}
      accessibilityState={{ selected: chosen, disabled }}
      onPress={onPress}
      disabled={disabled}
      hitSlop={4}
      style={({ pressed }) => [styles.chip, chosen && styles.chosen, pressed && !chosen && styles.pressed, disabled && styles.disabled]}
    >
      <Text size="small" weight="medium" tone={chosen ? 'onPrimary' : 'text'}>
        {label}
      </Text>
    </Pressable>
  );
}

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
      minHeight: 48,
      paddingHorizontal: 16,
      borderRadius: 24,
      borderWidth: 1,
      borderColor: c.line,
      backgroundColor: c.surface,
      alignItems: 'center',
      justifyContent: 'center',
    },
    chosen: { backgroundColor: c.primary, borderColor: c.primary },
    pressed: { backgroundColor: c.pressed },
    dimmed: { opacity: 0.85 },
    disabled: { opacity: 0.6 },
    field: { gap: 6 },
    input: {
      minHeight: 48,
      paddingHorizontal: 14,
      paddingVertical: 10,
      borderRadius: 12,
      borderWidth: 1,
      borderColor: c.line,
      backgroundColor: c.background,
      color: c.text,
      fontFamily: fonts.text,
      fontSize: sizes.body,
    },
    tall: { minHeight: 108, textAlignVertical: 'top' },
  }),
);
