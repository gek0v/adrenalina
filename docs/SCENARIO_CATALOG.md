# Scenario Catalog — `adrenalina`

Inventory of local KovaaK's `.sce` files (read-only) and master `adrenalina` replica catalog aligned with [05a-canonical-aim-scenarios-clicking-tracking.md](research/05a-canonical-aim-scenarios-clicking-tracking.md) and [05b-canonical-aim-scenarios-switching-movement.md](research/05b-canonical-aim-scenarios-switching-movement.md).

## 1. Local KovaaK's `.sce` Inventory (29 files)

Source path: `C:\Program Files (x86)\Steam\steamapps\common\FPSAimTrainer` (`28` under `Saved\SaveGames\Scenarios\`, `1` under `Content\Application\Data\ModelTest.sce`).

| # | Filename | Timelimit (s) | MaxSpeed | Gravity | JumpVel | Radius | ScorePerKill |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `1wall 6targets small.sce` | 60.0 | 0.0 | 0.0 | 0.0 | 500.0 | 10.0 |
| 2 | `1wall6targets TE.sce` | 60.0 | 0.0 | 0.0 | 0.0 | 500.0 | 1.0 |
| 3 | `Aimerz+ Week #7 - Suavetrack.sce` | 63.0 | 0.0 | 0.0 | 0.0 | 500.0 | 0.0 |
| 4 | `Cata IC Fast Strafes.sce` | 60.0 | 1300.0 | 3.0 | 800.0 | 500.0 | 0.0 |
| 5 | `Cata IC Long Strafes.sce` | 60.0 | 1300.0 | 3.0 | 800.0 | 500.0 | 0.0 |
| 6 | `Cata IC Pizz Plz LighthawkFPS.sce` | 60.0 | 1300.0 | 3.0 | 800.0 | 500.0 | 0.0 |
| 7 | `Cata Orb Fast Strafes.sce` | 60.0 | 488.9 | 1.0 | 270.0 | 500.0 | 0.0 |
| 8 | `Cata Orb Long Strafes.sce` | 60.0 | 488.9 | 1.0 | 270.0 | 500.0 | 0.0 |
| 9 | `Cockroach Simulator [with easter eggs].sce` | 240.0 | 1100.0 | 4.0 | 2400.0 | 500.0 | 1.0 |
| 10 | `Fisher Simulator.sce` | 51.0 | 0.0 | 0.0 | 0.0 | 0.1 | 666.0 |
| 11 | `Frog Simulator - @wa11p1per.sce` | 60.0 | 0.0 | 3.0 | 0.0 | 500.0 | 100.0 |
| 12 | `KovaaKs Sandbox Intro Scenario.sce` | 60.0 | 0.0 | 3.0 | 800.0 | 0.1 | 100.0 |
| 13 | `lgc3 Reborn Varied Easy Meso.sce` | 120.0 | 1100.0 | 3.0 | 800.0 | 500.0 | 0.0 |
| 14 | `mccoyfrozentrack.sce` | 30.0 | 0.0 | 0.0 | 0.0 | 500.0 | 0.0 |
| 15 | `Midair Mix.sce` | 60.0 | 1300.0 | 3.0 | 800.0 | 500.0 | 0.0 |
| 16 | `ModelTest.sce` | 20.0 | 1000.0 | 3.0 | 800.0 | 500.0 | 0.0 |
| 17 | `Narrow Strafe.sce` | 60.0 | 0.0 | 0.0 | 800.0 | 500.0 | 10.0 |
| 18 | `Night Lantern - @wa11p1per.sce` | 60.0 | 0.0 | 0.0 | 0.0 | 500.0 | 1.0 |
| 19 | `Piano Tiles I 50% SLOW.sce` | 100000.0 | 0.0 | 0.0 | 0.0 | 500.0 | 1.0 |
| 20 | `POPCORN.sce` | 60.0 | 1300.0 | 3.0 | 0.0 | 500.0 | 10.0 |
| 21 | `Pressure Aiming - 10 Targets.sce` | 120.0 | 0.0 | 0.0 | 0.0 | 500.0 | 0.0 |
| 22 | `Pressure Aiming - 7 Targets.sce` | 120.0 | 0.0 | 0.0 | 0.0 | 500.0 | 0.0 |
| 23 | `Reactive Flick.sce` | 60.0 | 0.0 | 1.0 | 0.0 | 0.1 | 0.0 |
| 24 | `Reflex Flick - Easy.sce` | 60.0 | 0.0 | 0.0 | 0.0 | 500.0 | 100.0 |
| 25 | `Reflex Flick - Fair.sce` | 60.0 | 0.0 | 0.0 | 0.0 | 500.0 | 100.0 |
| 26 | `Reflex Flick - Hard.sce` | 60.0 | 0.0 | 0.0 | 0.0 | 500.0 | 100.0 |
| 27 | `Revolving Tracking.sce` | 60.0 | 1024.0 | 100.0 | 0.0 | 500.0 | 0.0 |
| 28 | `Skeet Tracking.sce` | 60.0 | 0.0 | 1.0 | 0.0 | 500.0 | 0.0 |
| 29 | `Surge Tags Training Clicking.sce` | 60.0 | 1000.0 | 5.0 | 1300.0 | 500.0 | 25.0 |

*Note:* Top-level `.sce` keys capture player/arena defaults; per-bot HP, speed, and spawn bounds live in nested UE4 sections not expanded here.

## 2. Master `adrenalina` Replica Catalog

| Wave | id | name | pillar | kind | motion | fire_mode | hp_mode | scoring | hfov_deg | source |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | :--- |
| A | `static_1w6ts` | 1wall 6targets small | Static | FlatWall | Static | Semi | OneTap | SqrtAcc | 103.0 | local `.sce` |
| A | `static_1w6te` | 1wall6targets TE | Static | FlatWall | Static | Semi | OneTap | SqrtAcc | 103.0 | local `.sce` |
| A | `static_1w4ts` | 1w4ts | Static | FlatWall | Static | Semi | OneTap | SqrtAcc | 103.0 | 05a/05b spec |
| A | `static_1w2ts` | 1w2ts reload | Static | WideWall | Static | Semi | OneTap | ModifiedReload | 103.0 | 05a/05b spec |
| A | `static_ww5t` | VT ww5t S5 | Static | WideWall | Static | Semi | OneTap | ModifiedReload | 103.0 | 05a/05b spec |
| A | `dyn_pasu` | VT Pasu S5 | Dynamic | FlatWall | Diagonal | Semi | OneTap | SqrtAcc | 103.0 | 05a/05b spec |
| A | `dyn_popcorn` | POPCORN | Dynamic | OpenCylinder | ParabolicVarG | Semi | OneTap | ModifiedReload | 103.0 | local `.sce` |
| A | `dyn_bounceshot` | Bounceshot | Dynamic | OpenCylinder | ParabolicVarG | Semi | OneTap | SqrtAcc | 103.0 | 05a/05b spec |
| A | `lin_floating_heads` | Floating Heads | Linear | FlatWall | Linear | Semi | OneTap | ModifiedReload | 103.0 | 05a/05b spec |
| A | `smooth_smoothbot` | Smoothbot | Smooth | OpenCylinder | Arc3D | Auto | Invincible | TicksPct | 103.0 | 05a/05b spec |
| A | `smooth_controlsphere` | Controlsphere | Smooth | Dome3D | StrafeSmooth | Auto | Invincible | TicksPct | 103.0 | 05a/05b spec |
| A | `smooth_preciseorb` | PreciseOrb | Smooth | OpenCylinder | ParabolicVarG | Auto | Invincible | TicksPct | 103.0 | 05a/05b spec |
| A | `reac_cfs_inv` | Close Fast Strafes Inv | Reactive | FlatWall | StrafeInstant | Auto | Invincible | TicksPct | 103.0 | 05a/05b spec |
| A | `reac_cata_ic_fast` | Cata IC Fast Strafes | Reactive | OpenCylinder | StrafeInstant | Auto | Invincible | TicksPct | 103.0 | local `.sce` |
| A | `reac_cata_ic_long` | Cata IC Long Strafes | Reactive | OpenCylinder | StrafeSmooth | Auto | Invincible | TicksPct | 103.0 | local `.sce` |
| A | `ts_voxts` | voxTS | Switching | WideWall | StrafeSmooth | Auto | AutoTTK | KillsFrac | 103.0 | 05a/05b spec |
| B | `ts_psalmts` | psalmTS | Switching | WideWall | StrafeSmooth | Auto | AutoTTK (regen) | KillsFrac | 125.0 | 05a/05b spec |
| B | `ts_kints` | kinTS | Switching | Dome3D | Arc3D | Auto | AutoTTK | KillsFrac | 103.0 | 05a/05b spec |
| B | `ts_patts` | PatTargetSwitch | Switching | FlatWall | Linear | Auto | AutoTTK | KillsFrac | 103.0 | 05a/05b spec |
| B | `ts_devts` | devTS Goated NR | Switching | FlatWall | Static | Auto | AutoTTK | KillsFrac | 103.0 | 05a/05b spec |
| B | `tac_reflex_fair` | Reflex Flick - Fair | TacFPS | FlatWall | Static (TTL) | Semi | OneTap | Raw | 103.0 | local `.sce` |
| B | `tac_angle_holding` | Angle Holding | TacFPS | CornerPeek | Linear (TTL) | Semi | OneTap | Raw | 103.0 | 05a/05b spec |
| B | `tac_widow_hs` | Widow Headshot | TacFPS | CornerPeek | Linear | Semi | OneTap | Raw | 103.0 | 05a/05b spec |
| B | `mov_close_ls_dodge` | Close LS Dodge | Movement | OpenCylinder | StrafeSmooth | Auto | Invincible | TicksPct | 103.0 | 05a/05b spec |
| B | `mov_lg_duel` | LG Duel | Movement | OpenCylinder | StrafeInstant | Auto | AutoTTK | TicksPct | 103.0 | 05a/05b spec |
| C | `micro_pokeball_1w2ts` | Pokeball 1w2ts | Static | FlatWall | Static | Auto | AutoTTK | KillsFrac | 103.0 | 05a/05b spec |
| C | `micro_microflex` | Microflex | TacFPS | FlatWall | Static (TTL) | Semi | OneTap | Raw | 103.0 | 05a/05b spec |
| C | `micro_thin_gauntlet` | Thin Gauntlet | Smooth | FlatWall | StrafeSmooth | Auto | GauntletDecay | TicksPct | 103.0 | 05a/05b spec |
| C | `micro_syw` | SYW (Smooth Your Wrist) | Smooth | FlatWall | StrafeSmooth | Auto | Invincible | TicksPct | 103.0 | 05a/05b spec |
| C | `micro_clover_raw` | CloverRawControl | Reactive | FlatWall | StrafeSmooth | Auto | Invincible | TicksPct | 103.0 | 05a/05b spec |

## 3. Missing from Local KovaaK's

Wave A/B canonical Voltaic S5 / benchmark scenarios **not** present in the local KovaaK's folder (subscribe in Steam Workshop if exact `.sce` cross-checks are desired):

- **Static:** `1w4ts`, `1w2ts reload`, `VT ww5t S5`, `Pokeball Frenzy Auto 1w2ts` / `1w4ts`
- **Dynamic / Linear:** `VT Pasu S5`, `Bounceshot`, `Floating Heads` / `VT Floating Heads S5`, `Frogtagon`
- **Smooth / Control Tracking:** `Smoothbot`, `PreciseOrb` / `PGT`, `Controlsphere` / `VT Controlsphere S5`, `Thin Gauntlet` / `VT Snake Track S5`, `SYW`, `Ground Plaza`
- **Reactive Tracking:** `VT Aether S5` / `Air`, `Close Fast Strafes Invincible`, `Close Long Strafes Invincible`, `CloverRawControl`
- **Target Switching:** `PatTargetSwitch`, `voxTS`, `kinTS`, `devTS`, `bounceTS`, `skyTS`, `psalmTS`, `DotTS`, `EddieTS`, `DriftTS`, `FlyTS`, `ControlTS`, `PentaBounce`
- **Movement / TacFPS:** `Close LS Dodge`, `LG Duel`
