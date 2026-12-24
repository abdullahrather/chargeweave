// What the phone does itself, for all tests.
jest.mock('expo-localization', () => ({ getLocales: () => [{ languageCode: jest.requireActual('./language').language.code }] }));
jest.mock('expo-secure-store', () => jest.requireActual('./fake-secrets'));
jest.mock('expo-sqlite', () => jest.requireActual('./fake-sqlite'));
jest.mock('expo-file-system', () => jest.requireActual('./fake-files'));
jest.mock('expo-image-picker', () => jest.requireActual('./fake-camera'));
jest.mock('expo-image-manipulator', () => jest.requireActual('./fake-camera'));
jest.mock('expo-camera', () => jest.requireActual('./fake-scanner'));
jest.mock('expo-crypto', () => ({ randomUUID: () => jest.requireActual('node:crypto').randomUUID() }));
jest.mock('expo-network', () => ({ addNetworkStateListener: () => ({ remove: () => undefined }) }));
