---
name: one-person-app
description: Builds a tiny phone app for one particular person with Expo and gets it running on their phone, designed around what that person cannot do. Use when the user wants a simple app for their child, toddler, parent, grandparent or partner, such as a talking picture app, a chore chart or a medication reminder, or asks how to keep such an app on the phone when the computer is off.
---

# App for one person

The app does one thing for one person. No accounts, no backend, no settings screen, no second feature: each one is something the person can get lost in or the builder has to keep running.

## Ask first

- Who is it for, and what is the one thing it does?
- What can they not do: read, see small text, hear well, tap precisely, stay on one screen, remember to open it?
- Which phone will it live on (iPhone or Android, model, OS version), and whose is it?
- Where and when is it used, and is there internet there?
- Must it work with the computer off? Is a paid Apple Developer membership available (iPhone only)? These two decide how it is installed, so settle them before building.

## Design from the constraint

| The person | So the app |
| --- | --- |
| Cannot read | No words to read, including errors and buttons. Pictures, and sound that says what happened. |
| Gets distracted or taps everything | One screen, nothing that leads out, no menus. Guided Access (iOS) or app pinning (Android) keeps them in it. |
| Sees poorly | Very large text and controls, high contrast, and the phone's text-size setting respected. |
| Taps imprecisely | The whole screen or half of it is the button. No swipes or long presses. A repeated tap does no harm. |
| Forgets | A local notification. A missed or silenced one must be acceptable; if it isn't, as with critical medicine, say the app can't be the only safeguard. |

A grown-up grants camera or notification permission during setup, because the person may not get past the dialog. The person's reaction on their own phone is the test; ask what they did and change that.

## Check before promising

- **"Says what it sees" needs a recognition model.** The camera module only takes pictures. A cloud vision API needs a key, which must not ship in the app (`EXPO_PUBLIC_` variables are readable in it), so it needs a small server and internet. An on-device model is a native library, so it needs a development build instead of Expo Go. Tell the user this trade before building.
- **Speech** (`expo-speech`) is silent on an iPhone in silent mode. Check `getAvailableVoicesAsync()` on the real phone for a voice in each language.
- `expo-camera`, `expo-speech` and local notifications work in Expo Go. Libraries with native code that Expo Go lacks, and Android push notifications, need a development build.

## Run it on the phone

These facts were read from Expo's docs and the app stores on 2026-12-25 and change often; recheck them before giving steps.

```bash
npx create-expo-app@latest
npx expo install expo-camera expo-speech   # only what the app needs
npx expo start                             # shows the QR code
```

- Expo Go from a store runs one SDK version. Check which, and if the new project differs, create it with `--template default@sdk-<number>`.
- iPhone: the App Store has Expo Go, but Expo's setup page still says to build it with `npx eas-cli@latest go` and TestFlight, which needs a paid Apple Developer membership. Try the store app first.
- iPhone: run `npx expo login` on the computer and sign in to Expo Go with the same account, or the project won't open. Scan the QR code.
- Android: install Expo Go from Google Play and scan the QR code from it.
- Phone and computer go on the same Wi-Fi. If that fails (public or guest networks), `npm i -g @expo/ngrok`, then `npx expo start --tunnel`; reloads are slower.

## Keep it working with the computer off

A project opened from `npx expo start` stops loading when the computer or server goes away, so it is only a preview. Say this at the start, not after the person has come to rely on it. A release build puts the code inside the app:

| Phone | Way | Needs |
| --- | --- | --- |
| Android | `eas build -p android --profile preview`, with `"android": {"buildType": "apk"}` in that profile in `eas.json`; install the APK | Expo account |
| Android | `npx expo run:android --variant release` | Android build tools on the computer |
| iPhone | EAS internal distribution: `eas device:create`, then `eas build -p ios --profile preview` with `"distribution": "internal"` in that profile | Paid Apple Developer membership, Expo account |
| iPhone | `npx expo run:ios --configuration Release` adding `--device` for the phone (that combination is unverified) | Mac with Xcode. A free Apple account works in Xcode, but the app expires after 7 days |

`eas` commands can be run as `npx eas-cli@latest`. After installing, turn the computer off and open the app.
