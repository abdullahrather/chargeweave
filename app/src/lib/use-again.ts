import { useFocusEffect } from 'expo-router';
import { useCallback } from 'react';
import { AppState } from 'react-native';

/**
 * Reads at once, when somebody comes back to the app or the screen, and that many milliseconds
 * after each answer. Without a number only at once and on coming back.
 */
export function useAgain(read: () => Promise<void>, every: number | null) {
  useFocusEffect(
    useCallback(() => {
      let over = false;
      let busy = false;
      let timer: ReturnType<typeof setTimeout> | undefined;
      const run = async () => {
        if (busy) return;
        busy = true;
        clearTimeout(timer);
        await read();
        busy = false;
        // Stands still while the app is in the background.
        if (!over && every !== null && AppState.currentState !== 'background') timer = setTimeout(run, every);
      };
      void run();
      const listener = AppState.addEventListener('change', (state) => {
        if (state === 'active') void run();
      });
      return () => {
        over = true;
        clearTimeout(timer);
        listener.remove();
      };
    }, [read, every]),
  );
}
