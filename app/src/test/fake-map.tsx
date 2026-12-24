// The map as a plain view with its markers, because tests have no native code.
import { useEffect, useImperativeHandle, type ReactNode, type Ref } from 'react';
import { View } from 'react-native';

/** What the map shows, which a test can change. */
export const view = { bounds: [9, 52, 10, 53], zoom: 10 };
export const camera = { flyTo: jest.fn(), fitBounds: jest.fn() };

export function Map({ children, ref, onDidFinishLoadingMap }: { children: ReactNode; ref?: Ref<unknown>; onDidFinishLoadingMap?(): void }) {
  useImperativeHandle(ref, () => ({ getViewState: async () => view }));
  useEffect(() => void onDidFinishLoadingMap?.(), []); // eslint-disable-line react-hooks/exhaustive-deps
  return <View>{children}</View>;
}

export function Camera({ ref }: { ref?: Ref<unknown> }) {
  useImperativeHandle(ref, () => camera);
  return null;
}

export const Marker = ({ children }: { children: ReactNode }) => children;
export const NativeUserLocation = () => null;
