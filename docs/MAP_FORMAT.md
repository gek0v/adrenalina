# Declarative `.admap` Format Specification (`v1` & `v2`)

`adrenalina` community and AI-agent scenarios use plain UTF-8 `key=value` files with extension `.admap` stored under `maps/`. They map 1:1 to `MapSpec` in `src/map_format.blood` and are checked offline with `scripts/validate_maps.py`.

`v2` is 100% backward-compatible with `v1`: all 16 required `v1` keys stay unchanged, and all 10 `v2` keys are optional with deterministic defaults.

## File Structure

- **Encoding:** UTF-8, LF or CRLF line endings, `<= 600` lines.
- **Header:** First non-empty line must be `# adrenalina map v1` or `# adrenalina map v2`.
- **Comments & blanks:** Empty lines and lines starting with `#` are ignored.
- **Entries:** One `key=value` per line; surrounding whitespace around keys and values is trimmed.
- **No quotes:** Write plain values (e.g., `name=1w6ts Micro`, not `name="1w6ts Micro"`).

> Runtime note: `map_spec_from_text` falls back to `default_map_spec()` on missing/unparseable keys and ignores unknown keys. Always run `python scripts/validate_maps.py` before shipping a map so typos, card clipping, and duplicate IDs are caught deterministically.

## Required Keys (`v1` & `v2`)

All 16 keys below are required by `scripts/validate_maps.py`.

| Key | Type | Valid Range / Values | Notes |
| --- | --- | --- | --- |
| `id` | `str` | `^[a-z0-9][a-z0-9_-]{1,39}$` | Unique slug across `maps/*.admap`. |
| `name` | `str` | non-empty, `<= 32` chars | Display title on menu cards and HUD. |
| `pillar` | `str` | `CLICKING` \| `DYNAMIC` \| `LINEAR` \| `TRACKING` \| `REACTIVITY` \| `SWITCHING` \| `TACFPS` | Training category shown on the card badge. |
| `kind` | `str` | `static` \| `tracking` \| `switch` \| `dynamic_click` | Core simulation mode. |
| `description` | `str` | non-empty, `<= 34` chars | Single-line summary; longer strings clip on scenario cards. |
| `duration_s` | `i32` | `10..300` | Round length in seconds (standard benchmark: `60`). |
| `target_count` | `i32` | `1..16` | Simultaneous active targets on the wall. |
| `target_radius` | `f64` | `0.15..1.50` | World-space sphere radius in meters/units. |
| `target_collision` | `i32` | `0` \| `1` | `1` separates targets; `0` allows pass-through (VT S5 default). |
| `wall_w` | `f64` | `8.0..40.0` | Playable arena wall width (world units). |
| `wall_h` | `f64` | `4.0..20.0` | Playable arena wall height (world units). |
| `speed_min` | `f64` | `>= 0.0` | Minimum linear target speed (units/s); `0.0` for `static`. |
| `speed_max` | `f64` | `>= speed_min` | Maximum linear target speed (units/s). |
| `switch_min_s` | `f64` | `>= 0.0` | Minimum interval before direction change (s). |
| `switch_max_s` | `f64` | `>= switch_min_s` | Maximum interval before direction change (s). |
| `dps` | `f64` | `>= 0.0` | Damage per second on target (`switch` / `pokeball`; `0.0` otherwise). |

## Optional Keys (`v2`)

When omitted, each optional `v2` key uses its default below.

| Key | Type | Valid Range / Values | Default | Notes |
| --- | --- | --- | --- | --- |
| `motion` | `str` | `static` \| `linear` \| `diagonal` \| `parabolic` \| `strafe_smooth` \| `strafe_instant` \| `arc_3d` \| `peek` | `static` | Target trajectory profile. |
| `fire_mode` | `str` | `one_tap` \| `auto_hold` \| `pokeball` | `one_tap` | Trigger semantics (discrete click, hold LMB, or micro-TTK hold). |
| `hp_mode` | `str` | `one_tap` \| `invincible` \| `auto_ttk` \| `auto_regen` \| `gauntlet` | `one_tap` | Target HP/elimination model. |
| `hfov_deg` | `f64` | `[60.0, 140.0]` | `103.0` | Horizontal FOV (`103.0` OW 16:9 default; `125.0` optional for `psalmTS`). |
| `ttl_ms` | `i32` | `[0, 10000]` | `0` | Target time-to-live in ms (`0` = no expiration). |
| `regen_per_s` | `f64` | `[0.0, 500.0]` | `0.0` | HP regenerated per second off-target (`hp_mode=auto_regen`). |
| `scoring` | `str` | `raw` \| `sqrt_acc` \| `mod_reload` \| `ticks_pct` \| `kills_frac` | `raw` | Score aggregation and anti-spam rule. |
| `gravity_min` | `f64` | `[0.0, 80.0]` | `0.0` | Minimum gravity for `parabolic` motion (units/s²). |
| `gravity_max` | `f64` | `[0.0, 80.0]`, `>= gravity_min` | `0.0` | Maximum gravity for `parabolic` motion (units/s²). |
| `micro` | `i32` | `0` \| `1` | `0` | Marks a scenario as a micro-correction drill. |

## Quick-Start Template (`v2`)

```ini
# adrenalina map v2
id=my_scenario
name=My Scenario
pillar=DYNAMIC
kind=dynamic_click
description=Short summary up to 34 chars.
duration_s=60
target_count=4
target_radius=0.45
target_collision=0
wall_w=22.0
wall_h=10.5
speed_min=3.0
speed_max=5.0
switch_min_s=0.9
switch_max_s=1.8
dps=0.0
motion=diagonal
fire_mode=one_tap
hp_mode=one_tap
hfov_deg=103.0
scoring=sqrt_acc
```

Save to `maps/my_scenario.admap` and validate:

```powershell
python scripts/validate_maps.py
# Or check specific files/directories:
python scripts/validate_maps.py maps/my_scenario.admap
```

## Starter Maps (`v1`)

| File | Pillar | Kind | Targets | Radius | Wall | Speed | DPS |
| --- | --- | --- | ---: | ---: | --- | --- | ---: |
| `maps/1w6ts_micro.admap` | `CLICKING` | `static` | 6 | `0.35` | `16.0 x 8.5` | `0.0-0.0` | `0.0` |
| `maps/smooth_wide.admap` | `TRACKING` | `tracking` | 1 | `0.62` | `24.0 x 10.5` | `3.0-6.0` | `0.0` |
| `maps/reactive_fast.admap` | `REACTIVITY` | `tracking` | 1 | `0.58` | `20.0 x 10.0` | `6.5-9.5` | `0.0` |
| `maps/patts_cluster.admap` | `SWITCHING` | `switch` | 4 | `0.68` | `18.0 x 9.5` | `2.0-3.8` | `110.0` |

## Wave A Canonical Maps (`v2`)

| File | Pillar | Kind | Motion | Fire / HP | Scoring | Targets | Wall | HFOV |
| --- | --- | --- | --- | --- | --- | ---: | --- | ---: |
| `maps/1w6ts.admap` | `CLICKING` | `static` | `static` | `one_tap` / `one_tap` | `sqrt_acc` | 6 | `18.0 x 9.5` | `103.0` |
| `maps/1w4ts.admap` | `CLICKING` | `static` | `static` | `one_tap` / `one_tap` | `sqrt_acc` | 4 | `20.0 x 10.0` | `103.0` |
| `maps/vt_ww5t.admap` | `CLICKING` | `static` | `static` | `one_tap` / `one_tap` | `mod_reload` | 5 | `30.0 x 10.0` | `103.0` |
| `maps/pokeball_1w2ts.admap` | `CLICKING` | `static` | `static` | `pokeball` / `auto_ttk` | `raw` | 2 | `20.0 x 9.5` | `103.0` |
| `maps/pasu.admap` | `DYNAMIC` | `dynamic_click` | `diagonal` | `one_tap` / `one_tap` | `sqrt_acc` | 4 | `22.0 x 10.5` | `103.0` |
| `maps/floating_heads.admap` | `LINEAR` | `dynamic_click` | `linear` | `one_tap` / `one_tap` | `sqrt_acc` | 4 | `22.0 x 8.0` | `103.0` |
| `maps/popcorn.admap` | `DYNAMIC` | `dynamic_click` | `parabolic` | `one_tap` / `one_tap` | `mod_reload` | 4 | `22.0 x 12.0` | `103.0` |
| `maps/smoothbot.admap` | `TRACKING` | `tracking` | `strafe_smooth` | `auto_hold` / `invincible` | `ticks_pct` | 1 | `26.0 x 10.5` | `103.0` |
| `maps/controlsphere.admap` | `TRACKING` | `tracking` | `arc_3d` | `auto_hold` / `invincible` | `ticks_pct` | 1 | `22.0 x 11.0` | `103.0` |
| `maps/precise_orb.admap` | `TRACKING` | `tracking` | `parabolic` | `auto_hold` / `invincible` | `ticks_pct` | 1 | `22.0 x 12.0` | `103.0` |
| `maps/close_fast_strafes.admap` | `REACTIVITY` | `tracking` | `strafe_instant` | `auto_hold` / `invincible` | `ticks_pct` | 1 | `20.0 x 10.0` | `103.0` |
| `maps/close_long_strafes.admap` | `REACTIVITY` | `tracking` | `strafe_instant` | `auto_hold` / `invincible` | `ticks_pct` | 1 | `24.0 x 10.0` | `103.0` |
| `maps/clover_raw_control.admap` | `REACTIVITY` | `tracking` | `arc_3d` | `auto_hold` / `invincible` | `ticks_pct` | 1 | `22.0 x 11.0` | `103.0` |
| `maps/patts.admap` | `SWITCHING` | `switch` | `linear` | `auto_hold` / `auto_ttk` | `kills_frac` | 4 | `22.0 x 9.5` | `103.0` |
| `maps/voxts.admap` | `SWITCHING` | `switch` | `linear` | `auto_hold` / `auto_ttk` | `kills_frac` | 5 | `30.0 x 10.0` | `110.0` |
| `maps/psalmts.admap` | `SWITCHING` | `switch` | `diagonal` | `auto_hold` / `auto_regen` | `kills_frac` | 4 | `30.0 x 11.0` | `125.0` |
| `maps/devts_static.admap` | `SWITCHING` | `switch` | `static` | `auto_hold` / `auto_ttk` | `kills_frac` | 5 | `24.0 x 10.0` | `103.0` |

## Angular Size & Arena Math (`WALL_DIST = 22.0`)

The default arena wall sits at `WALL_DIST = 22.0` world units directly ahead of the camera origin (`src/scenario_static.blood`). Use these exact formulas to tune perceived difficulty:

- **Target angular diameter (deg):** `theta = 2 * atan(target_radius / 22.0) * (180 / pi)`
- **Horizontal wall span (deg):** `h_span = 2 * atan((wall_w / 2) / 22.0) * (180 / pi)`
- **Vertical wall span (deg):** `v_span = 2 * atan((wall_h / 2) / 22.0) * (180 / pi)`
- **Center angular speed (deg/s):** `omega = atan(speed / 22.0) * (180 / pi)`

| Radius | Angular Ø | Wall Width | Horiz Span | Wall Height | Vert Span | Speed (u/s) | Angular Speed |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.15` | `0.78°` | `8.0` | `20.61°` | `4.0` | `10.39°` | `2.0` | `5.19°/s` |
| `0.35` | `1.82°` | `16.0` | `39.97°` | `8.5` | `21.87°` | `3.0` | `7.77°/s` |
| `0.55` | `2.86°` | `18.0` | `44.50°` | `9.5` | `24.37°` | `3.8` | `9.80°/s` |
| `0.58` | `3.02°` | `20.0` | `48.89°` | `10.0` | `25.61°` | `6.0` | `15.26°/s` |
| `0.62` | `3.23°` | `24.0` | `57.22°` | `10.5` | `26.84°` | `6.5` | `16.46°/s` |
| `0.68` | `3.54°` | `30.0` | `68.57°` | `12.0` | `30.51°` | `9.5` | `23.36°/s` |
| `1.00` | `5.21°` | `40.0` | `84.55°` | `20.0` | `48.89°` | — | — |
| `1.50` | `7.80°` | — | — | — | — | — | — |

## Design Tips for AI Agents & Community Creators

1. **Pick one primary skill bottleneck:** Isolate overshoot vs. smoothness vs. reaction latency rather than combining tiny radii, max speed, and sub-`0.25s` reversals in one drill.
2. **Match archetype to physics:**
   - **Static Clicking (`CLICKING`, `static`):** `target_collision=0` (VT S5 default), `speed=0`, `dps=0`. Use `sqrt_acc` or `mod_reload` to discourage spam clicking.
   - **Dynamic / Linear Clicking (`DYNAMIC`/`LINEAR`, `dynamic_click`):** `motion=diagonal|linear|parabolic`, `1 HP`, `sqrt_acc` or `mod_reload`.
   - **Smooth / Reactive Tracking (`TRACKING`/`REACTIVITY`, `tracking`):** `target_count=1`, `hp_mode=invincible`, `scoring=ticks_pct`.
   - **Target Switching (`SWITCHING`, `switch`):** `target_count=3..6`, `fire_mode=auto_hold`, `dps=110..400`, `scoring=kills_frac`.
3. **Budget `description` first:** Count characters explicitly (`<= 34`) before writing.
4. **Always close with validation:** Run `python scripts/validate_maps.py` and `python -m unittest tests/test_validate_maps.py -v` before committing.
