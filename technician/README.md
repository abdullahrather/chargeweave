# The app for technicians

A technician's tickets on the phone, also where there is no signal, such as in an underground car park. Android and iOS, in English and German, light and dark, with [Expo](https://expo.dev).

The technician signs in with the account of the website, or with the one of their organisation if it has set up single sign-on. For that, the phone's browser opens the organisation's own page and leads back to the app. They see the tickets given to them, the most urgent first. A ticket shows where it is, what is wrong, its checklists and what has happened so far. They answer the steps, take photos, note the spare parts they used, add notes and change the state.

They can also scan the code on a station, or type it, and see the station, everything that is open there and who does it. A ticket of somebody else can be taken over; that needs a connection, because others may want it too. The phone knows the organisation's stations, so it finds them without a signal and then shows the technician's own tickets.

For a **spare part**, they choose where it came from, which the app remembers, and see how many should be there. The list of parts is on the phone as well, with the numbers from when it last had a connection, less what was used since. A part is always accepted, even if there should have been none left; the website then asks to count again.

## Without a signal

The phone keeps a copy of the technician's open tickets, and of those that they finished in the last week. Whatever they do is saved on the phone first, and sent as soon as the server can be reached, in the order it was done. Photos are made smaller first, to 2000 pixels. Text that was typed but not saved yet also outlives closing the app. It works like this:

- **Nothing happens twice.** Each note, photo, spare part or change of state carries an id made on the phone. If the answer got lost on the way, it is sent again, and the server recognises it.
- **Nothing disappears silently.** If the server refuses something, for example because somebody has closed the ticket meanwhile, the ticket shows what it was and why. The technician sends it again, opens the ticket again, or discards it. What they did to this ticket afterwards waits for that decision; other tickets go on.
- **The sign-in can run out.** The work stays on the phone and is sent after the same person has signed in again. Nobody else can sign in on that phone until then, unless it is signed out completely, which warns if work would be lost.

The app sends and asks when it is opened, when there is a connection again, and every minute while it is open. It does nothing in the background.

The token is in the phone's secure storage. The tickets and the photos that wait are in files that only the app can read, and that Android leaves out of its backups. Signing out deletes all of it. Photos that the server has are loaded from there when somebody looks at them, so they need a signal.

Not in the app yet: messages about new tickets. Tickets are made on the website.

## Download it

Every [release](https://github.com/abdullahrather/chargeweave/releases/latest) has the app for Android attached, as `chargeweave-field-android-….apk`. It is made for a server on your own computer: it looks for the API at `http://localhost:8400`, which `adb reverse` leads there (see below). For a server at another address, build the app yourself with the variable below.

## Run it

You need Node.js 24, and Android Studio for an Android phone or emulator, or Xcode for an iPhone or simulator.

```sh
docker compose up -d                       # the API, in the folder above
npm ci
npx expo run:android                       # or run:ios
```

`EXPO_PUBLIC_API_URL` says where the phone reaches the API (default `http://localhost:8400`). A phone or emulator has a `localhost` of its own; `adb reverse tcp:8400 tcp:8400` leads an Android one to your computer.

To have something to do, invite somebody as a technician on the website, and give them a ticket.

## What it was tried on

GitHub Actions does a technician's work on an Android emulator when the app changes: sign in, lose the connection to the server, answer a checklist, add a photo from the library, note a spare part, write a note, finish the ticket, close the app and open it again, then get the connection back. At the end it checks that the server has everything once and in order ([the steps](../interop/technician)). On a real Android phone, one ticket was worked on in flight mode, with its checklist, a photo, spare parts and a note, and everything arrived once when the connection was back. Signing in with an organisation's own account hasn't been tried on a device, and the iOS app, made from the same code, hasn't been built yet.

## Checks

```sh
npm run lint && npm run typecheck && npm test
```
