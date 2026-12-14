# Continuation guide

Owlnyx is a React 18, Vite and TypeScript frontend for the repository's authenticated FastAPI backend. See
[the implementation status](./IMPLEMENTATION_STATUS.md) and the root [web app guide](../../README.md#the-owlnyx-web-app).

## Rules that protect users

- **Camera ownership and recognition stay in Python.** Do not add browser camera capture or client-side MediaPipe.
- **Nothing leaves the computer.** No fonts, scripts, analytics or images from the internet. The typeface is bundled
  with `@fontsource/ibm-plex-sans`.
- **The browser never runs actions.** Mappings are data; the desktop app runs them, checking a permission for each.
- **Typed text stays private.** Never show a `type_text` mapping's text outside its editor.

## Frontend architecture

- `src/services/api.ts`: the REST client. Sends cookies, turns errors (including FastAPI field errors and an
  unreachable backend) into `ApiError` with a readable message, and downloads exports.
- `src/context/AuthContext.tsx`: restores the user from `/api/auth/me`; sign in, register, sign out, `updateUser`.
- `src/context/RecognitionContext.tsx`: the WebSocket. Applies pushed `status` messages, keeps recent `gesture`
  messages and about two minutes of metrics, and polls status as a fallback. Per-frame `recognition` events go to
  `src/lib/liveFrames.ts`, outside React state: `useLiveEvent()` re-renders only the component that calls it, and
  `frames.onFrame()` sees every frame (the recorder needs that).
- `src/context/ProfileContext.tsx`: profiles, the active profile, its gestures and mappings, and `gestureName()`.
  Pages work on the active profile; the top bar switches it.
- `src/context/ToastContext.tsx`: success and error notices.
- `src/components/live/LiveViewport.tsx`: the camera picture with the tracking overlay drawn by
  `src/services/vision/hudRenderer.ts` on a canvas, from landmarks rather than the picture.
- `src/components/gestures/HandGlyph.tsx`: a small SVG of a pose from its 21-point outline.
- `src/components/layout/CommandPalette.tsx`: the `Ctrl+K` menu.
- `src/components/charts/ChartKit.tsx`: chart colours from the theme tokens, the tooltip, and the chart/table switch.
- `src/styles/tokens.css`: the light and dark palette. `--c-series` is the chart colour; it was checked with the
  dataviz palette validator in both themes, because the accent is too grey to read as data.

## Backend architecture

- `backend/app.py` builds the app; `backend/context.py` holds shared state (`AppContext`) and the WebSocket hub.
- `backend/routes/`: `auth.py`, `recognition.py` (including the WebSocket), `profiles.py` and `history.py`.
- `backend/recognition.py` runs the single camera worker. It reports through `RecognitionHooks`, which `app.py` wires
  to `HistoryStore` and the hub; a failing hook is logged and never stops recognition.
- `backend/demo.py` is the demo camera. `scripts/make_demo_poses.py` regenerates its poses from the test fixture.

## Run and validate

```sh
# repository root
python -m pytest
python -m ruff check .

# owlnyx/
npm run typecheck
npm test
npm run build
```

## Ideas for later

- Gesture sequences (several steps per mapping) in the editor, matching the desktop app's step lists.
- A per-gesture accuracy view, if the backend starts recording near-misses as well as confirmed gestures.
- Importing a desktop `settings.json` as a web profile.
