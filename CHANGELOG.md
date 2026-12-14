# Changelog

Notable changes are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and version numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- The pinned camera. While the app is running and minimized or in the tray, a small always-on-top window shows your
  hand, the gesture it can see, and where your finger lands on the screen. Clicks pass through it. Settings can move it
  to another corner or turn it off.
- Owlnyx web app: a live camera view with the tracked hand drawn over it and a hold-to-confirm ring, recognized
  gestures as they happen, and live frame rate and detector time.
- A demo camera in the web app, which plays back real hand landmarks so it can be tried without a webcam.
- Recognition history: past sessions and recognized gestures, kept for 90 days, with a Performance page of charts.
- Recording a gesture in the web app now has a countdown, a steadiness check, a preview, and a live test afterwards.
- A mapping editor for every kind of action, with shortcut recording, and a download of a profile as the desktop app's
  `settings.json`, recorded gestures included.
- Built-in gestures can be turned on and off in the web app, and every gesture shows a drawing of its pose.
- Profiles can be duplicated, exported and imported, and switched from the top bar.
- Account settings: change name and password, see and sign out other devices, clear history, delete the account.
- A command menu (`Ctrl+K`), notifications, and a setting to hide the camera picture while still showing the hand.
- After signing in, the web app returns you to the private page you originally asked for instead of always the dashboard. Only paths inside the app are accepted.
- Tests that every private API route refuses a signed-out request, and that one user cannot read or change another user's profiles, gestures, mappings, settings or performance history.

### Changed

- The web backend's settings use the `OWLNYX_` prefix. The earlier `OWNLYNX_` spelling still works.
- WebSocket messages now have a `type`: `status`, `recognition`, `gesture` or `ping`. With no hand in view, frames are
  reported twice a second instead of every frame.
- Mappings are checked before they are stored, using the desktop app's names for keys and built-in actions.
- The web app bundles its typeface instead of loading it from Google, so it makes no requests off the computer.
- React Router 7, Vite 8 and Vitest 5, which clear every `npm audit` advisory.

### Fixed

- In the web backend, a new camera owner could briefly see the previous owner's last hand.
- WebSocket connections piled up while recognition was stopped.
- Thumbs up and thumbs down in the web backend confirmed after 5 frames instead of their configured 8.
- Sign-in had no limit on attempts. After 8 wrong passwords for an email in 15 minutes, sign-in now waits.
- Your own gestures showed an internal id instead of their name in the web app.
- On macOS and Linux, the default app gesture read "Open Finder.app" or the name of your home folder. It now reads
  "Open Finder" or "Open Home folder".

## [1.0.0] - 2026-10-31

First public release.

### Added

- Desktop app with Home, Gestures, Apps, Permissions and Settings pages, and a system tray icon.
- Built-in gestures for the air mouse, click, drag, double click, media, volume, virtual desktops, and opening apps
  and websites.
- Your own gestures, from a list of poses or recorded with your camera, which can run several steps in a row.
- Per-app rules, a permission for each kind of action, and a Practice mode where nothing really happens.
- Windows `HandGestureControl.exe`, built by `scripts/build_exe.py`, with a self-test of the built app.
- The version number in Settings, and `main.py --version`.
- MIT license, contribution guidelines, security policy, and automated tests and release builds.

### Fixed

- Text typed by a gesture no longer appears in the activity feed or `user_data/app.log`, as it may be private.
- A gesture with one invalid step, such as an unknown key in a hand-edited settings file, no longer stops gesture
  control. It is reported as blocked instead.
- A damaged `calibration.json` no longer stops the app from starting gesture control. It is ignored with a warning.
