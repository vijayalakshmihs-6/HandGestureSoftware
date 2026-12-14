# Hand Gesture Control

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10 to 3.14](https://img.shields.io/badge/python-3.10%20to%203.14-blue.svg)
![Tested on Windows 11](https://img.shields.io/badge/tested%20on-Windows%2011-blue.svg)
[![Contributions welcome](https://img.shields.io/badge/contributions-welcome-brightgreen.svg)](CONTRIBUTING.md)

![The Home page of Hand Gesture Control](docs/images/home.png)

Move the mouse, click, open apps and websites, and control media, volume and virtual desktops with
hand gestures, using an ordinary webcam. Everything runs locally: after a one-time model download, the
app makes no network connections of its own, and camera frames are never saved. The only exception is
a website gesture, which opens in your browser when you do it.

## Download

On Windows, download the zip from the [Releases page](../../releases), unzip it, and double-click
`HandGestureControl.exe`. It starts the local sign-in service itself, so you don't need to install Python or start
the backend separately. Keep everything in the unzipped folder together.

The builds aren't code-signed, so Windows may warn about them the first time. To run from source or on another
system instead, see [Setup](#setup).

## The desktop app

Open `HandGestureControl.exe`, or the **Hand Gesture Control** shortcut if you
[built it yourself](#building-the-exe-windows), then follow the welcome guide on the Home page. To add an icon to your
Desktop as well, use **Settings** in the app.

The desktop app asks you to sign in or create an account using the same Owlnyx account as the web app. It starts the
local account service automatically; you don't need to start the backend separately. The web frontend is not needed
for desktop sign-in. Desktop camera control and `user_data\settings.json` remain local;
desktop profiles and camera history are not automatically synchronized with web profiles and history. Desktop account
creation does not depend on email delivery. Passwords need at least 8 characters, one uppercase letter and one special
symbol. The profile button at the bottom of the sidebar shows account details, adds or switches accounts, and signs
out. Closing the app keeps the session in the operating-system credential store; **Log out** revokes it.
Reset an existing account's password locally from PowerShell in the project folder with
`.venv\Scripts\python.exe -m backend.reset_password you@example.com`. The command prompts for the new password without
echoing it and signs out all sessions. Run it as the same Windows user and with the same database configuration as
the backend; local access to that account's database is required.

1. Turn on **Practice mode**. You can try gestures without anything really happening.
2. Press **Start**, and hold your hand up where the camera can see it.
3. Open **Gestures** to watch how each one is done, and to add your own.

| Page | What it's for |
| --- | --- |
| **Home** | Start, Stop and Pause, the camera picture, the gesture it can see, and what just happened |
| **Gestures** | The full list of gestures, each with a picture and an animated demo. Turn them on or off, change what they do, add your own, and manage Personalized Actions |
| **Apps** | Optional. Switch gestures off in an app, or make them do something different there |
| **Permissions** | What the app is allowed to do. It asks when a gesture needs something new, so you rarely need this page |
| **Settings** | Starting automatically, the pinned camera, the swipe distance, fitting the pinch to your hand, the Desktop icon, and the Light / Dark / System theme |

Closing the window keeps the app in the system tray, by the clock, and it keeps running if you had
started it. Right-click the tray icon to stop or quit. `Ctrl+Alt+G` pauses and resumes from any window.

### Using your laptop without a mouse

These gestures are ready to use, at the top of the Gestures page:

| To do this | Do this |
| --- | --- |
| **Move the cursor** | Point with your index finger, other fingers curled, and hold. Then move your hand |
| **Click** | While pointing, pinch thumb to index and let go |
| **Drag** | While pointing, pinch, and keep pinching as you move your hand |
| **Double click** | While pointing, raise your middle finger too, and hold briefly |
| **Stop pointing** | Open your palm, make a fist, or lower your hand |
| **Open an app** | Thumbs up. Opens File Explorer until you choose another app |
| **Open a website** | Thumbs down. Opens Google until you choose another website |

Press **Change** next to **Open an app** or **Open a website** to choose what opens. Thumbs up and thumbs down
only work when you're not pointing, so open your palm first.

To avoid touching anything at startup, allow **Start with Windows** on the Permissions page, and turn on
**Start automatically when the app opens** in Settings. The camera then comes on when you sign in.

The app also supports shortcuts, text entry, scrolling, and action sequences.

On **Gestures**, add a built-in or recorded pose, choose an action, or build a sequence. The app requests
permissions when needed. **Personalized Actions** save reusable sequences to the local desktop profile.
The **Apps** page can disable gestures or change their actions for specific foreground apps (Windows only).
Settings include appearance and automatic startup. Turn off **Show the camera picture** before sharing your
screen if you don't want the camera view included.

## Gestures

| Gesture | How to do it | What it does |
| --- | --- | --- |
| **Pointer (air mouse)** | Point with the index finger, other fingers curled, and hold | Enters air mouse mode |
| **Click** | In air mouse mode, pinch thumb to index | Left click, or drag if you keep pinching and move |
| **Double click** | In air mouse mode, raise your middle finger too | Double click |
| **Open an app** | Fist with the thumb pointing up | Opens File Explorer |
| **Open a website** | Fist with the thumb pointing down | Opens `https://www.google.com` |
| **Fist** | Close all fingers with the thumb tucked | Play/pause |
| **Open palm swipe** | Move an open hand quickly sideways | Next/previous track |
| **Peace sign** | Raise index and middle fingers | Next virtual desktop; lean your hand left for the previous one |
| **Volume pinch** | Touch thumb to index with the other three fingers **up** (an "OK" sign) and hold | Enters volume mode |

These are the defaults. Change what they do on the **Gestures** page. Click and double click have a fixed job,
so they can only be turned on or off.

**In volume mode**, spreading or closing your thumb and index finger sets the volume. The level
does not change until your fingers reach the current level: an amber marker on the bar shows
where they are, and the bar turns teal once it has caught on. Then it follows you. To finish,
make a fist or take your hand out of view; the last moment of movement is undone, so the volume
stays where you set it.

**In air mouse mode**, your index fingertip moves the cursor. Pinching thumb to index presses the
left button and releasing lets go, so a quick pinch clicks and a pinch-and-move drags. Raising your
middle finger next to your index finger double clicks once; lower it before doing it again. To finish,
show an open palm or a fist, or take your hand out of view. The button is always released when
you leave the mode, when tracking is lost, when you pause and when you quit.

Modes are how one pose can mean two things. A pinch only clicks once you are in air mouse mode, and
changes the volume otherwise. A peace sign double clicks in air mouse mode, and switches desktop
otherwise. After leaving a mode, gestures are ignored for 0.8 s so that the pose you used to leave
doesn't fire its own action.

## Setup

Requires Python 3.10 to 3.14, on Windows, Apple Silicon macOS 14 or later, or Linux (X11). MediaPipe
1.2.0 has no build for Intel Macs. Developed and tested on Windows 11 with Python 3.14 only.

```powershell
# Windows
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\download_model.py
.venv\Scripts\python scripts\create_shortcut.py
```

`create_shortcut.py` makes a Desktop icon that runs the source code with `.venv`, so re-run it if you move
them. To use the .exe instead, build it as described below, and add the icon from **Settings** in the app.
PySide6 installs very deep paths: if pip reports a path that is too long, use a shorter project folder.

```bash
# macOS / Linux
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/download_model.py
```

`download_model.py` needs internet access once. It verifies the model against a pinned SHA-256
hash. The commands below use the Windows form; on macOS or Linux, use `.venv/bin/python`.

### Building the .exe (Windows)

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python scripts\build_exe.py
```

The model has to be downloaded first, as above. The build took about 90 seconds on the development machine, and
puts these in the project folder:

| Item | What it is |
| --- | --- |
| `HandGestureControl.exe` | The app. It has no console window |
| `_internal` | Its own copy of Python and the libraries, about 350 MB. It doesn't use `.venv` |
| **Hand Gesture Control** shortcut | Opens the .exe |

The build then runs `HandGestureControl.exe --self-test`, and stops with the details if that fails. This checks
the libraries and hand model, runs the detector on a blank image, and starts the embedded sign-in service, without
using the camera or pressing anything.

- **After changing the code,** rebuild: the .exe doesn't pick up changes by itself. Quit the app from the tray first.
- **Keep the .exe with its folders.** It needs `_internal`, and uses the `models`, `assets` and `user_data` folders
  beside it. Your settings are shared with `app.pyw`.
- **If you move the project folder,** the .exe still works, but the shortcut won't, as it stores the full path.
  Rebuild to recreate it. Any Desktop icon needs adding again in Settings, and **Start with Windows** turning off and on.
- **Icons made from `app.pyw` keep running `app.pyw`.** To switch a Desktop icon or **Start with Windows** to the
  .exe, set it again while running the .exe.

`build\` only holds temporary build files, and is safe to delete. Add `--package` to also make the zip that goes on
the Releases page, in `build\`. It leaves out your settings. Pushing a version tag makes one automatically: see
[CONTRIBUTING.md](CONTRIBUTING.md#making-a-release).

If you see two copies of OpenCV in an existing environment, run
`pip uninstall opencv-python opencv-contrib-python` and then reinstall the requirements. MediaPipe
needs `opencv-contrib-python`, and the two packages overwrite each other's files.

### Permissions

- **Windows:** Settings > Privacy & security > Camera. Turn on **Camera access** and **Let desktop
  apps access your camera**.
- **macOS:** System Settings > Privacy & Security. Allow your terminal app under both **Camera**
  and **Accessibility**. Accessibility is what lets it press keys and move the cursor. Restart
  the terminal afterwards.
- **Linux:** your user must be able to read `/dev/video0` (usually via the `video` group). Volume
  uses `pactl`. Key and mouse control needs an X11 session, as pynput cannot do this on Wayland.

## Running from the command line

The desktop app is the normal way to run this. There's also a command line version, which uses the
default gestures and ignores the app's saved settings. It runs from source, not from the .exe, so it needs
the `.venv` from Setup. `--dry-run` is its equivalent of Practice mode:

```powershell
.venv\Scripts\python main.py --dry-run --debug
.venv\Scripts\python main.py
```

| Control | Effect |
| --- | --- |
| `Q` or `Esc` (window focused) | Quit |
| `P` (window focused) | Pause or resume |
| `Ctrl+Alt+G` (from anywhere) | Pause or resume. Use this when another window has focus |

Options: `--camera N`, `--scale 0.5`, `--every-n 2`, `--max-fps N`, `--no-preview`, `--seconds N`,
`--fist-action`, `--swipe-action`, `--dry-run`, `--debug`, `--calibrate`.

## The Owlnyx web app

Owlnyx is a web companion to the desktop app. In your browser you can watch the camera with the tracked hand drawn
over it, record your own poses, turn gestures on and off, choose what each gesture should do, and see how often you
use them and how well recognition keeps up. A profile set up there can be downloaded and used by the desktop app.

It has two parts: a recognition-only FastAPI backend in `backend/`, and a React frontend in `owlnyx/`. The backend
reuses the desktop app's detection, smoothing, recognizer, hold-to-confirm, custom-pose and swipe code, but **not**
its action mapper or OS controller: recognized gestures never move the mouse, press keys, change the volume, launch
apps or open websites. Mappings are stored as data, and only the desktop app runs them.

### Running it

Install the runtime requirements and download the hand model as in [Setup](#setup), then start the backend from the
project folder:

```powershell
# Windows
.venv\Scripts\python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

```bash
# macOS / Linux
.venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the frontend and open the address it prints, normally `http://localhost:5173`:

```powershell
cd owlnyx
npm install
npm run dev
```

The backend owns the camera while recognition runs, so close the desktop app and any other camera user first.
**No webcam, or no model yet?** Press **Use demo camera**. It plays back real hand landmarks from the test data
through the same recognizer, so every page can be tried. Set `OWLNYX_DEMO_CAMERA=true` to make it the default.

The web app provides live recognition, pose recording, gesture mappings, profiles, and usage history. Use
**Download for desktop app** on the Mappings page to export a profile as `settings.json`; replace the desktop
app's `user_data\settings.json` with it while the desktop app is closed.

### Accounts and sign-in

The web app requires an account. Profiles, gestures, mappings, and history are private to each account and stored
in the SQLite database configured by `OWLNYX_DATABASE_PATH`. Passwords are PBKDF2-SHA256 hashed; the browser uses
an HttpOnly session cookie.

To try it, start the backend and the frontend as above, open `http://localhost:5173`, and choose **Create an account**.
To check it, run the tests:

```bash
python -m pytest                       # the three tests in test_misc.py need a display on a headless machine
python -m ruff check .
cd owlnyx && npm run typecheck && npm test
```

Camera frames are not saved. Recognition runs locally, and the web backend does not execute gesture mappings or
control the operating system. History retention defaults to 90 days and can be changed with `OWLNYX_HISTORY_DAYS`.

### Configuration

Variables use the `OWLNYX_` prefix. The older `OWNLYNX_` spelling still works.

| Variable | Default | What it does |
| --- | --- | --- |
| `OWLNYX_DATABASE_PATH` | `user_data/owlnyx.sqlite3` | Where accounts, profiles and history are stored. Older databases are upgraded in place |
| `OWLNYX_CORS_ORIGINS` | localhost on ports 3000, 4173 and 5173 | Comma-separated frontend origins allowed to call the API |
| `OWLNYX_COOKIE_SECURE` | `false` | `true` for HTTPS deployments |
| `OWLNYX_COOKIE_SAMESITE` | `lax` | `none` for cross-site HTTPS deployments, which also needs `OWLNYX_COOKIE_SECURE=true` |
| `OWLNYX_DEMO_CAMERA` | `false` | Start the demo camera when no source is chosen |
| `OWLNYX_HISTORY_DAYS` | `90` | How long recognized gestures and sessions are kept |
| `VITE_API_BASE_URL` (in `owlnyx/.env`) | the page's host, port 8000 | Where the frontend finds the API |

### API

Interactive API documentation is available at `http://127.0.0.1:8000/docs`. API routes require a session except
for health checks and authentication; user profile and history data is scoped to the signed-in account.

## Calibration

Press **Fit to my hand** under **Settings** (or run `main.py --calibrate`). This asks you to touch your thumb
and index finger for a few seconds, then spread them wide. It saves your range to `calibration.json`,
which sets when a pinch registers and what counts as 0% and 100% volume. It applies the next time you
press Start. Delete the file to return to the defaults.

Hold times, cooldowns and swipe distance are set in the app. Everything else is in [config.py](config.py).
Run `main.py --dry-run --debug` to see the values the recognizer is working with: joint angles, and the
state of each finger (`ext`, `cur` or `unc`).

| Problem | Setting in `config.py` |
| --- | --- |
| Cursor is jittery | Lower `FilterConfig.cursor_min_cutoff` |
| Cursor lags behind | Raise `FilterConfig.cursor_beta` |
| Screen edges are hard to reach | Shrink `PointerConfig.active_region` |
| A finger is stuck on `unc` or misread | `RecognizerConfig` angle thresholds |
| A fist isn't recognised | Raise `RecognizerConfig.fist_thumb_max_ratio` |

## Performance

The webcam usually limits the frame rate (often to 30 FPS); good lighting helps tracking. On slower
hardware, try `--every-n 2` to reduce detector work.

## Troubleshooting

- **Camera unavailable:** check OS camera permissions, close other camera apps, and try another camera in Settings.
- **Hand not detected:** keep your whole hand in view, improve lighting, and avoid bright backlight.
- **Gestures don't run:** check the gesture's permissions and the app-specific rules on the Apps page.
- **Clicks miss:** use **Fit to my hand** under Settings.
- **Model not found:** download it with `scripts\download_model.py`; packaged builds need the `models` folder beside them.
- **The .exe won't start:** ensure `_internal` is beside it and rebuild with `scripts\build_exe.py` if needed.
- **Nothing happens when reopening the app:** it may be in the system tray; check `user_data\app.log` for errors.

## Architecture

The desktop app and web backend share the camera and recognition pipeline. Confirmed gestures are mapped to
permission-checked actions only in the desktop app; the web backend records recognition data but does not control
the operating system.

## Tests

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

The recognizer tests use landmarks the real model produced from photos of each pose, both raw and mirrored.
Only the numbers are stored. The mapper tests run scripted sessions against a fake OS, and the GUI tests drive the
real windows without showing them, with a temporary profile, so nothing on your machine is touched.

These run from source, so they don't check the .exe. `scripts\build_exe.py` does that with its self-test.

The web backend's tests drive the API with a fake camera, and play the demo camera's real landmarks through the
recognizer on a fast clock, so a whole session takes about a second. The frontend has its own tests:

```powershell
cd owlnyx
npm test
npm run typecheck
```

## Contributing

Contributions are welcome, including testing on macOS and Linux, and reports of how gestures work with your camera.
See [CONTRIBUTING.md](CONTRIBUTING.md) to get started, and please follow the [Code of Conduct](CODE_OF_CONDUCT.md).
To report a security problem, see [SECURITY.md](SECURITY.md).

## License

Released under the [MIT License](LICENSE). The libraries and the model this app uses have their own licenses, listed
in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
