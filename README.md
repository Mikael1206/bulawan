# Bulawan

Control your Linux desktop with **hand gestures** — fully local, no cloud.
Your webcam watches for hand poses (via MediaPipe), Bulawan classifies them
and turns them into real system actions: volume, media, window management,
mouse control, screenshots.

Built for Linux + X11 (Cinnamon).

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

The MediaPipe hand model (~8 MB) is downloaded automatically on first run.

## Usage

```bash
.venv/bin/bulawan show        # debug view: webcam + skeleton + live gesture readout
.venv/bin/bulawan run         # control the system with gestures
.venv/bin/bulawan gestures    # print the gesture -> action mapping
```

Quit with `Ctrl+C` (or `q` in the debug view).

## Gestures

| Gesture | Effect |
|---|---|
| ☝️ Point (hold) | **Pointer mode** — index fingertip moves the mouse |
| 🤏 Pinch (in pointer mode) | Press → click; pinch + move + release = drag |
| 🤏 Pinch (standalone) | Left click |
| ✊ Fist (hold) | **Scroll mode** — move hand up/down to scroll |
| 🖐 Open palm (hold) | **Volume mode** — raise/lower hand to set volume |
| ✌️ Two fingers | Focus next window |
| 👍 Thumbs up | Play / pause media |
| 👎 Thumbs down | Next track |
| 🫱 L-shape, thumb left | Snap active window to left half |
| 🫱 L-shape, thumb right | Snap active window to right half |
| ☝️☝️☝️ Three fingers | Screenshot → `~/Pictures/` |

Every discrete gesture must be held **300 ms** and there is a **600 ms**
cooldown after firing — so ordinary hand movement never triggers anything.

## Configuration

All mappings live in `config.yaml`:

```yaml
gestures:
  thumb_up: { action: media_play_pause }
  victory:  { action: window_next }
  music:    { action: my_player }      # custom action
apps:
  my_player: "rhythmbox"
```

Tuning knobs: `hold_ms`, `cooldown_ms`, `pointer.min_cutoff`/`beta`
(cursor smoothness), `scroll.speed`, `volume.step_pct`.

## Architecture

```
bulawan/
├── vision.py      webcam + MediaPipe hand landmarks (mirrored to screen space)
├── gestures.py    landmark geometry -> gesture names
├── smoothing.py   One-Euro filter (jitter-free cursor/volume)
├── app.py         state machine: holds, cooldowns, continuous modes
├── actions/       audio (pactl/MPRIS) · windows (wmctrl) · pointer (pynput) · apps
└── overlay.py     HUD + desktop notifications
```

## Requirements

- Linux with X11 (tested on Cinnamon)
- A webcam
- Python 3.10+
