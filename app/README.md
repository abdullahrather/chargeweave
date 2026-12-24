# The app for drivers

Finds charging points where a driver can pay by card, without an account: a map with what is free right now, filters for plug and power, and each site with its prices. Android and iOS, in English and German, light and dark, with [Expo](https://expo.dev).

It uses only the part of the API that anyone may read (`/guests/…`). The position stays on the phone: the map asks the server for the section it shows, not for a place near you.

## Run it

You need Node.js 24, and Android Studio for an Android phone or emulator, or Xcode for an iPhone or simulator. The map is native code, so the Expo Go app isn't enough.

```sh
docker compose up -d                       # the API, in the folder above
npm ci
npx expo run:android                       # or run:ios
```

| Variable | Meaning | Default |
|---|---|---|
| `EXPO_PUBLIC_API_URL` | where the phone reaches the API | `http://localhost:8400` |
| `EXPO_PUBLIC_WEB_URL` | where it reaches the website, which guests pay on | `http://localhost:3000` |
| `EXPO_PUBLIC_MAP_URL` | the map's background | [OpenFreeMap](https://openfreemap.org), which needs no key |

A phone or emulator has a `localhost` of its own. `adb reverse tcp:8400 tcp:8400` and `adb reverse tcp:3000 tcp:3000` lead an Android one to your computer.

The map is empty until a site lets guests pay and has a position. The [simulated city](../simulator/README.md#a-whole-city) brings some around Hannover.

## Checks

```sh
npm run lint && npm run typecheck && npm test
```
