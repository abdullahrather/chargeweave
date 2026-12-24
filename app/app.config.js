const fs = require('node:fs');
const path = require('node:path');

/** From the Firebase project of whoever builds the app. Without it the app gets no messages. */
const firebase = 'google-services.json';

/** Adds to app.json what depends on the server that the app is built for. */
module.exports = ({ config }) => {
  const server = process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8400';
  const push = fs.existsSync(path.join(__dirname, firebase));
  // Without encryption only if the server has none, such as the one on your own computer.
  const android = { usesCleartextTraffic: server.startsWith('http:') };
  return {
    ...config,
    android: { ...config.android, ...(push && { googleServicesFile: `./${firebase}` }) },
    extra: { ...config.extra, push },
    plugins: [...config.plugins, ['expo-build-properties', { android }]],
  };
};
