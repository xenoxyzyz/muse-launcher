# Muse Launcher for Linux

The Linux desktop companion manages Muse accounts and opens each one in its own Chromium profile. This keeps cookies and site storage separate while retaining the desktop browser’s normal capabilities.

## Features

- Separate Chromium profile and saved login session for every account.
- Per-account custom home URL; blank opens `https://muse.ai/`.
- Per-account IANA time zone, such as `Asia/Kolkata` or `Europe/London`.
- Per-account HTTP, HTTPS, or SOCKS5 proxy.
- Account name, text avatar, and tags.
- Import/export of account metadata using the Android backup JSON format. Backups do not contain browser profiles, cookies, or proxy passwords; imported proxy credentials are stripped.

The Linux app is a separate desktop frontend. It does not run the Android APK or include Android-only features such as pinned phone shortcuts, merged workgroups, or the in-app updater.

## Requirements

- Linux desktop with Tkinter and Python 3.9 or newer.
- Chromium, Google Chrome, Brave, or another Chromium-based browser.
- X11 or Wayland desktop session.

On Debian/Ubuntu, install Tkinter if needed with `sudo apt install python3-tk`, then install Chromium using your distribution’s package manager.

## Install and run

From the repository root:

```bash
./linux/install.sh
```

This installs a desktop-menu entry and copies the launcher to `~/.local/lib/muse-launcher`. To run directly from the checkout instead:

```bash
python3 linux/muse_launcher.py
```

If the browser is not found automatically, set `MUSE_LAUNCHER_BROWSER` to its executable path before launching the app.

## Account data and time zone

Account metadata is stored in `$XDG_DATA_HOME/muse-launcher/accounts.json`, or `~/.local/share/muse-launcher/accounts.json` when `XDG_DATA_HOME` is unset. Chromium profiles live under the same directory in `profiles/<account-id>`. The launcher creates these paths with user-only permissions and starts Chromium with a restrictive umask.

The browser’s time-zone setting is applied per launch. Close that account’s Chromium window and reopen it after changing the time zone. An empty time-zone field follows the computer’s setting. Account login sessions are local and are not transferred by JSON backup.

Proxy addresses with embedded usernames or passwords are rejected: Chromium command-line proxy settings can expose those values to local process inspection. Use a proxy that does not require URL-embedded authentication for the Linux edition.

## Tests

From the repository root:

```bash
PYTHONPATH=linux python3 -m unittest discover -s linux/tests -v
python3 -m py_compile linux/muse_launcher.py linux/muse_launcher_core.py
```
