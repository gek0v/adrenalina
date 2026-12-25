# 00 — Resumen Ejecutivo y Hoja de Ruta (`adrenalina`)

Fecha: 2026-12-25  
Estado: **Fases 0–9 completadas — roadmap completo implementado y verificado (`adrenalina v0.1.0`)**

## Objetivo del Proyecto

Construir un entrenador de puntería para FPS en **Windows** escrito desde cero en **Blood `0.0.22`** (`adrenalina`), combinando:

1. **Ligereza y rigor crudo (estilo KovaaK's):** cero GC, latencia mínima determinista (`GetRawInputBuffer` + `QPC` + D3D11 flip-model), telemetría cruda sin pérdida (1000–8000 Hz) y contexto físico estricto.
2. **Diagnóstico e IA adaptativa (lo mejor de Aimlabs+):** estadísticas post-partida accionables (`RESULTS+`), coach adaptativo basado en cinemática real, generación procedural de `.admap` y calibración empírica de sensibilidad.
3. **Sistema exacto de sensibilidad (`cm/360`):** copia fiel desde cualquier FPS popular, futura calibración física de DPI real y escalado ADS con *Monitor Distance Matching*.

---

## Síntesis de los Documentos de Investigación

| Bloque | Documento | Conclusión Principal |
| :--- | :--- | :--- |
| **1. Plataforma y Motor** | [01-platform-and-engine.md](01-platform-and-engine.md) | Requisitos de latencia mínima, lectura por lotes Win32 `GetRawInputBuffer` + reloj `QPC` y rechazo de Web como motor principal para 1k–8kHz. |
| **2. Telemetría y ML** | [02-telemetry-and-ml.md](02-telemetry-and-ml.md) | Flujo crudo (`t_ns`, `dx`, `dy`, botones, cámara, blanco), métricas validadas (**RT/MT**, **submovimientos**, **overshoot/undershoot**, **SPARC**, **LDLJ**, **RMSE/lag**) e IA en 4 capas progresivas. |
| **3. Sensibilidad y `cm/360`** | [03-sensitivity-and-cm360.md](03-sensitivity-and-cm360.md) | Fórmula universal `cm/360 = 914.4 / (DPI * sens * yaw)`, tabla verificada multi-juego, **MDM (0% / 100%)** para ADS/FOV y calibración física de DPI real. |
| **4. Arquitectura Windows (Blood)** | [04-blood-windows-architecture.md](04-blood-windows-architecture.md) | Decisión cerrada: solo Windows, core puro en **Blood `0.0.22`** (`adrenalina`) + shim C Win32 mínimo (`GetRawInputBuffer`, `QPC`, D3D11/DXGI flip-model). |
| **5a. Escenarios (Clicking y Tracking)** | [05a-canonical-aim-scenarios-clicking-tracking.md](05a-canonical-aim-scenarios-clicking-tracking.md) | Catálogo canónico (*Static*, *Dynamic/Linear*, *Smooth/Control*, *Reactive*) con reglas Voltaic S5 (*parallel walls*, *wall repel*, *collision off*). |
| **5b. Escenarios (TS, Movement y `ScenarioSpec`)** | [05b-canonical-aim-scenarios-switching-movement.md](05b-canonical-aim-scenarios-switching-movement.md) | Catálogo de *Target Switching*, *Movement/Strafe/Dodge/TacFPS* y esquema declarativo. |
| **6. Comunidades, Rutinas y Autores** | [06-aim-communities-and-routines.md](06-aim-communities-and-routines.md) | Fuentes verificadas de Voltaic, Revosect, Aimer7/Tammas, Bardoz, Viscose, MattyOW, PureG, hnA, Minigod, West Proter, KovaaK's Wiki y Aimlabs. |
| **7. Fundamentos Científicos** | [07-aim-theory-and-science.md](07-aim-theory-and-science.md) | Traducción directa de Fitts, Woodworth/Meyer/Elliott, *Challenge Point*, *Contextual Interference*, *Deliberate Practice*, SPARC y *tension lockout*. |
| **8. Gap Analysis Aimlabs+ y KovaaK's** | [08-aimlabs-plus-and-kovaaks-gap-analysis.md](08-aimlabs-plus-and-kovaaks-gap-analysis.md) | Filtro explícito de producto: qué incluir (Discovery/adaptatividad, Sensitivity Finder empírico, Results+, datos crudos/contexto de KovaaK's) y qué excluir (juegos concretos, chat, cosméticos/créditos). |

---

## Arquitectura Actual y Objetivo

```mermaid
flowchart LR
    M["Raton 1k-8kHz"] --> RAW["Shim Win32 (GetRawInputBuffer + QPC)"]
    RAW --> SIM["Core Blood 0.0.22 + D3D11 Flip-Model"]
    MAPS["maps/*.admap + validate_maps.py"] --> SIM
    SENS["cm/360 + FOV (Futuro: DPI Calib + MDM)"] --> SIM
    SIM --> LOG["Telemetria .adraw (ADR1) + sessions.csv"]
    LOG --> FEAT["ml/features.py (SPARC, LDLJ, Lag, Fatiga)"]
    FEAT --> COACH["ml/coach_ml.py (Glicko-2-lite + UCB1)"]
    COACH --> GEN["Fase 7: Generador .admap + UI Coach"]
    GEN --> MAPS
```

**Ventaja clave sobre motores comerciales:** geometría 3D ligera, arranque nativo sin GC, timestamps `QPC` en cada muestra cruda, telemetría abierta local-first (`.adraw` + CSV) y un pipeline Python desacoplado del bucle crítico de render/input.

---

## Hoja de Ruta Real y Próximas Fases

### Completadas (Fases 0–5)
- **Fase 0 — Fundación e investigación (`DEC-001`..`DEC-006`):** `pstack`, layout Blood `0.0.22` (`adrenalina`), docs 00–07 y stack Windows cerrado.
- **Fase 1 — Core matemático (`sensitivity` + `kinematics`):** conversión exacta `cm/360`, descomposición de flicks, eficiencia de trayectoria y RMSE.
- **Fase 2 — Motor Win32/D3D11 y *Static Clicking* (`DEC-007`..`DEC-008`):** `GetRawInputBuffer`, `QPC`, D3D11 flip-model con `ALLOW_TEARING`, menú de ajustes, fullscreen sin bordes y limitador FPS pre-input de baja latencia.
- **Fase 3 — 4 Escenarios + Telemetría `.adraw` (`DEC-009`):** `1w6ts`, `Smoothbot`, `Reactive Strafes` y `PatTS`, tab `SCENARIOS`, tips Nivel 0 y grabación binaria sin `malloc` (10 MB + `sessions.csv`).
- **Fase 4 — Audio PCM + SPARC/LDLJ + ML Tier 1–2 (`DEC-010`..`DEC-012`):** `waveOut` PCM (SFX + música loop), `SPARC`/`LDLJ`/submovimientos en Blood y pipeline Python stdlib (`adraw_reader`, `features`, `coach_ml` con Glicko-2-lite + UCB1).
- **Fase 5 — `HISTORY`, BPM y `.admap` (`DEC-013`..`DEC-014`):** tab `HISTORY` (gráfico de barras, tabla, deltas `VS PREV`/`VS AVG`), selector hyperpop `120–200 BPM` y formato declarativo `maps/*.admap` ([MAP_FORMAT.md](../MAP_FORMAT.md)) con validador Python y CLI `--validate-map`.

### Fase 6 — Estadísticas `RESULTS+` y Vista Técnica Cruda (Aimlabs+ & KovaaK's)
- **Mapa direccional (8 octantes × 3 distancias):** micro (`<5°`), medio (`5–15°`) y largo (`>15°`) con precisión, `RT`, `MT`, overshoot/undershoot firmado, submovimientos, eficiencia y `SPARC` por sector (muñeca vs brazo).
- **Heatmap 2D, *edge tracking* y *click-while-moving*:** distribución `(along_path_deg, cross_path_deg)`, anillo exterior vs centro (*edge-tracking ratio* en tracking) y velocidad residual al hacer clic.
- **Score Potencial / Techo de Ritmo:** descomposición `RT + MT_balístico + MT_correctivo + Confirmación_clic` para estimar la ganancia real en KPM/score si se corrige el cuello de botella dominante.
- **Vista técnica cruda (estilo KovaaK's):** tabla por *trial*/disparo, **DPS efectivo y TTK real** en `switch` (`PatTS`), splits/rachas y exportación abierta (CSV por *trial* + Parquet/JSON opcional).
- **Comparación estricta por contexto (`context_key`):** anclar historial y deltas a `(map_id + hash, cm/360, dpi_calibrated, vfov)` y marcar rupturas visuales al cambiar mapa o sensibilidad.
- **Pantalla `RESULTS+` in-app:** resumen post-partida profundo sin sobrecargar el bucle de render.

### Fase 7 — Coach *Discovery* In-App y Generador Adaptativo `.admap`
- **Panel `COACH` nativo:** exponer ratings Glicko-2-lite, `RD`, prioridad UCB1 y diagnóstico de `ml/coach_ml.py` dentro de `adrenalina`.
- **Generador determinista de micro-drills `.admap`:** crear escenarios temporales en `maps/generated/` (siempre validados con `scripts/validate_maps.py`) orientados al defecto real (octante débil, overshoot largo, latencia reactiva, jitter en *smooth tracking*).
- **Micro-ciclo pedagógico (de *Academy*, sin vídeos):** `diagnóstico → por qué biomecánico (1–2 líneas) → tarea de 60–90 s → re-medición (delta)`.
- **Protocolo *cold-start*:** calibración inicial de 4–5 min (1 ronda corta por pilar) antes de emitir recomendaciones fuertes.

### Fase 8 — Sensitivity Finder Empírico, DPI Real y Progresión Agnóstica
- **Calibrador físico de DPI real:** asistente de 15 s con regla (`DPI_real = counts * 2.54 / D_cm`) como prerrequisito para eliminar desviación de sensor (±5%).
- **Sensitivity Finder doble modo (pasivo *Mouselabs* + A/B opcional):** monitor *rolling-window* (últimas ~100 sesiones, sin interrumpir el entrenamiento) y barrido A/B aleatorizado (`-12%`, base, `+12%`) optimizando `SPARC`, `LDLJ`, overshoot firmado, submovimientos, `ToT%` y fatiga Q4–Q1.
- **Guardarraíl anti-placebo + *training sens* temporal:** no sugerir cambios permanentes por 1 sesión ni por fatiga diaria (la deriva diaria se muestra como *readiness*, no como cambio de sens); añadir modo opcional de **sensibilidad temporal de entrenamiento** (*error augmentation* estilo RefleK's: subir 5–10 rondas si sobran overshoots, bajar si sobran undershoots, luego revertir).
- **MDM para ADS/FOV y curvas opcionales:** *Monitor Distance Matching* (`0%` focal length / `100%`) y soporte opcional de curvas estilo RawAccel etiquetadas en `session_meta`.
- **Rangos agnósticos (`Peak` / `Avg` / `Versatility`) y *hold-out benchmarks*:** además de Glicko-2-lite (`RD` bajo), mostrar techo (PB), consistencia media y equilibrio entre sub-habilidades (estilo `evxl.app`) con bloques `calentamiento → foco debilidad → benchmark fijo`.

### Fase 9 — Modelos Secuenciales (Nivel 3) y Ghost Replay
- **Entrenamiento local de secuencias:** evaluar `1D-CNN` / `TCN` / `GRU` sobre vectores de aceleración y ventanas crudas `[dx, dy, dt, err_yaw, err_pitch, tgt_vel, btn]` para overshoot/undershoot, tensión excesiva, *panic clicking* y fatiga temprana; explorar autoencoder + similitud coseno para recomendación cuando crezca el dataset.
- **Inferencia local exportada (ONNX INT8):** cuantizada para ejecutarse entre rondas o en offline (cero red y cero impacto en el frame loop).
- **Ghost replay / comparador de trayectorias:** superposición visual 2D/3D de intentos frente a PB o trayectoria ideal.

### Fase 10 (Backlog Futuro) — Modo Duelo Zero-Server (Asíncrono + Direct P2P)
- **Nivel A — Duelo asíncrono por *seed* determinista (cero red):** ambos jugadores corren exactamente los mismos spawns con `(map_id + hash, seed, difficulty)` y comparten un reto corto (`.aduel` / código pegable con score, TTK y `ghost` compacto); el rival juega en tiempo real contra el *ghost* del oponente (mira + barra de score/delta en vivo).
- **Nivel B — Duelo en vivo *Direct P2P / LAN* (sin servidores propios):** shim WinSock2 UDP mínimo enviando solo paquetes ligeros de estado (`~24 B @ 30–60 Hz`: `t_ms, score, cam_yaw, cam_pitch, target_id, hit_event`) con *hitreg* local sobre la misma `seed` (cero lag en tu input). Funciona directo en LAN o sobre malla privada tipo Tailscale/ZeroTier, con intercambio manual de código de sesión si se juega por internet.
- **Invariante:** mantiene `adrenalina` 100% *local-first* (sin cuentas, sin matchmaking, sin servidores dedicados ni costes de hosting).

### Fase 11 (Backlog Futuro) — Movimiento de Jugador y Escenarios 3D
- **Controlador FPS ligero (opt-in por `.admap`):** `WASD` + aceleración/fricción configurable, *counter-strafe*, salto/agacharse y colisiones AABB simples — manteniendo la cámara fija como modo por defecto para escenarios puros de ratón.
- **Nuevos arquetipos de entrenamiento:** *Strafe Aiming* (mirror/anti-mirror tracking), *Dodge Tracking*, *Movement Clicking* y *angle clearing / peeking* (reutilizando [05b-canonical-aim-scenarios-switching-movement.md](05b-canonical-aim-scenarios-switching-movement.md)).
- **Extensión `.admap` v2 (para comunidad y agentes IA):** añadir bloques opcionales `player_move=0|1`, `move_speed`, `friction`, `jump_vel`, `gravity` y geometría paramétrica ligera (paredes, columnas, cobertura y zonas de spawn), validada por `scripts/validate_maps.py`.
- **Telemetría extendida:** incluir `(pos_x, pos_z, vel_x, vel_z, move_flags)` para diagnosticar *dead-zone* / precisión al frenar (*counter-strafe timing*) y sincronización movimiento+mira.

### Fase 12 (Backlog Futuro) — Alternativa `Micro` Propia para los 4 Pilares
- **Separar `Micro` de `HARD`:** crear una variante **`Micro`** dedicada (mucho más pequeña que el actual `0.72×` de `HARD`, con pared compacta y radios finos tipo `0.25–0.35`, sin mezclar `BEST`/historial con `Standard`).
- **Paridad en los 4 pilares:** *Static Micro* (`1w6ts Micro`), *Smooth Micro* (micro-tracking de dedos/muñeca), *Reactive Micro* (reversas cortas de baja amplitud) y *Switch Micro* (cluster cerrado de cambios `<5°`).
- **Alineación con telemetría:** atacar directamente el cuello de botella `micro <5°` detectado en `RESULTS+` con rankings y ratings independientes.

### Fase 13 (Backlog Futuro) — Eficiencia de Pathing y Selección Óptima de Objetivo
- **Selección óptima (`0 | 1`):** en el instante inicial de cada flick (escenarios multi-blanco como `1w6ts` y `PatTS`), registrar `optimal_choice = (elegido == más_cercano)` y `choice_waste_deg = dist_elegido - dist_más_cercano`.
- **Desviación frente a la línea recta ideal:** calcular `rms_perp_dev_deg`, `max_perp_dev_deg`, `path_excess_deg = path_real - dist_recta` y `optimal_ratio = path_real / dist_más_cercano` (`1.00` = elección y trazo perfectos).
- **Visualización en Replay (`AIM vs TARGET`):** dibujar la línea recta óptima al blanco elegido (y referencia tenue al blanco más cercano cuando `optimal_choice == 0`) junto a la trayectoria real para detectar arcos y saltos innecesarios.

---

## Alcance Explícitamente Excluido (por Decisión de Producto)

Para evitar diluir foco frente a suites comerciales (ver [08-aimlabs-plus-and-kovaaks-gap-analysis.md](08-aimlabs-plus-and-kovaaks-gap-analysis.md)):

- **NO** paquetes/mapas 1:1 específicos de un juego (p. ej. *VALORANT Training Center* o vinculación de cuentas Riot/Steam).
- **NO** planes de entrenamiento ligados a un título concreto, misiones diarias ni economías tipo *Aim Credits*.
- **NO** catálogo de cursos/vídeos de creadores (*Academy/Proguides*).
- **NO** chat comunitario, servidores en la nube, tienda, *skins* ni *Battlepass*.
- **NO** métricas duplicadas sin base cinemática vendidas como "KPIs exclusivos".
