import { useColorScheme } from 'react-native';

// The colours of the website (web/src/app/[lang]/globals.css), light and dark.
const light = {
  background: '#F6F8FC',
  surface: '#FFFFFF',
  text: '#0B1020',
  muted: '#4A5268',
  line: '#DFE4EE',
  pressed: '#EBEFF8',
  primary: '#2350F0',
  onPrimary: '#FFFFFF',
  link: '#2350F0',
  success: '#0D6138',
  danger: '#B3141F',
  mark: '#2350F0',
  markCharge: '#0B1020',
};

export type Palette = typeof light;

const dark: Palette = {
  background: '#0B1020',
  surface: '#121930',
  text: '#F2F5FC',
  muted: '#A3AEC8',
  line: '#26304C',
  pressed: '#1B2440',
  primary: '#C8F31D',
  onPrimary: '#0B1020',
  link: '#9DB4FF',
  success: '#7FE3AE',
  danger: '#FF9A96',
  mark: '#FFFFFF',
  markCharge: '#C8F31D',
};

/** The colours for the phone's light or dark mode. */
export function useColors(): Palette {
  return useColorScheme() === 'dark' ? dark : light;
}

/** A screen's styles made from the colours of the phone's mode, once per mode. */
export function themedStyles<T>(make: (c: Palette) => T): () => T {
  const made = new Map<Palette, T>();
  return function useStyles() {
    const c = useColors();
    if (!made.has(c)) made.set(c, make(c));
    return made.get(c)!;
  };
}

export const fonts = { text: 'Geist_400Regular', medium: 'Geist_500Medium', bold: 'Geist_600SemiBold' };

/** The widest that text and lists get, for tablets. */
export const contentWidth = 640;
