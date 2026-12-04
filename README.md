# RestMode V2 (Windows)

**RestMode V2** is a completely offline Windows digital wellness and break-automation desktop application built with Python, CustomTkinter, SQLite, Matplotlib, Pillow, and Win32 APIs. It monitors active keyboard and mouse/touchpad usage, reminds you before limits, initiates Windows Sleep automatically, and rewards healthy 30-minute rest cycles with XP, levels, streaks, and collectible achievement badges.

---

## Key Features

- **Active Input Monitoring (No Keyloggers)**: Uses Windows `GetLastInputInfo` to detect recent keyboard/mouse/touchpad interaction (default 60-second inactivity threshold). Idle time is never counted as active usage.
- **Automatic Windows Sleep**: Default 4-hour limit (switchable to 3h, 4h, or custom) with a 5-minute warning dialog (**Snooze**, **Cancel**, **Sleep Now**) and `SetSuspendState` sleep that keeps open apps intact.
- **30-Minute Minimum Rest Target**: Records actual sleep duration and notifies you if you wake early, offering **Continue Resting** or **Resume Monitoring** without ever locking you out.
- **XP, Levels & Achievements**: Earn XP only for verified 30-minute qualifying rests (with database-enforced duplicate prevention), level up from **Level 1 (Beginner)** to **Level 8 (Legend)**, and unlock 8 custom-illustrated achievement badges plus free dashboard themes.
- **Streak System & Analytics**: Tracks consecutive calendar days with qualifying breaks across restarts and visualizes daily usage, weekly trends, and XP over time using Matplotlib.
- **System Tray & Startup**: Minimizes to the system tray without interrupting monitoring, guards against duplicate instances, and supports optional Windows startup and CSV export.

---

## Project Structure

```text
RestMode/
├── main.py
├── requirements.txt
├── build.ps1
├── RestMode.spec
├── config/settings.py
├── core/
│   ├── activity_monitor.py
│   ├── sleep_manager.py
│   ├── reward_engine.py
│   ├── achievement_manager.py
│   ├── streak_manager.py
│   ├── statistics_manager.py
│   ├── simulation.py
│   └── system_integration.py
├── database/
│   ├── db.py
│   └── models.py
├── ui/
│   ├── dashboard.py
│   ├── analytics.py
│   ├── achievements.py
│   ├── profile.py
│   ├── settings.py
│   └── components.py
├── assets/
│   ├── icon_generator.py
│   ├── icons/
│   └── fonts/
└── tests/
    ├── test_rewards.py
    ├── test_streaks.py
    └── test_activity.py
```

---

## Running from Source

1. Install **Python 3.11+** on Windows.
2. Open PowerShell in the `RestMode` directory:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe assets\icon_generator.py
   .\.venv\Scripts\python.exe main.py
   ```

## Running Tests & Dev Simulation

```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
```
Inside **Settings**, you can also click **Run 4h + 30m Dev Simulation (Isolated)** to simulate a full 4-hour active cycle and 30-minute break in seconds using an isolated in-memory database (production XP is never altered).

---

## Building & Installing `RestMode.exe`

### Build the Executable
Run the automated build script from PowerShell inside `RestMode`:
```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```
This regenerates icons, runs the full `pytest` suite, and packages a standalone, windowless executable at:
`dist\RestMode.exe`

### End-User Installation Guide (No Python Required)
1. Copy `dist\RestMode.exe` to a permanent folder such as `C:\Program Files\RestMode\RestMode.exe` or `%LOCALAPPDATA%\Programs\RestMode\RestMode.exe`.
2. Double-click `RestMode.exe` to launch.
3. *(Optional)* Open **Settings** and toggle **Start with Windows** ON so RestMode V2 launches automatically in the system tray on sign-in.
4. All settings, SQLite history (`restmode_v2.db`), and logs (`restmode.log`) are stored locally under `%APPDATA%\RestMode`.
