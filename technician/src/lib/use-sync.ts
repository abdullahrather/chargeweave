import { addNetworkStateListener } from 'expo-network';
import { useEffect } from 'react';
import { AppState } from 'react-native';

import { sync } from './sync';

const MINUTE = 60_000;

/** Asks the server at once, every minute, on coming back to the app, and when there is a connection again. */
export function useSync(on: boolean) {
  useEffect(() => {
    if (!on) return;
    void sync();
    // Stands still while the app is in the background.
    const awake = () => AppState.currentState !== 'background' && void sync();
    const timer = setInterval(awake, MINUTE);
    const app = AppState.addEventListener('change', (state) => state === 'active' && void sync());
    const network = addNetworkStateListener(({ isConnected }) => isConnected && awake());
    return () => {
      clearInterval(timer);
      app.remove();
      network.remove();
    };
  }, [on]);
}
