---
name: map-video-audit
description: Verify adrenalina `.admap` scenarios headless without capturing the user's screen by running the real Blood `MapRuntime` physics (`--dump-map-sim`), auditing all 35+ maps quantitatively with `scripts/audit_maps_video.py`, rendering offscreen 3D perspective MP4s via OpenCV + ffmpeg, and comparing side-by-side against real KovaaK's or Aimlabs YouTube gameplay clips via `yt-dlp`. Make sure to use this skill whenever creating, tuning, or debugging `.admap` maps, target motion profiles (`linear`, `diagonal`, `parabolic`, `strafe_smooth`, `strafe_instant`, `arc_3d`, `peek`), speeds/gravity/sizes, wall bounces, stalls, micro variants, or when asked to verify maps by video against YouTube references.
---

# Map Video Audit (adrenalina)

Verify `.admap` physics and visual feel **100% offscreen**—never record the user's desktop, steal focus, or invoke `blood-desk`—by driving the real Blood `MapRuntime` (`mr_reset` + `mr_step`) and comparing rendered perspective MP4s side-by-side against real KovaaK's / Aimlabs gameplay.

## Prerequisites

- Built CLI binary: `build/adrenalina_sim.exe` (does **not** collide with a running `build/adrenalina.exe`).
- Tools on `PATH`: `ffmpeg`, `yt-dlp`, `python` with `cv2` and `numpy`.
- Existing repo scripts: [audit_maps_video.py](../../../scripts/audit_maps_video.py) and [validate_maps.py](../../../scripts/validate_maps.py).

## Workflow

### 1. Build the headless simulator (safe while the game is open)

```powershell
blood build adrenalina.main -o build/adrenalina_sim.exe
```

If you only changed `.admap` files, skip rebuilding.

### 2. Run quantitative audit + render offscreen MP4s

```powershell
# Audit all maps and render MP4s for specific IDs plus any flagged maps
python scripts/audit_maps_video.py --exe build/adrenalina_sim.exe --render smoothbot close_fast_strafes patts flagged
```

Key columns to inspect in the table:
- **`AVG` / `MAX` (deg/s):** sanity-check against human ranges (`smoothbot ~8–15`, `close_fast_strafes ~11–18`, `controlsphere ~9–16`, `popcorn ~12–32`, `patts ~8–12`). Huge `MAX` (`> 200 deg/s`) indicates a frame-0 teleport or finite-difference spike.
- **`STK` (max stuck seconds):** must be `0.00` (or `< 0.15s`) for all moving maps except `peek`.
- **`BNC` (wall bounces):** must be `> 0` for `linear`, `diagonal`, `parabolic` maps over 12s.
- **`FLP` / `TFLP`:** direction flips and mean seconds between flips (`close_fast_strafes` readable range: `~0.4–0.9s`).
- **`X%` / `Y%`:** wall coverage. Watch for `0%` on 1-bot `static` maps (e.g., `microflex`, `reflex_flick_fair`) and low `Y%` (`< 20%`) on vertical-arc tracking maps (`smoothbot`).
- **`DIA` (deg):** verify micro variants are strictly smaller than their base map (e.g., `1w6ts_micro` < `1w6ts`).
- **`MOTION`:** confirm `.admap` v1 maps did not fall back to the wrong motion default (e.g., `reactive_fast` must be `strafe_instant`, not `strafe_smooth`).

Outputs are written to `build/map_videos/<id>.mp4` (`640×360 @ 30fps`, 12s, exact `WALL_DIST = 22.0` & `hfov_deg` projection).

### 3. Fetch short KovaaK's / Aimlabs reference clips from YouTube

Always probe metadata first (never blindly download long videos), then grab only a `12s` slice at `<= 480p`:

```powershell
# 1) Search candidate IDs (do not download yet)
yt-dlp --flat-playlist --print "%(id)s | %(duration_string)s | %(title)s" "ytsearch3:kovaaks <map name> gameplay"

# 2) Download 12s slice and build side-by-side comparison ([adrenalina | YT ref])
$dir = "build/yt_refs"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$name = "<map_id>"
$ytId = "<video_id>"
yt-dlp -f "bv*[height<=480][ext=mp4]/bv*[height<=480]/b[height<=480]" `
  --download-sections "*00:00:10-00:00:22" --force-keyframes-at-cuts `
  --no-playlist -o "$dir/${name}_yt.mp4" "https://www.youtube.com/watch?v=$ytId"
ffmpeg -y -loglevel error -i "build/map_videos/${name}.mp4" -i "$dir/${name}_yt.mp4" `
  -filter_complex "[0:v]scale=640:360[l];[1:v]scale=640:360[r];[l][r]hstack=inputs=2" `
  -c:v libx264 -preset veryfast -crf 25 -pix_fmt yuv420p -t 12 "$dir/${name}_compare.mp4"
```

If `yt-dlp` hits a login wall, age gate, or anti-bot/CAPTCHA challenge, stop immediately and report the block or pick another public clip—never bypass anti-bot controls.

### 4. Inspect side-by-side video

Read each `build/yt_refs/<id>_compare.mp4` with `read_file` using `VideoOptions`:

```json
{ "ContentLayers": ["frames"], "StartTime": 0, "EndTime": 12000, "FPS": 1, "MediaResolution": "medium" }
```

Compare strictly against the reference:
1. Angular speed & peak acceleration (especially near reversals or apex/drop).
2. Relative target size (`DIA` deg) and arena aspect (`wall_w × wall_h`).
3. Vertical motion amplitude (e.g., `smoothbot` arcs, `popcorn` hang time).
4. Wall turn-around / bounce behavior (never stall at `v = 0` inside a repel margin).
5. Spawn distribution (1-bot static maps must randomize; `arc_3d` must spawn directly on the curve).

### 5. Fix, re-verify, and clean up

- Edit `.admap` values in `maps/` or physics in `src/scenario_motion.blood` / `src/map_runtime.blood` (keep every file `<= 600` LOC).
- Rebuild `build/adrenalina_sim.exe` if Blood code changed, re-run Step 2 + Step 3 (`_after.mp4`), and re-inspect affected clips.
- Delete temporary clips after verification:

```powershell
Remove-Item -Recurse -Force build/yt_refs, build/map_videos -ErrorAction SilentlyContinue
```

- Run repo checks before committing:

```powershell
python scripts/static_verify.py; blood test; blood check; python scripts/validate_maps.py
```

- If structural physics/map defects were fixed, add a regression test in `src/scenario_motion_tests.blood` and record a `DEC-XXX` row in `agents/decisions.tsv`.
