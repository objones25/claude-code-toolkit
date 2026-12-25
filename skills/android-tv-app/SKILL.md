---
name: android-tv-app
description: Builds a small personal app for a Google TV or Android TV and installs it over Wi-Fi with adb, with remote-control navigation and a way to uninstall it. Use when the user wants their own app on their TV, such as a kids channel that only plays videos a parent picked, wants to sideload an app onto a TV, or can't connect adb to a TV or find an installed app on its home screen.
---

# Personal app on a Google TV

The user may not be a developer. Explain each step in plain words, and before writing code ask what the app should do, where its content comes from and which TV it is for. Ask before installing tools or accepting SDK licenses on their computer.

## Only the TV they named

The IP the user gave is the only device to touch. A phone or a second TV may also be connected, so pass `-s <serial>` on every command after connecting, and confirm with `adb devices -l` that the serial is that TV. Never scan the network for devices.

## Connecting

The TV and the computer are on the same Wi-Fi. On the TV:

1. Open Settings, About (the row it sits under varies by TV) and select the Build entry repeatedly until it says you are a developer.
2. In Developer options, turn on Wireless debugging. adb's docs require Android 13 or later on a TV for this.
3. Choose to pair with a pairing code. The TV shows an IP, a port and a code.

```bash
adb pair <ip>:<pairing-port>      # then type the code
adb devices -l                    # may already list the TV
adb connect <ip>:<connect-port>   # if it doesn't
```

The two ports differ. The connect port is on the main Wireless debugging screen, not the pairing dialog, and it can change when debugging restarts, so ask for it rather than assuming 5555. Pairing is needed once.

On an older TV without Wireless debugging, adb's route is a USB connection first: `adb tcpip 5555`, unplug, then `adb connect <ip>:5555`. Many TVs have no suitable USB port; whether a given model accepts `adb connect` without it is unverified.

## Build

Use the smallest thing that does the job: one Kotlin activity, a Gradle project, a debug APK. No server, account or store listing. `android create` (Android CLI) scaffolds a project, and `./gradlew assembleDebug` builds it; the APK is under `app/build/outputs/apk/`. The template is a phone app, so make it a TV app in the manifest:

```xml
<uses-feature android:name="android.software.leanback" android:required="true" />
<uses-feature android:name="android.hardware.touchscreen" android:required="false" />
<application android:banner="@drawable/banner" android:icon="@mipmap/ic_launcher" ...>
    <activity ...>
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LEANBACK_LAUNCHER" />
        </intent-filter>
```

- Without `LEANBACK_LAUNCHER` the app installs but doesn't appear on the TV's home screen.
- The banner is 320 x 180 px in `drawable-xhdpi`, with the app's name drawn into the image.
- Permissions such as `RECORD_AUDIO` or `CAMERA` imply hardware a TV lacks. Leave them out.
- Google recommends Compose for TV (`androidx.tv.material3`). Plain Android views also work with a remote and suit a very small app.

For videos the parent already has as files, bundling them in the app's `assets` and playing `asset:///` URIs with Media3 ExoPlayer needs no network or file picker. Playing YouTube or a streaming service inside a personal app is unverified: say so before agreeing to it.

## The screen is used from across the room, with a remote

- Every control is reachable with up, down, left, right and select. There is no touch or pointer.
- Something has focus as soon as each screen opens. Compose doesn't do this for you: call `requestFocus()` on a `FocusRequester`.
- The focused item is obvious at a glance: larger, outlined or a different color.
- The remote's Back button goes back and then exits. No on-screen back button.
- Design at 960 x 540 dp. Keep text and controls 48dp from the sides and 27dp from the top and bottom, because TVs can crop the edges. Backgrounds still fill the screen.
- Use large type and few items per row.

A kids app can't lock the child in: Home still leaves it. Tell the parent.

## Install, check, remove

```bash
adb -s <serial> install -r app-debug.apk
adb -s <serial> uninstall <package>
```

Then check the screen yourself (`adb -s <serial> shell screencap /sdcard/s.png`, then `adb -s <serial> pull /sdcard/s.png`), and ask the user to find the app on the home screen and drive it with the real remote. Until they do, say the remote navigation is untested.

Finish by giving the user the app's package name, the uninstall command, and a reminder that they can turn Wireless debugging off.
