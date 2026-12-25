<p align="center">
  <img src="assets/banner.png" alt="adrenalina — Entrenador de puntería para FPS en Windows escrito en Blood 0.0.22" width="100%" />
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-MIT-42f0a0?style=flat-square" alt="Licencia MIT" /></a>
  <img src="https://img.shields.io/badge/plataforma-Windows%2010%2F11-38d6ff?style=flat-square" alt="Windows 10/11" />
  <img src="https://img.shields.io/badge/lenguaje-Blood%200.0.22-ff6b5c?style=flat-square" alt="Blood 0.0.22" />
  <img src="https://img.shields.io/badge/ML-Python%20stdlib-ffbd38?style=flat-square" alt="Python stdlib ML" />
  <img src="https://img.shields.io/badge/estado-Fase%205%20%28v0.1.0%29-c27aff?style=flat-square" alt="Fase 5 v0.1.0" />
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>Español</strong> · <a href="BRAND.md">Identidad visual</a> · <a href="docs/MAP_FORMAT.md">Formato .admap</a> · <a href="CONTRIBUTING.md">Contribuir</a>
</p>

---

**adrenalina** es un entrenador de puntería para FPS en **Windows**, de código abierto y **100% local**, escrito desde cero en **Blood `0.0.22`** con un shim mínimo en C para Win32 / D3D11.

Sin recolector de basura (cero GC). Sin navegador embebido. Sin cuentas, sin telemetría en la nube, sin anuncios y sin drivers de kernel. Solo lectura cruda de ratón a `1000–8000 Hz` con reloj monotónico `QPC`, interfaz pixel art nítida, conversión exacta `cm/360` entre juegos, diagnóstico cinemático (`SPARC` / `LDLJ`) y un coach adaptativo de ML offline.

<p align="center">
  <img src="assets/demo.gif" alt="Demostración fluida nativa de adrenalina en los 4 escenarios" width="760" />
  <br />
  <sub>Recorrido completo 1280×720 a 60 FPS: <a href="assets/demo.mp4">assets/demo.mp4</a> · Grabado nativamente con <code>adrenalina.exe --demo-mute</code></sub>
</p>

---

## ¿Por qué adrenalina?

- **Motor ligero de baja latencia:** Swapchain D3D11 flip-model (`ALLOW_TEARING`), limitador FPS pre-input de baja latencia, pantalla completa sin bordes y lectura por lotes Win32 `GetRawInputBuffer` con timestamps `QueryPerformanceCounter`.
- **Sensibilidad y FOV exactos:** Fórmula universal `cm/360 = 914.4 / (DPI * sens * yaw)` para **Valorant, CS2, Apex Legends, Overwatch 2, Call of Duty, Rainbow Six Siege y Fortnite**, conversión HFOV/VFOV y *Monitor Distance Matching* (`MDM`).
- **4 escenarios canónicos:** `1w6ts` (Static Clicking), `Smoothbot` (Smooth Tracking), `Reactive Strafes` (Reactive Tracking) y `PatTS` (Target Switching) con dificultades `EASY` / `MED` / `HARD`.
- **Cinemática científica y telemetría `.adraw`:** Grabación binaria sin asignaciones dinámicas (`ADR1`, buffer de 10 MB + `sessions.csv`) con **SPARC**, **LDLJ**, overshoot/undershoot, RMSE/lag bias de tracking y deriva de fatiga Q4 vs Q1.
- **Coach ML adaptativo offline (`ml/`):** Pipeline en Python 3 puro (solo stdlib, cero dependencias obligatorias) con ratings **Glicko-2-lite** por pilar y bandido contextual **UCB1**.
- **Escenarios comunitarios `.admap`:** Archivos UTF-8 `key=value` en `maps/`, validables offline con `scripts/validate_maps.py` o `--validate-map`.
- **Audio procedural y estética pixel art:** SFX `waveOut` PCM sin bloqueos, música electrónica en bucle (`120–200 BPM`) y fuente bitmap `8x8` pixel-snapped con temas, colores, acentos de UI y mirillas personalizables.

---

## Capturas

| Escenarios | Sensibilidad y FOV |
| :---: | :---: |
| ![Pestaña Scenarios](assets/screenshots/02-scenarios.png) | ![Pestaña Sens & FOV](assets/screenshots/03-sens-fov.png) |

| Visuales y Mirilla | Historial de Sesiones |
| :---: | :---: |
| ![Pestaña Visuals](assets/screenshots/04-visuals.png) | ![Pestaña History](assets/screenshots/05-history.png) |

---

## Inicio Rápido

### Requisitos
- **Windows 10/11** (64 bits) con GPU compatible con Direct3D 11
- Compilador **Blood `0.0.22`** (`blood`) en `PATH`
- **Python 3.12+** (solo biblioteca estándar)

### Compilar y Ejecutar

```powershell
git clone https://github.com/gek0v/adrenalina.git
cd adrenalina

# Activar hooks de pre-commit del repo
git config core.hooksPath .githooks

# Gate completo (verificación estática + tests Python/Blood + build)
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope full

# Ejecutar adrenalina
.\build\adrenalina.exe
```

### Controles

| Tecla / Entrada | Acción |
| --- | --- |
| `Space` / `LMB` | Iniciar ronda (cuenta atrás `3-2-1`) / disparar o trackear |
| `ESC` | Abrir / cerrar menú de ajustes |
| `R` | Reiniciar ronda actual |
| `F1` | Mostrar / ocultar HUD de FPS, frametime y Hz |
| `F2` | Guardar configuración (`adrenalina_config.cfg`) |
| `F3` | Cambiar al siguiente escenario |
| `F11` | Alternar pantalla completa sin bordes |

### Flags de Línea de Comandos

- `--menu` — Abre directamente en `SENS & FOV`
- `--tab-visuals` — Abre en `VISUALS`
- `--tab-debug` — Abre en `SYSTEM` (diagnóstico)
- `--tab-scenarios` — Abre en `SCENARIOS`
- `--tab-history` — Abre en `HISTORY`
- `--validate-map <ruta>` — Valida un archivo `.admap` v1
- `--demo` / `--demo-mute` — Ejecuta la demo nativa fluida (minimum-jerk, 100% precisión) en los 4 escenarios
- `--cli` — Imprime el resumen de verificación matemática de sensibilidad y cinemática

---

## Coach ML Offline (`ml/`)

```powershell
# Recomendación legible en consola
python ml/coach_ml.py --sessions data/sessions

# Salida estructurada JSON
python ml/coach_ml.py --sessions data/sessions --json

# Tests del pipeline ML
python -m unittest discover -s tests -p "test_ml_pipeline.py" -v
```

Consulta la especificación binaria completa de `.adraw` v1 (`ADR1`) en [ml/README.md](ml/README.md).

---

## Escenarios Comunitarios (`.admap`)

Los escenarios se definen en archivos planos UTF-8 bajo `maps/`. Incluye los mapas base `1w6ts_micro.admap`, `smooth_wide.admap`, `reactive_fast.admap` y `patts_cluster.admap`.

```powershell
python scripts/validate_maps.py maps/1w6ts_micro.admap
.\build\adrenalina.exe --validate-map maps/1w6ts_micro.admap
```

Lee la especificación completa y las fórmulas angulares en [docs/MAP_FORMAT.md](docs/MAP_FORMAT.md).

---

## Hoja de Ruta

- **Fases 0–5 (Completadas):** Core matemático, motor Win32/D3D11 flip-model, 4 escenarios canónicos, telemetría `.adraw` v1, audio `waveOut` PCM + BPM loop, `SPARC`/`LDLJ`, coach ML Tier 1–2, pestaña `HISTORY` y formato `.admap` v1.
- **Fase 6 (`RESULTS+` y vista técnica cruda):** 8 octantes × 3 distancias, heatmap 2D, *edge tracking*, *click-while-moving*, DPS/TTK efectivo, comparación por `context_key` y exportación CSV por *trial*.
- **Fase 7 (Coach in-app y generador `.admap`):** Panel `COACH` nativo, calibración *cold-start* de 4–5 min y generación automática validada de micro-drills.
- **Fase 8 (Sensitivity Finder y progresión):** Calibrador físico de DPI real, monitor pasivo + barrido A/B, sensibilidad temporal de entrenamiento, MDM ADS y progresión agnóstica (`Peak` / `Avg` / `Versatility`).
- **Fase 9 (Modelos secuenciales y Ghost Replay):** `1D-CNN` / `TCN` / `GRU` exportados a ONNX local y comparador visual de trayectorias.

---

## Documentación e Investigación

- [BRAND.md](BRAND.md) — Guía visual, logo pixel art, paleta y activos
- [CONTRIBUTING.md](CONTRIBUTING.md) — Cómo contribuir código, docs y mapas `.admap`
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — Código de conducta (Contributor Covenant v2.1)
- [SECURITY.md](SECURITY.md) — Política de seguridad local-first y reporte responsable
- [CHANGELOG.md](CHANGELOG.md) — Historial de cambios por fases
- [agents/decisions.tsv](agents/decisions.tsv) — Registro de decisiones arquitectónicas
- Investigación profunda: [00 Resumen](docs/research/00-overview-and-roadmap.md) · [01 Motor](docs/research/01-platform-and-engine.md) · [02 Telemetría y ML](docs/research/02-telemetry-and-ml.md) · [03 Sensibilidad](docs/research/03-sensitivity-and-cm360.md) · [04 Arquitectura Blood](docs/research/04-blood-windows-architecture.md) · [05a Clicking/Tracking](docs/research/05a-canonical-aim-scenarios-clicking-tracking.md) · [05b Switching/Movement](docs/research/05b-canonical-aim-scenarios-switching-movement.md) · [06 Comunidades](docs/research/06-aim-communities-and-routines.md) · [07 Ciencia](docs/research/07-aim-theory-and-science.md) · [08 Gap Analysis](docs/research/08-aimlabs-plus-and-kovaaks-gap-analysis.md)

---

## Licencia

Publicado bajo **[Licencia MIT](LICENSE)** — libre para usar, estudiar, modificar y compartir con todo el mundo.
