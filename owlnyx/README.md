# Owlnyx frontend

The web companion to Hand Gesture Control. It connects to the authenticated FastAPI backend in `../backend`. Python
owns camera capture, MediaPipe detection, landmark filtering and gesture recognition; the browser receives status,
landmarks and recognized gestures only, and never opens a camera of its own.

## Run locally

1. Install the Python dependencies and download the MediaPipe model using the repository [setup guide](../README.md#setup).
   With no webcam or model, the **Use demo camera** button still lets you try everything.
2. Start the backend from the repository root:

   ```powershell
   .venv\Scripts\python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
   ```

3. In this directory, install and run the frontend:

   ```powershell
   npm install
   npm run dev
   ```

4. Open the Vite address (normally `http://localhost:5173`) and create an account.

`VITE_API_BASE_URL` in `.env` overrides the API address (copy `.env.example`); otherwise the frontend uses its own
hostname on port 8000. Backend settings, such as `OWLNYX_DATABASE_PATH` and `OWLNYX_CORS_ORIGINS`, are listed in the
[root README](../README.md#configuration).

## Commands

```sh
npm run dev        # development server with hot reload
npm run typecheck  # TypeScript, no output
npm test           # Vitest and Testing Library
npm run build      # production build in dist/
npm run preview    # serve dist/ on port 4173
```

## Pages

Home (live camera with the hand-tracking overlay, live readout, session metrics, recent gestures), Gestures, Record a
gesture, Mappings (with the download for the desktop app), Performance (charts and session history), Settings
(profiles, recognition, account, devices, data and privacy) and About. `Ctrl+K` opens the command menu.

See [docs/CONTINUATION.md](docs/CONTINUATION.md) for how the code is organised.
