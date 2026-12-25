# Brand Identity & Visual Guidelines — adrenalina

> Official brand kit for **adrenalina**, the open-source pixel-art FPS aim trainer built in Blood `0.0.22`.

<p align="center">
  <img src="assets/logo-256.png" width="160" alt="adrenalina pixel-art emblem" style="image-rendering: pixelated;" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="assets/icon-badge-256.png" width="160" alt="adrenalina app icon badge" style="image-rendering: pixelated;" />
</p>

## Concept

The **adrenalina** mark depicts a **cel-shaded pixel-art cyan target sphere** (matching the default in-game D3D11 sphere target) pierced diagonally into its exact center by a **pixel-art syringe filled with glowing coral-red adrenaline serum**.

- **Why pixel art?** Every UI widget, crosshair, border, and glyph in `adrenalina` is rendered on a crisp, pixel-snapped `8x8` bitmap grid (`ffi/ui_font.h`). The brand mark uses the exact same sharp, anti-alias-free visual language.
- **Name capitalization:** Always write **`adrenalina`** in lowercase in prose and docs; **`ADRENALINA`** is reserved for the uppercase pixel wordmark inside the UI and banner.

## Color Palette

All brand colors are derived directly from `src/config.blood` and the emblem's cyan/coral contrast ramp:

| Role | Hex | Usage |
| --- | --- | --- |
| **Obsidian Sky** | `#0a0b0e` | Primary background & banner frame |
| **Arena Wall** | `#12151a` | Panel & wall surface |
| **Tactical Grid** | `#27303d` | Major grid lines & dividers |
| **Target Cyan** | `#24e0f5` | Primary sphere tone & default target color |
| **UI Accent Cyan** | `#38d6ff` | Active borders, wordmark gradient, links |
| **Adrenaline Coral** | `#ff4e38` | Syringe serum, impact glow, primary accent contrast |
| **Serum Highlight** | `#ff7648` | Warm highlight on syringe barrel & droplets |
| **HUD Emerald** | `#42f0a0` | Personal best bars, positive deltas, OK status |
| **Coach Amber** | `#ffbd38` | Warnings, ML tips, difficulty accents |
| **Accent Violet** | `#c27aff` | Secondary badge accent |
| **HUD Bone White** | `#f5fbff` | Primary bitmap text & specular glints |

## Typography

- **Primary display & UI font:** Built-in `AD_FONT_8X8` bitmap font ([ffi/ui_font.h](ffi/ui_font.h)), covering ASCII `32..126` with nearest-neighbor scaling only.
- **Never** apply bilinear blurring or smooth drop shadows when scaling pixel-art assets — always use `image-rendering: pixelated` (CSS/SVG) or nearest-neighbor resampling.

## Asset Inventory

| File | Format / Size | Intended Use |
| --- | --- | --- |
| `assets/icon.svg` | Pixelated SVG (`128x128` viewBox) | GitHub favicon, web embeds, crisp scalable badge |
| `assets/logo-emblem.svg` | Pixelated SVG (transparent) | Transparent overlays, dark/light docs |
| `assets/logo-128.png` / `256` / `512` | Transparent RGBA PNG | README header, Discord, social cards |
| `assets/icon-badge-256.png` / `512` | Rounded-square RGBA PNG | App store / launcher / avatar icon |
| `assets/adrenalina.ico` | Multi-size Windows ICO (`16`–`256` px) | Windows executable, shortcut & taskbar icon |
| `assets/banner.png` | PNG (`1280x440`) | GitHub README hero & social preview image |
| `assets/preview.gif` | Animated GIF (`800x450`) | Quick visual tour of the live UI |
| `assets/screenshots/*.png` | PNG (`1280x720`) | Actual in-app captures for docs & releases |

## Usage Guidelines

- Do keep clear space around the emblem (minimum padding of ~15% of the icon width).
- Do scale PNG/ICO assets with nearest-neighbor filtering to preserve crisp pixel edges.
- Do not stretch, blur, add glossy 3D effects, or recolor the adrenaline serum to match unrelated brands.
- All brand assets are open source and released under the repository's [MIT License](LICENSE).
