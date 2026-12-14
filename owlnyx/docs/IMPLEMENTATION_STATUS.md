# Implementation status

## Completed

- Authentication, including returning to the private page that was asked for after signing in, with session restore, password strength and visibility, Caps Lock warning, and a notice when the
  backend isn't running. Sign-in attempts are rate limited.
- Account settings: change name and password (other devices are signed out), signed-in devices with sign-out, delete
  account.
- Live camera view with a hand-tracking overlay drawn from landmarks, a hold-to-confirm ring, live frame rate and
  detector time, and a setting to hide the camera picture while still showing the tracked hand.
- A demo camera that plays real landmarks through the recognizer, for use without a webcam or model.
- Gesture list with drawings, built-in gesture switches, rename and delete, search and filters, and a live highlight.
- Gesture recording in three steps: countdown, recording with frame thinning and a steadiness check, then a live test.
- Mapping editor for every action type, with shortcut recording, validation by the backend, and a download in the
  desktop app's `settings.json` format.
- Recognition session and gesture history with automatic retention, a Performance page with charts and table views,
  and live charts while the camera runs.
- Profiles: switcher in the top bar, create, rename, duplicate, import, export, delete.
- Command menu (`Ctrl+K`), toasts, light and dark themes kept in step everywhere, skip link and keyboard access.
- About page with how recognition works, versions, privacy and shortcuts.

## Fixed

- A new camera owner could briefly see the previous owner's last hand event.
- WebSocket subscribers piled up while recognition was stopped; disconnects are now noticed straight away.
- Ready-made poses (thumbs up and down) used a 5-frame hold instead of their configured 8.
- Status could show "running" after a stop requested while the camera was still opening.
- Recognized gestures could be dropped behind a burst of frames on a slow client.
- Custom gestures and poses showed raw ids such as `custom:3f2a…` instead of their names.
- The web app loaded its font from Google, a request off the computer.
- The theme toggle kept separate state per component.
- The camera picture trailed the tracking overlay during fast movement (preview raised to 20 pictures a second).
- `npm audit` advisories, one critical: React Router 7, Vite 8 and Vitest 5 now report none.

## Validation

- Python: 468 tests pass. Three more, in `test_misc.py`, need an X display for pynput and fail on a headless machine.
- Ruff: passes. Frontend: typecheck, 38 tests and the production build pass.
- End to end in Chrome against the real backend with the demo camera: sign-up, live view, recorded gestures in the
  feed, mapping editor, recording, command menu, Performance, Settings, dark theme and a phone-sized window, with no
  requests off the computer.
- An existing version 1 database upgrades in place, and its sign-ins stay valid.
