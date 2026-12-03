# wech DM

Desktop toolkit for managing multiple Telegram accounts on Windows, built with
Python and Qt 6.

> Portfolio project. No commercial deployment; built and tested locally.

## What it does

- Manages up to 15 independent Telegram accounts, each with its own Telethon
  session and phone/code/2FA sign-in.
- Consent-aware messaging campaigns: only recipients with `Opt-in` are
  contacted; `Opt-out` and `Blocked` are excluded by design.
- Handles Telegram `FloodWaitError` by pausing the task for the server-provided
  interval instead of retrying.
- asyncio task queue with priorities, retries and six states, driven by the Qt
  event loop through `qasync`.
- 19 screens: dashboard, accounts, chats, contacts, message studio, campaigns,
  audience, invites, task queue, analytics, activity log, notifications,
  workspace, themes, core diagnostics, privacy, vault, plugins, settings.
- Theme engine that generates the entire QSS stylesheet from design tokens,
  including a photo/video wallpaper layer with brightness, saturation,
  contrast, blur, opacity, scale and position controls.
- Secrets (API hashes, vault entries) encrypted with Windows DPAPI; user data
  lives in `%LOCALAPPDATA%\wech_dm`, not next to the executable.

## Stack

Python 3.13 · PySide6 (Qt 6) · Telethon · SQLAlchemy 2.0 · Alembic · SQLite ·
qasync · PyInstaller · pytest

## Layout

```text
main.py                 entry point (qasync event loop)
app/context.py          dependency container
core/                   paths, config, logging, DPAPI security, event bus
models/                 SQLAlchemy models
services/               database, accounts, telegram, chats, contacts,
                        templates, campaigns, invites, queue, analytics,
                        activity, notifications, themes, vault, plugins
modules/campaigns/      campaign runner (FloodWait-aware)
migrations/             Alembic environment and initial migration
ui/                     main window, sidebar, command palette, components,
                        background layer, QSS generator, 19 pages
tests/                  pytest suite + offscreen Qt GUI smoke test
```

## Run

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Telegram API credentials are created at <https://my.telegram.org> →
**API development tools**, then entered in **Settings → Telegram API**.

## Tests

```bat
python -m pytest tests -q
python tests\smoke_gui.py
```

36 pytest tests cover the database, task queue, templates/contacts and
themes/vault. The GUI smoke test runs offscreen, opens all 19 screens and
checks that the UI layer stays above the wallpaper.

## Build

```bat
pyinstaller wech_dm.spec
```

Produces an onedir Windows build in `dist\wech DM\`.
