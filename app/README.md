# The app for drivers

Finds charging points where a driver can pay by card, without an account: a map with what is free right now, filters for plug and power, and each site with its prices. Android and iOS, in English and German, light and dark, with [Expo](https://expo.dev).

The driver scans the code on a charging point, pays on Stripe's page in the phone's browser, sees the energy and the cost while the car charges, stops it and gets the receipt and the invoice. Favourites and receipts exist only on the phone, so a phone that is lost loses them. The key to each payment is in the phone's secure storage.

It uses only the part of the API that needs no account (`/guests/…`). The position stays on the phone: the map asks the server for the section it shows, not for a place near you.

## Download it

Every [release](https://github.com/abdullahrather/chargeweave/releases/latest) has the app for Android attached, as `chargeweave-android-….apk`. It is made for a server on your own computer: it looks for the API at `http://localhost:8400`, which `adb reverse` leads there (see below). For a server at another address, build the app yourself with the variables below.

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

## What it was tried on

GitHub Actions goes through a whole visit on an Android emulator whenever the app changes: find the site, pay at the stand-in for Stripe, plug in, close the app and open it again, stop, and look at the receipt ([the steps](../interop/app/visit.yaml)). On a real Android phone, one visit was tried with a simulated station: pay at the stand-in, charge, and stop. The iOS app is made from the same code, but nobody has built it yet. Neither the real Stripe nor messages through a real Firebase project have been tried.

## Messages when the car is full

If the guest wants, the phone says when the car takes nothing any more, when charging is over, and when the station won't wait much longer for the car. That works on Android and needs a Firebase project of your own, which costs nothing:

1. In the [Firebase console](https://console.firebase.google.com), add an Android app with the package name `com.abdullahrather.chargeweave`, and save its `google-services.json` in this folder. Git ignores it. Then build the app.
2. Under **Project settings → Service accounts**, generate a private key, and give the server the file's path as `FIREBASE_CREDENTIALS`.

Google then learns that this phone gets a message, and what it says: the site, the energy and the amount. The server forgets the phone after the last message. Without Firebase the button isn't there, and the app shows the same while it is open.

## Checks

```sh
npm run lint && npm run typecheck && npm test
```
