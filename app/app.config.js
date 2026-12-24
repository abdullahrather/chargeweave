/** Adds to app.json what depends on the server that the app is built for. */
module.exports = ({ config }) => {
  const server = process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8400';
  // Without encryption only if the server has none, such as the one on your own computer.
  const android = { usesCleartextTraffic: server.startsWith('http:') };
  return { ...config, plugins: [...config.plugins, ['expo-build-properties', { android }]] };
};
