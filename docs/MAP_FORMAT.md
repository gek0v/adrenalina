# Declarative `.admap` Format Specification (`v1`)

`adrenalina` community and AI-agent scenarios use plain UTF-8 `key=value` files with extension `.admap` stored under `maps/`. They map 1:1 to `MapSpec` in `src/map_format.blood` and are checked offline with `scripts/validate_maps.py`.

## File Structure

- **Encoding:** UTF-8, LF or CRLF line endings, `<= 600` lines.
- **Header:** First non-empty line must be `# adrenalina map v1`.
- **Comments & blanks:** Empty lines and lines starting with `#` are ignored.
- **Entries:** One `key=value` per line; surrounding whitespace around keys and values is trimmed.
- **No quotes:** Write plain values (e.g., `name=1w6ts Micro`, not `name="1w6ts Micro"`).

> Runtime note: `map_spec_from_text` falls back to `default_map_spec()` on missing/unparseable keys and ignores unknown keys. Always run `python scripts/validate_maps.py` before shipping a map so typos, card clipping, and duplicate IDs are caught deterministically.

## Field Reference

All 16 keys below are required by `scripts/validate_maps.py`.

| Key | Type | Valid Range / Values | Notes |
| --- | --- | --- | --- |
| `id` | `str` | `^[a-z0-9][a-z0-9_-]{1,39}$` | Unique slug across `maps/*.admap`. |
| `name` | `str` | non-empty, `<= 32` chars | Display title on menu cards and HUD. |
| `pillar` | `str` | `CLICKING` \| `TRACKING` \| `REACTIVITY` \| `SWITCHING` | Training category shown on the card badge. |
| `kind` | `str` | `static` \| `tracking` \| `switch` | Simulation mode (`static`, continuous tracking, or HP target switching). |
| `description` | `str` | non-empty, `<= 34` chars | Single-line summary; longer strings clip on scenario cards. |
| `duration_s` | `i32` | `10..300` | Round length in seconds (standard benchmark: `60`). |
| `target_count` | `i32` | `1..16` | Simultaneous active targets on the wall. |
| `target_radius` | `f64` | `0.15..1.50` | World-space sphere radius in meters/units. |
| `target_collision` | `i32` | `0` \| `1` | `1` prevents overlapping spawns / separates targets; `0` allows clusters. |
| `wall_w` | `f64` | `8.0..40.0` | Playable arena wall width (world units). |
| `wall_h` | `f64` | `4.0..20.0` | Playable arena wall height (world units). |
| `speed_min` | `f64` | `>= 0.0` | Minimum linear target speed (units/s); set `0.0` for `static`. |
| `speed_max` | `f64` | `>= speed_min` | Maximum linear target speed (units/s). |
| `switch_min_s` | `f64` | `>= 0.0` | Minimum interval before direction change (s). |
| `switch_max_s` | `f64` | `>= switch_min_s` | Maximum interval before direction change (s). |
| `dps` | `f64` | `>= 0.0` | Damage per second dealt on target (used by `switch`; `0.0` otherwise). |

## Quick-Start Template

```ini
# adrenalina map v1
id=my_scenario
name=My Scenario
pillar=CLICKING
kind=static
description=Short summary up to 34 chars.
duration_s=60
target_count=6
target_radius=0.45
target_collision=1
wall_w=18.0
wall_h=9.5
speed_min=0.0
speed_max=0.0
switch_min_s=0.0
switch_max_s=0.0
dps=0.0
```

Save to `maps/my_scenario.admap` and validate:

```powershell
python scripts/validate_maps.py
# Or check specific files/directories:
python scripts/validate_maps.py maps/my_scenario.admap
```

## Starter Maps

| File | Pillar | Kind | Targets | Radius | Wall | Speed | DPS |
| --- | --- | --- | ---: | ---: | --- | --- | ---: |
| `maps/1w6ts_micro.admap` | `CLICKING` | `static` | 6 | `0.35` | `16.0 x 8.5` | `0.0-0.0` | `0.0` |
| `maps/smooth_wide.admap` | `TRACKING` | `tracking` | 1 | `0.62` | `24.0 x 10.5` | `3.0-6.0` | `0.0` |
| `maps/reactive_fast.admap` | `REACTIVITY` | `tracking` | 1 | `0.58` | `20.0 x 10.0` | `6.5-9.5` | `0.0` |
| `maps/patts_cluster.admap` | `SWITCHING` | `switch` | 4 | `0.68` | `18.0 x 9.5` | `2.0-3.8` | `110.0` |

## Angular Size & Arena Math (`WALL_DIST = 22.0`)

The default arena wall sits at `WALL_DIST = 22.0` world units directly ahead of the camera origin (`src/scenario_static.blood`). Use these exact formulas to tune perceived difficulty:

- **Target angular diameter (deg):** `theta = 2 * atan(target_radius / 22.0) * (180 / pi)`
- **Horizontal wall span (deg):** `h_span = 2 * atan((wall_w / 2) / 22.0) * (180 / pi)`
- **Vertical wall span (deg):** `v_span = 2 * atan((wall_h / 2) / 22.0) * (180 / pi)`
- **Center angular speed (deg/s):** `omega = atan(speed / 22.0) * (180 / pi)`

Quick reference table:

| Radius | Angular Ø | Wall Width | Horiz Span | Wall Height | Vert Span | Speed (u/s) | Angular Speed |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.15` | `0.78°` | `8.0` | `20.61°` | `4.0` | `10.39°` | `2.0` | `5.19°/s` |
| `0.35` | `1.82°` | `16.0` | `39.97°` | `8.5` | `21.87°` | `3.0` | `7.77°/s` |
| `0.55` | `2.86°` | `18.0` | `44.50°` | `9.5` | `24.37°` | `3.8` | `9.80°/s` |
| `0.58` | `3.02°` | `20.0` | `48.89°` | `10.0` | `25.61°` | `6.0` | `15.26°/s` |
| `0.62` | `3.23°` | `24.0` | `57.22°` | `10.5` | `26.84°` | `6.5` | `16.46°/s` |
| `0.68` | `3.54°` | `40.0` | `84.55°` | `20.0` | `48.89°` | `9.5` | `23.36°/s` |
| `1.00` | `5.21°` | — | — | — | — | — | — |
| `1.50` | `7.80°` | — | — | — | — | — | — |

## Design Tips for AI Agents & Community Creators

When prompting an agent to author balanced Voltaic-inspired drills:

1. **Pick one primary skill bottleneck:** Don't combine tiny radii (`< 0.35`), max speed (`> 9.0`), and sub-`0.25s` reversals in one drill—players cannot isolate overshoot vs. smoothness vs. reaction latency.
2. **Match archetype to physics:**
   - **Static Clicking (`CLICKING`, `static`):** `target_count=3..8`, `target_collision=1`, `speed=0`, `dps=0`. Use `wall_w=14..18` + `target_radius=0.28..0.42` for micro-correction; `wall_w=22..28` + `target_radius=0.45..0.60` for wide flicks.
   - **Smooth Tracking (`TRACKING`, `tracking`):** `target_count=1`, `switch_min_s >= 1.5`, `speed_max <= 7.0`, wide wall (`wall_w=22..28`) so trajectories produce clean arcs rather than constant wall bounces.
   - **Reactive Tracking (`REACTIVITY`, `tracking`):** `target_count=1`, `switch_min_s=0.18..0.35`, `switch_max_s=0.50..0.80`, `speed_min >= 5.5`. Keep `target_radius >= 0.50` (`>= 2.6°`) to reward reaction speed over pixel hunting.
   - **Target Switching (`SWITCHING`, `switch`):** `target_count=3..6`, `target_collision=0` for overlapping clusters (or `1` for separated evasion), `dps=80..180` tuned to desired TTK.
3. **Budget `description` first:** Count characters explicitly (`<= 34`) before writing; keep it action-oriented (e.g., `6 tiny dots. Tight micro-flicks.`).
4. **Always close with validation:** Include `python scripts/validate_maps.py <path>` in the generation loop and fix every reported error before committing.
