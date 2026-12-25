# 00 — Resumen Ejecutivo y Hoja de Ruta (`aim-coach-ml`)

Fecha: 2026-12-25  
Estado: **Investigación técnica inicial completada (pre-implementación)**

## Objetivo del Proyecto

Construir un entrenador de puntería para FPS inspirado en **KovaaK's** y **Aim Lab**, con tres pilares diferenciadores:

1. **Telemetría cinemática completa** de cada movimiento de ratón (alta frecuencia, 1000–8000 Hz) y del estado exacto de cada blanco.
2. **Entrenamiento guiado por ML/IA** que diagnostique defectos concretos (overshoot, micro-correcciones lentas, retardo de fase en tracking, asimetría muñeca/brazo, fatiga) y adapte automáticamente los escenarios para aprovechar al máximo cada minuto.
3. **Sistema exacto de sensibilidad (`cm/360`)** que permita copiar la sensibilidad real de cualquier FPS popular, compensar desviación de DPI y escalar miras/ADS con *Monitor Distance Matching*.

---

## Síntesis de los 3 Bloques de Investigación

| Bloque | Documento | Conclusión Principal |
| :--- | :--- | :--- |
| **1. Cómo hacerlo (Plataforma / Motor)** | [01-platform-and-engine.md](01-platform-and-engine.md) | **Recomendación principal: Motor propio ligero en Rust (`SDL3` + `wgpu`)** para Windows/Linux, con lectura por lotes Win32 `GetRawInputBuffer` + reloj `QPC` y cero overhead de GC/hilos intermedios. **Alternativa más rápida para MVP:** **Godot 4** (con `use_accumulated_input = false`). La **Web** sirve como *companion* / dashboard / mini-demo, no como motor principal si quieres fidelidad real de 1000–8000 Hz. |
| **2. Qué medir y cómo usar ML** | [02-telemetry-and-ml.md](02-telemetry-and-ml.md) | Guardar el flujo crudo (`t_ns`, `dx`, `dy`, botones, pose del blanco, pose de cámara, frame present) en formato binario compacto (exportable a Parquet/Arrow). Extraer métricas validadas científicamente (**RT/MT**, **submovimientos**, **overshoot/undershoot**, **SPARC** de Balasubramanian, **Jerk adimensional**, **RMSE de tracking dividido en lag y ganancia**). Plantear la IA en **4 capas progresivas** (diagnóstico determinista → IRT/Glicko + clustering → bandits contextuales / *Challenge Point* → modelos secuenciales ONNX locales). |
| **3. Sensibilidad y `cm/360`** | [03-sensitivity-and-cm360.md](03-sensitivity-and-cm360.md) | Fórmula universal exacta `cm/360 = 914.4 / (DPI * sens * yaw)`. Tabla verificada para Valorant, CS2, Apex, Overwatch 2, Call of Duty, Rainbow Six Siege (incl. `MouseSensitivityMultiplierUnit`) y Fortnite. Añadir **MDM (0% Focal Length / 100%)** para ADS/FOV y una prueba física de calibración de DPI real. |
| **4. Arquitectura Windows (Blood)** | [04-blood-windows-architecture.md](04-blood-windows-architecture.md) | Decisión cerrada: solo Windows, core puro en **Blood `0.0.22`** (`adrenalina`) + shim C Win32 mínimo (`GetRawInputBuffer`, `QPC`, D3D11/DXGI flip-model). |
| **5a. Escenarios (Clicking y Tracking)** | [05a-canonical-aim-scenarios-clicking-tracking.md](05a-canonical-aim-scenarios-clicking-tracking.md) | Catálogo canónico (*Static*, *Dynamic/Linear*, *Smooth/Control*, *Reactive*) con reglas Voltaic S5 (*parallel walls*, *wall repel*, *reload modificado*, *collision off*, *gauntlet*), especificaciones de réplica y enlaces verificados. |
| **5b. Escenarios (TS, Movement y `ScenarioSpec`)** | [05b-canonical-aim-scenarios-switching-movement.md](05b-canonical-aim-scenarios-switching-movement.md) | Catálogo de *Target Switching*, *Movement/Strafe/Dodge/TacFPS*, esquema declarativo `ScenarioSpec` en Blood y orden prioritario de implementación (Fase 2 → 3). |
| **6. Comunidades, Rutinas y Autores** | [06-aim-communities-and-routines.md](06-aim-communities-and-routines.md) | Fuentes verificadas de Voltaic, Revosect (comparativa vs VT), Aimer7/Tammas, Bardoz, Viscose, MattyOW, PureG, hnA TacFPS, Minigod, West Proter, KovaaK's Wiki y Aimlabs, con reglas accionables para `adrenalina`. |
| **7. Fundamentos Científicos** | [07-aim-theory-and-science.md](07-aim-theory-and-science.md) | Traducción directa de Fitts (1954), Woodworth/Meyer/Elliott, *Challenge Point* (2004), *Contextual Interference* (1979), *Deliberate Practice* (1993), SPARC y *tension lockout* a heurísticas y currículo adaptativo. |

---

## Arquitectura Objetivo Recomendada (Visión)

```mermaid
flowchart LR
    M["Raton 1k-8kHz"] --> RAW["Hilo Input Nativo (GetRawInputBuffer + QPC)"]
    RAW --> RING["Ring Buffer Lock-Free"]
    RING --> SIM["Core 3D + Escenarios (Rust + wgpu / SDL3)"]
    RING --> LOG["Logger Binario -> Parquet/Arrow (local-first)"]
    SENS["Motor Sensibilidad (cm/360 + MDM + Calibrador DPI)"] --> SIM
    LOG --> FEAT["Extractor Cinematico (SPARC, Submov, Overshoot, Lag)"]
    FEAT --> ML["Pipeline ML (Python train -> ONNX local via ort)"]
    ML --> COACH["Planificador Curricular (Bandit / IRT / Defect Report)"]
    COACH --> SIM
```

**Por qué encaja con un proyecto personal ambicioso:**
- Un aim trainer requiere **geometría 3D muy simple** (esferas, cápsulas, planos, retícula, shaders limpios de alto contraste), por lo que **NO necesitas** los 100 GB de subsistemas pesados de Unreal Engine 5.
- A cambio, necesitas **lo que los motores comerciales esconden**: latencia mínima determinista, timestamps de microsegundos en cada paquete de ratón, export limpio de telemetría e integración directa con pipelines ML.
- El **stack Python (offline/entrenamiento)** + **ONNX Runtime local (`ort` en Rust)** te da lo mejor de ambos mundos: ecosistema ML estándar (scikit-learn, PyTorch, Polars, DuckDB) e inferencia instantánea sin nube y sin latencia en el juego.

---

## Hoja de Ruta Propuesta por Fases

### Fase 0 — Decisiones y Fundación (Actual)
- Elegir plataforma final (**Rust + `SDL3`/`wgpu`** vs **Godot 4** vs **Unity**).
- Definir juegos prioritarios para el conversor de sensibilidad y nombre definitivo del proyecto.

### Fase 1 — Vertical Slice Jugable + Telemetría Real (MVP Core)
- Ventana, `SDL3` relative raw mode / `GetRawInputBuffer` + `QPC`, cámara FPS con fórmula `cm/360` exacta y conversor multi-juego.
- 3 escenarios canónicos (1 por pilar Voltaic): *Static Clicking*, *Smooth/Reactive Tracking*, *Target Switching*.
- Logger de sesiones a disco (SQLite metadatos + binario/Parquet eventos crudos) + reproductor/gráficas básicas de trayectoria y perfil de velocidad.

### Fase 2 — Motor Cinemático + Diagnóstico Determinista (Nivel 0)
- Segmentación automática de cada flick en **RT → submovimiento primario → submovimientos correctivos → click**.
- Cálculo de overshoot/undershoot con signo, **SPARC**, jerk adimensional, lag de fase en tracking y error direccional (izquierda/derecha/diagonal/arriba/abajo).
- Dashboard local con informe de defectos tras cada sesión y evolución temporal.

### Fase 3 — Personalización Inteligente y Currículo Adaptativo (Nivel 1 y 2)
- Estimación de habilidad latente por sub-habilidad (tipo **IRT / Glicko-2**).
- *Dynamic Difficulty Adjustment* (DDA) paramétrico (tamaño, distancia, velocidad, strafe) para mantener al usuario en su *zona de desarrollo próximo* (*Challenge Point Framework*).
- *Contextual Bandit* que selecciona el siguiente micro-bloque (60–90 s) priorizando la mayor mejora marginal esperada por minuto.
- Módulo opcional de *variabilidad controlada de sensibilidad* (basado en *contextual interference*) solo para usuarios ya consolidados.

### Fase 4 — Modelos Secuenciales y Pulido Pro (Nivel 3)
- Recopilación de dataset propio (o sesiones etiquetadas) para entrenar `1D-CNN` / `TCN` / `Transformer` ligero exportado a ONNX.
- Clasificación automática de micro-patrones (tensión excesiva, *flick-stop* inestable, *panic clicking*, caída de rendimiento por fatiga).
- Soporte opcional de curvas tipo **RawAccel**, calibrador de desviación real de DPI y comparador de sesiones / ghost replay.

---

## Decisiones Pendientes del Usuario

Antes de arrancar la implementación en código, conviene decidir:

1. **Motor / Stack:** ¿Vamos a por **Rust (`SDL3` + `wgpu` + Win32 Raw Input)** (máximo control y mínima latencia), **Godot 4** (prototipo más rápido), o **Web primero** (máxima accesibilidad pero con limitaciones de input real)?
2. **Sistema operativo objetivo:** ¿Solo Windows primero (donde vive el 95%+ de FPS competitivos) o multiplataforma Windows + Linux desde el día 1?
3. **Nombre definitivo del proyecto:** Actualmente creado como `aim-coach-ml`.
4. **Entrenamiento local vs cuenta/nube:** La recomendación inicial es **100% local-first** (privacidad y cero costes de servidor), con exportación opcional para entrenar modelos globales en el futuro.
