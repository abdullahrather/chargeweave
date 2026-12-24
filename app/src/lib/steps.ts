import type { Palette } from '@/theme';

import type { Step } from './api/client';

export const stepColor = (colors: Palette, step: Step) =>
  step === 'charging' ? colors.primary : step === 'paid' || step === 'starting' ? colors.success : colors.muted;
