# GEEK PAL — IoT Gaming Companion

A Python desktop companion that turns live League of Legends events and PC activity into animated reactions on a GeekMagic Ultra display. This repository is a cleaned edition of the v8.6 Towers project.

![First tower reaction](COMPACT_LEAGUE_GIFS/lol_first_tower.gif) ![Multikill reaction](COMPACT_LEAGUE_GIFS/lol_multi5.gif)

## Features

- Local League Live Client Data API polling (default interval: 0.8 seconds).
- Player/team attribution, event deduplication, history baselining and priority-based reactions.
- Kills, assists, deaths, multikills, objectives, towers, inhibitors and match results.
- First Brick takes precedence over simultaneous tower destruction.
- CPU/RAM monitoring, optional NVIDIA GPU and LibreHardwareMonitor telemetry, foreground activity detection, simulated energy, idle and music reactions.
- LAN-based GIF selection and optional interactive uploads; no Riot credentials or cloud API required at runtime.

## Architecture

```mermaid
flowchart TD
    A[League Live Client API] --> B[League event classifier]
    C[PC activity and hardware] --> D[Companion controller]
    B --> D
    D --> E[Reaction mapping and priority]
    E --> F[GeekMagic HTTP client]
    F --> G[GeekMagic Ultra]
```

## Requirements

Windows, Python 3.10+ (the code uses modern type annotations), GeekMagic Ultra with compatible stock firmware, local network access, and League of Legends for game reactions. NVIDIA and LibreHardwareMonitor features are optional. Install packages once with `py -m pip install -r requirements.txt`.

## Run an existing installation

1. Stop the running controller. Keep the original folder as a rollback.
2. Copy these **four private runtime files** from the working installation into this repository: `config.json`, `confirmed_uploads.json`, `CURRENT_DEVICE_GIFS.json`, `v8_uploaded_gifs.json`. Do not commit them. The last file is optional if no custom League GIFs are installed.
3. Run `START_GEEK_PAL_V8.bat` or `py offline_v8.py` (after installing dependencies).
4. Check the console and display. Existing GIFs are selected, not automatically reuploaded.

For an existing device, use the actual four files, not the example values. If Windows startup is enabled for the old folder, remove its old entry before installing the new startup entry with `INSTALL_STARTUP_V8.bat`. Undo with `REMOVE_STARTUP_V8.bat`.

## New device setup

This upload includes 19 League reaction GIFs, but not the original base robot GIFs stored on the developer's device or five additional custom reactions that were mapped separately. This is **not a complete fresh-device asset pack**.

- Copy `config.example.json` to `config.json`; set `device_ip` to the device's private LAN IP. The other example values are illustrative defaults, not the original user's settings.
- Supply your own base animations on the device. Copy `confirmed_uploads.example.json` and `CURRENT_DEVICE_GIFS.example.json` to their corresponding runtime filenames and replace **all** placeholder paths with actual verified `/image/…gif` paths. The base mappings cover idle, think, happy, game, celebrate, alert and sleep. The current-device map acts as an allowlist and may also supply additional mappings. The controller derives several aliases from these base moods.
- Optionally copy `v8_uploaded_gifs.example.json` to `v8_uploaded_gifs.json`. Run `UPLOAD_GIFS.bat` after checking free storage, then manually verify each GIF before confirming it. The consolidated uploader skips existing mapping keys and does not intentionally replace or delete any device files. Generated names reduce, but cannot eliminate, collision risk.
- Run the controller. Uninstalled League animations use base fallback reactions where available.

## Manual controls

`SET_EXPRESSION.bat idle` sends a local expression command. Use another valid mapped key, such as `happy` or `think`, to change the display. The controller consumes `command.txt` automatically.

## Repository structure

| Path | Purpose |
| --- | --- |
| `offline_v8.py` | Main controller and reaction selection |
| `league_v8.py` | Live API, event classification and priority |
| `geekmagic_device.py` | Stock firmware detection and LAN HTTP communication |
| `hardware_v7.py` | Hardware monitoring (still required by v8) |
| `pc_awareness.py` | Windows activity and optional local temperature sensors |
| `startup_v8.py` | Windows startup management |
| `upload_gifs.py` | Optional consolidated GIF installer |
| `COMPACT_LEAGUE_GIFS/` | Bundled League reaction animations |
| `*.example.json` | Public configuration templates |
| `tests/` | Offline event classification checks |

## Testing

Run `py -m unittest discover -s tests -v`. These checks exercise synthetic game events without contacting League or the display.

## Limitations and privacy

- The actual controller, firmware compatibility and new upload helper have not been tested on physical hardware as part of this cleanup.
- Live API availability and event names depend on game mode and game version. Initial baselining may miss events; unknown team attribution is not guessed. Match results and enemy attribution need live validation.
- Successful HTTP status is not proof that a GIF is stored intact. Check the device manually, and do not upload when storage is low.
- The game API uses a fixed loopback HTTPS endpoint with TLS verification disabled for its local certificate. Device control uses HTTP on a private LAN. Do not expose the device to the internet.
- Local logs can contain player names and activity details; logs, mappings and configuration are gitignored. Dependency installation may require internet access.

Independent personal project; not affiliated with Riot Games or GeekMagic.
