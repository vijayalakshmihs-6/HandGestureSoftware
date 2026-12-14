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

### The pinned camera

While the app is running and you minimize it, or close it to the tray, the camera stays on screen in a small window
in the bottom right corner. It goes away when you open the app again or press Stop.

| What you see | What it tells you |
| --- | --- |
| **Your hand, with its joints drawn on it** | The camera can see your hand. If the lines are missing, it can't |
| **The rectangle** | The part of the picture that covers your whole screen. Its edges are the edges of your screen |
| **The ring on your index fingertip** | Teal inside the rectangle. Amber outside it, where the cursor can't go any further. A solid red dot means the mouse button is held down |
| **The name below the picture** | The gesture the app has settled on, what it's doing now (such as moving the mouse or changing the volume), and what a gesture just did. It also says when the app is paused or in Practice mode |
| **The small screen, on the right** | Where your finger lands on your screen. A solid dot is the real cursor, while you're pointing. An outline is where the cursor would go if you started pointing |

It stays on top of other windows, but it never takes the keyboard or the mouse: clicks go straight through it to
whatever is underneath, so the air mouse still works there. To uncover that part of the screen, or to move or turn off
the window, use **Settings**: **Pin the camera to a corner when minimized** and **Which corner**. Turning off
**Show the camera picture** turns this off too.

The window shows your camera picture, so **it also appears in screenshots and screen shares.** Nothing is saved or
sent anywhere. Turn it off in Settings before sharing your screen if you'd rather not show it. On more than one
monitor, it stays on the main one, which is also the one the air mouse moves on.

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

Press **Change** next to **Open an app** or **Open a website** to choose what opens. To have several, add
more gestures from the list further down the page. Thumbs up and thumbs down only work when you're not
pointing, so open your palm first. Allow about a second after stopping before the next gesture counts.

To avoid touching anything at startup, allow **Start with Windows** on the Permissions page, and turn on
**Start automatically when the app opens** in Settings. The camera then comes on when you sign in.

**You'll still need the keyboard or mouse for** typing, right-clicking and scrolling, as there are no
gestures for these yet. A gesture can type a fixed piece of text, or press a shortcut such as `ctrl+c`.

### Adding your own gesture

Press **+ Add a gesture** on the Gestures page, or **Add** next to a pose in the list. It takes three steps:

1. **Choose a hand pose.** Pick one from the list. These work straight away, with no recording.
2. **Choose what it does.** Play music, open a website, open an app, type some text, and more.
3. **Name it and try it.** Show the pose to your camera, and the app tells you if it recognises it.

| Pose from the list | How to do it |
| --- | --- |
| Rock sign | Raise your index and little fingers |
| Three fingers | Raise your index, middle and ring fingers |
| Call me | Stick out your thumb and little finger |
| Little finger | Raise only your little finger, thumb tucked |

Thumbs up and thumbs down are also on the list, but **Open an app** and **Open a website** use them. To use
one of these for something else, press **Change** next to that gesture.

Want a different hand shape? Choose **Record my own pose** and hold it in front of the camera for 3 seconds.
Keep your whole hand in view, use the hand you'll normally use, and pick a shape that looks clearly different
from your other gestures. The app tells you if a recording didn't work, or if the pose is already in use.

**If a gesture fires by accident,** make it hold longer under **More options**, or choose another pose.
**If it isn't recognised,** try better light, and show your whole hand.

### Doing several things in a row

When choosing what a gesture does, press **Do several things in a row** to build a list of steps. For example:
open your browser, wait 2 seconds, then press `ctrl+t`.

| Step | Example | Needs permission |
| --- | --- | --- |
| Built-in action | Play / pause, next desktop, screenshot | Keyboard shortcuts |
| Press shortcut | `ctrl+shift+s` | Keyboard shortcuts |
| Open app | Any installed app | Open apps |
| Open website | `https://calendar.google.com` | Open websites |
| Type text | `On my way!` | Type text |
| Mouse action | Left, right, middle or double click | Mouse control |
| Scroll | Up or down at a chosen speed | Mouse control |
| Set volume | A whole percentage from 0 to 100 | System volume |
| Wait | `500 ms` | None |

If a permission is missing, the app asks when you save. A gesture that's still missing one shows a note in
amber, and doesn't run at all rather than running only half of its steps.

### Personalized Actions

On the **Gestures** page, use **Personalized Actions** to create an action with a name, description and one
or more steps, then assign it to an enrolled gesture. Actions can open websites or installed apps, press
shortcuts, click or scroll, and combine supported steps into a sequence. You can edit, enable or disable,
and delete actions there. Each enrolled gesture can have one personalized action; when enabled, it runs
instead of that gesture's existing steps. Actions are saved with this desktop app's local profile in
`user_data\settings.json`; they are separate from web-app mappings.

Choose **Light**, **Dark** or **System Default** under **Settings** > **Application appearance**. The choice
is saved locally, and **System Default** follows the operating system's appearance preference where supported.

### Apps

You don't need this page for gestures to work. Add an app here to:

- **Switch gestures off in it,** for example while playing a game, or make gestures work only in the apps you list.
- **Make gestures do something different in it** with **Change gestures here**. For example, swipe right can press
  the right arrow in PowerPoint and still skip tracks everywhere else. This follows whichever app you're using.

This app's own window always responds, so you can test gestures from it. Detecting the front app works on
Windows only.

### Permissions

Six are on by default, because the ready-to-use gestures need them: Camera, Keyboard shortcuts, Mouse control,
System volume, Open apps and Open websites. **Type text** and **Start with Windows** start off, and the app asks
when a gesture you're saving needs one. Updating the app doesn't change permissions you've already set, so if you
turned one off, the gesture that needs it shows a note in amber. A separate Windows setting can also block the
camera, so the page shows its status and links to it.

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

### What it does

| Page | What it's for |
| --- | --- |
| **Home** | The live camera with the tracked hand drawn over it, the gesture being held and how close it is to confirmed, frame rate and detector time, and recognized gestures as they happen |
| **Gestures** | Every gesture with a drawing of the pose. Turn built-ins on and off, rename or delete your own. A gesture lights up while the camera sees it |
| **Record a gesture** | Name it, a 3-second countdown, hold the pose while about 40 frames are recorded, check it, then try it straight away |
| **Mappings** | What each gesture should do: a built-in action, a shortcut (type it or press it), an app, a website or some text. **Download for desktop app** turns the profile into a `settings.json` |
| **Performance** | Gestures per day, the most used ones, time of day, live frame rate and detector time, and a table of past sessions |
| **Settings** | Profiles (create, rename, duplicate, import, export, delete), recognition preferences, your account and password, signed-in devices, clearing history, deleting the account |
| **About** | How recognition works, versions, the privacy commitments and keyboard shortcuts |

Press `Ctrl+K` (`⌘K` on a Mac) anywhere for the command menu: go to a page, start or stop the camera, switch
profile, change the theme or sign out. Switch the active profile from the top bar.

**Using a profile in the desktop app:** on the Mappings page, press **Download for desktop app**. Quit the desktop
app, then replace `user_data\settings.json` with the downloaded file. Your recorded gestures come with it. Permissions
stay at the desktop defaults, so a gesture that types text asks for the **Type text** permission there first.

### Accounts and sign-in

The web app needs an account, and every account is private to its owner.

- **Create an account** at `/signup` with your name, email, a password of 12 to 128 characters, and the password
  again. The page shows how strong the password is. Emails are not case sensitive, and an email that is already
  registered is refused with a message saying so.
- **Sign in** at `/login`. A wrong email and a wrong password give the same message, so the page never reveals which
  emails have accounts. After 8 wrong passwords for an email in 15 minutes, sign-in waits.
- **Private pages.** Home, Gestures, Record a gesture, Mappings, Performance, Settings and About all need a sign-in.
  Opening one while signed out takes you to the login page, and signing in brings you back to the page you asked for.
  If your session ends, for example because you signed out on another device, you are sent back to the login page.
- **Your data stays yours.** Profiles, gestures, mappings, settings and performance history belong to the account that
  made them. Another account asking for them gets "not found", and every API route except `/api/health`, register,
  login and logout refuses a signed-out request.
- **Where it is stored.** Accounts are rows in the SQLite database at `OWLNYX_DATABASE_PATH`, never in the browser's
  local storage. The browser holds only an HttpOnly session cookie. Passwords are stored as a random salt and a
  PBKDF2-SHA256 hash with 600,000 rounds, from Python's standard library, and never as text. Sessions last 30 days.

To try it, start the backend and the frontend as above, open `http://localhost:5173`, and choose **Create an account**.
To check it, run the tests:

```bash
python -m pytest                       # the three tests in test_misc.py need a display on a headless machine
python -m ruff check .
cd owlnyx && npm run typecheck && npm test
```

### Privacy and security

- Camera frames are never saved. The browser receives the gesture and the 21 landmark points; recordings are stored
  as numbers describing the hand's shape.
- The web app makes no requests off the computer: its typeface is bundled, and it loads nothing from the internet.
- Desktop password recovery runs locally from the project folder and uses no email service.
- Desktop session tokens are kept in the operating-system credential store and remain valid for up to 30 days, or
  until the user signs out or the session is revoked.
- History keeps which gestures were recognized, when, and timing figures for each session, for 90 days by default
  (`OWLNYX_HISTORY_DAYS`). **Settings > Data and privacy** clears it. Text a gesture would type is never shown.
- Passwords are PBKDF2-hashed with 600,000 rounds. Sessions are revocable HttpOnly cookies whose tokens are stored
  hashed. After 8 wrong passwords for an email in 15 minutes, or 30 from one address, sign-in waits.
- Changing your password signs out your other devices. Requests from origins outside the allowlist are refused.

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

Interactive docs are at `http://127.0.0.1:8000/docs`. Everything except health, registration and sign-in needs the
session cookie, and profile, gesture and history lookups are scoped to the signed-in user: another user's ids return
`404`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Status, version, whether the hand model is installed |
| `POST` | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | Create an account, sign in, sign out |
| `POST` | `/api/desktop/auth/register` | Desktop account registration with the desktop password policy |
| `GET`, `PATCH`, `DELETE` | `/api/auth/me` | The signed-in user; change the name; delete the account (needs `{ "password" }`) |
| `POST` | `/api/auth/password` | Change the password with `{ "current_password", "new_password" }`; signs out other devices |
| `GET` | `/api/auth/sessions` | Signed-in devices |
| `DELETE`, `POST` | `/api/auth/sessions/{id}`, `/api/auth/sessions/revoke-others` | Sign out one device, or all others |
| `GET` | `/api/camera/status`, `/api/camera/stream` | Camera state; MJPEG preview for the camera owner |
| `GET` | `/api/recognition/status` | State, active profile, latest event, live `metrics` (fps, detector time, hand rate) |
| `POST` | `/api/recognition/start`, `/api/recognition/stop` | Start with an optional `{ "source": "camera" \| "demo" }`, or stop |
| `GET` | `/api/recognition/sessions` | Past sessions with length, gestures, frame rate and detector time |
| `GET`, `DELETE` | `/api/activity` | Recognized gestures, newest first (`limit`, `before`); clear history |
| `GET` | `/api/stats/summary` | Totals, per day, most used and by hour (`days`, `utc_offset_minutes`) |
| `GET` | `/api/actions` | Action types and built-in actions a mapping can use |
| `GET` | `/api/gestures` | Gestures of the active profile |
| `GET`, `POST` | `/api/profiles` | List profiles, or create one with `{ "name" }` |
| `POST` | `/api/profiles/import` | Create a profile from an export, `{ "data", "name"? }` |
| `GET`, `PATCH`, `DELETE` | `/api/profiles/{id}` | Read, rename or delete a profile |
| `POST` | `/api/profiles/{id}/activate`, `/api/profiles/{id}/duplicate` | Make active; copy with its gestures and mappings |
| `GET` | `/api/profiles/{id}/export`, `/api/profiles/{id}/export/desktop` | Download the profile, or a desktop `settings.json` |
| `GET`, `PATCH` | `/api/profiles/{id}/settings` | Swipe distance, camera picture, practice mode |
| `GET` | `/api/profiles/{id}/gestures` | Built-in and custom gestures, with descriptions and outlines |
| `POST` | `/api/profiles/{id}/gestures/enroll` | Record a gesture from 20 to 300 landmark samples |
| `PATCH`, `DELETE` | `/api/profiles/{id}/gestures/{gesture_id}` | Turn on or off, rename or delete. Built-ins can only be turned on or off |
| `GET`, `PUT`, `DELETE` | `/api/profiles/{id}/mappings[/{gesture_id}]` | Read, save or remove what a gesture should do |
| WebSocket | `/api/ws/recognition` | Live messages for the camera owner, below |

Mappings are checked before they are stored: shortcuts must use known keys and are written as `ctrl+shift+s`,
websites must start with `http://` or `https://`, and built-in actions must be ones the desktop app has.

**WebSocket messages** each have a `type`:

- `status`: sent on connecting and whenever recognition starts, stops or fails, then once a second while running,
  with `recognition` and `camera` objects as in the status endpoints.
- `recognition`: one per processed frame while a hand is visible, and occasionally while none is. It has `sequence`,
  `gesture_label` (null until a gesture is confirmed), `candidate_label` and `hold_progress` (the pose being held and
  how close it is to confirmed, 0 to 1), `detected`, an ISO-8601 UTC `timestamp`, and with a hand `landmarks`,
  `handedness` and `confidence`. `landmarks.image` and `landmarks.world` hold 21 `[x, y, z]` points, plus `aspect`.
  `confidence` is MediaPipe's handedness score; the classifier has no gesture confidence.
- `gesture`: a gesture was recognized and saved to history: `id`, `gesture_id`, `name`, `kind`, `timestamp`,
  `handedness`, `confidence` and `session_id`.
- `ping`: sent when nothing else has been for 20 seconds. A session signed out elsewhere closes the socket with code
  `4401`.

To enroll a gesture yourself, send at least 20 samples, each with `image` and `world` arrays of 21 finite `[x, y, z]`
points and a positive `aspect`, as found in `landmarks` of `recognition` messages. Unsteady recordings, and poses
that clash with an enabled built-in or another of your gestures, are refused with `422` and a reason.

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

Measured on the development machine, a 4-core Windows 11 laptop with no dedicated GPU:

| Measurement | Result |
| --- | --- |
| Detector time per frame, typical | 11 to 20 ms, enough for 50 to 90 FPS |
| Detector time per frame, 95th percentile | About 30 ms |
| Raw webcam rate, with no app code running | 25 to 30 FPS, varying between runs |
| App rate | Keeps up with the camera; 30 FPS at best |

In practice **the webcam sets the frame rate, not the software**. Most laptop webcams are capped at
30 FPS and slow down in dim light as exposure gets longer, so good lighting is the easiest way to
gain speed. Raising the resolution can hurt badly: on this camera, 1280x720 gives only 10 FPS. The
default of 640x480 is deliberate, as the model rescales its input anyway.

On slower hardware, `--every-n 2` halves the detector's workload. `--scale 0.5` saves little, since
it only shortens frame preparation.

## Troubleshooting

- **Black window or "Could not open camera":** check the permissions above and close other apps that
  use the camera. Try another camera number in Settings if you have more than one.
- **Nothing happens when you open the app:** it may already be running in the tray. Opening it again should
  bring the window back. If something goes wrong, details are in `user_data\app.log`.
- **The .exe says "Failed to load Python DLL":** the `_internal` folder is missing or isn't beside the .exe. Run
  `scripts\build_exe.py` again.
- **"Hand model not found":** the `models` folder has to be beside the .exe. Run `scripts\download_model.py` once while online.
- **The build stops with `PermissionError`:** the app is probably still running, so the old .exe can't be replaced.
  Quit it from the tray and build again.
- **Your custom gesture doesn't fire:** check that its row on the Gestures page doesn't show a missing permission,
  and use the hand you recorded with. Re-record it in the lighting and position you normally use.
- **"Blocked: ... is not connected" under What just happened:** you've chosen to make gestures work only in the
  apps you list. Add that app, or change the choice on the Apps page.
- **Double click happens by accident, or not at all:** keep your middle finger clearly curled while pointing, and
  straight when you raise it. Hold it up for a moment, as a quick flick is ignored on purpose.
- **Clicks miss or don't register:** try **Fit to my hand** under Settings.
- **Thumbs up or down does nothing:** open your palm first if you're pointing, and hold your thumb straight up or
  down. Sideways doesn't count.
- **The pinned camera doesn't appear when you minimize:** it only shows while the app is running, so press Start. In
  Settings, check that **Show the camera picture** and **Pin the camera to a corner when minimized** are both on.
- **The pinned camera covers something you need:** choose another corner in Settings. Clicks go through it, so you can
  still use what's underneath.
- **You can't click or drag the pinned camera:** this is on purpose, so that it never gets in the way of the air mouse.
  Open the app from the tray icon to make it go away.
- **Low FPS:** add light. The FPS display reports what the camera actually delivers.
- **Gestures do nothing inside one particular app:** Windows blocks simulated input to apps running as
  administrator, unless this app is also run as administrator. Task Manager is a common example.
- **Desktop switching does nothing:** create a second virtual desktop first. On Windows, you can't go
  past the first or last desktop. On macOS, enable the Mission Control shortcuts under Keyboard settings.
- **Media keys do nothing:** a media app has to be open. Browsers usually respond to these keys too.
- **Volume won't go any lower or higher while pinching:** run `--calibrate`. If your spread falls short
  of the configured maximum, high levels can't be reached.
- **Hand not detected:** keep your whole hand in view, about 30 to 80 cm from the camera. Strong
  backlight, such as a window behind you, makes tracking worse.

## Architecture

```text
HandGestureSoftware/
├── HandGestureControl.exe   The built app (made by build_exe.py)
├── Hand Gesture Control.lnk Shortcut to the .exe (made by build_exe.py)
├── _internal/               The .exe's Python and libraries (made by build_exe.py)
├── build/                   Temporary build files (made by build_exe.py)
├── app.pyw                  Desktop app entry point
├── main.py                  Command line entry point
├── backend/                 Shared Owlnyx API for the web companion and desktop sign-in
│   ├── app.py               Creates the app, wires the stores, the recognition worker and the routes
│   ├── routes/              API routes: web accounts, desktop registration, recognition, profiles and history
│   ├── recognition.py       The camera and recognition worker, with live metrics and recognized gestures
│   ├── catalog.py           Names, descriptions and outlines of the gestures the web app shows
│   ├── mappings.py          Checks mappings, and turns them into desktop steps
│   ├── profiles.py          Profiles, recorded gestures and mappings in SQLite, with export and import
│   ├── history.py           Recognition sessions, recognized gestures and statistics
│   ├── auth.py              Accounts, password hashing and revocable sessions
│   ├── ratelimit.py         Limits on sign-in attempts
│   ├── demo.py              The demo camera, which plays back real landmarks
│   └── data/                Poses for the demo camera and gesture drawings
├── owlnyx/                  Owlnyx web frontend: React, Vite and TypeScript
├── config.py                Low-level tuning values
├── requirements.txt         Pinned runtime dependencies
├── requirements-dev.txt     Adds pytest, Ruff, HTTPX, Pillow and PyInstaller
├── ruff.toml                Code style checks
├── CHANGELOG.md             What changed in each version
├── CONTRIBUTING.md          How to help, and the project's rules
├── THIRD_PARTY_NOTICES.md   The licenses of what this app uses
├── .github/                 Automated tests and releases, issue and pull request forms
├── docs/images/             Pictures for this README
├── assets/                  App icon
├── models/
│   └── hand_landmarker.task MediaPipe model (downloaded)
├── user_data/               Your settings, custom gestures and log (created by the app)
├── scripts/
│   ├── download_model.py    One-time model download, with hash check
│   ├── create_shortcut.py   Creates the Desktop icon
│   ├── build_exe.py         Builds the .exe and its shortcut, using HandGestureControl.spec
│   ├── make_icon.py         Regenerates the icon
│   └── make_demo_poses.py   Regenerates the demo camera's poses from the test data
├── gesture_control/
│   ├── engine.py            The processing loop, shared by the app and the command line
│   ├── capture.py           Capture: camera thread, FPS limit, preprocessing
│   ├── detection.py         Detection: MediaPipe wrapper, landmark smoothing
│   ├── filters.py           One-Euro filter
│   ├── recognizer.py        Recognizer: one frame of landmarks to one gesture label
│   ├── custom_gestures.py   Records and matches your own poses
│   ├── stability.py         Hold-to-confirm state machine, swipe detector
│   ├── actions.py           Action mapper: modes, cooldowns, volume and cursor logic
│   ├── router.py            What a gesture does now, given the front app and permissions
│   ├── steps.py             Step types, validation and running, with permission checks
│   ├── profile.py           Saved settings
│   ├── app_watch.py         Running apps and the front app
│   ├── os_control.py        Keys, mouse and volume per OS, plus the practice-mode stand-in
│   ├── shell_integration.py Desktop and startup shortcuts, Windows camera setting
│   ├── auth_client.py       Desktop account and session client
│   ├── session_store.py     OS credential-vault persistence for desktop sessions
│   ├── self_test.py         Checks that a built .exe can load everything it needs
│   ├── overlay.py           HUD drawn on the camera view
│   ├── calibrate.py         Pinch calibration
│   └── gui/                 The desktop app: window, pages, pinned camera, add-a-gesture wizard, demos
└── tests/                   Test suite, with landmark data from real hand photos
```

```text
Camera -> capture -> detection -> recognizer -> stability -> action mapper -> router -> steps -> OS
                                                                 |              |
                                                              overlay    profile, front app
Backend: Camera -> capture -> detection -> recognizer -> stability -> FastAPI -> WebSocket
                                             |                       |
                                  custom gesture matching      profile storage
```

The app's window runs on the main thread and the engine on its own. Settings reach a running engine as a
private copy, swapped in between frames, so changes apply immediately and can't be seen half-finished.

Some design choices that are not obvious from the brief:

- **Finger states combine two sources.** MediaPipe's 3D landmarks handle camera distance and hand rotation
  well, but on some views they report a straight finger as sharply bent. The 2D image can overrule them when
  it is decisive, since a camera can hide a bend but can't fake a long straight finger.
- **Swipes bypass hold-to-confirm.** A fast hand blurs and misses frames, so requiring consecutive open-palm
  frames would reject the very motion being detected. Swipes require a share of frames in a time window
  instead, and ignore the return stroke.
- **The cursor freezes during a click.** Pinching moves the fingertip, which would otherwise pull the cursor
  off its target. It stays frozen until it has moved far enough to count as a drag.
- **Double click is a raised finger, not two quick pinches.** Two pinches inside Windows' double click time are
  hard to do reliably on a 30 FPS camera. Raising the middle finger leaves the index fingertip in place, and the
  cursor is frozen from the first frame of it.
- **Your own gestures beat the built-in poses.** A thumbs-up gesture saved before thumbs up had a default use keeps
  working as before, and the default is switched off for it.
- **The pinned camera lets clicks through.** The cursor can reach any corner of the screen in air mouse mode, so a
  window that took clicks would catch them there. It also never takes focus, so the app in front keeps its own
  gesture rules.
- **pynput rather than pyautogui.** pyautogui adds a default delay after each call, which a 30 Hz cursor
  can't afford.
- **The .exe is a folder build, not a single file.** A single-file .exe would unpack hundreds of megabytes every
  time it opens, which is slow for an app that also starts with Windows.
- **The built app has a self-test.** The slow libraries only load when you press Start, so a bundle missing one
  would still open normally and only fail later, with no console to show why. The test also starts the embedded
  sign-in service without using the camera or pressing anything.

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
