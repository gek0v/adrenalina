# 08 — Análisis de Brechas: Aimlabs Plus y KovaaK's vs `adrenalina`

Fecha: 2026-12-25  
Estado: **Integrado en hoja de ruta (Fases 6–9)**  
Criterio de producto (cerrado por el usuario): **ignorar contenido específico por juego, comunidad de pago, cosméticos y monetización**; centrarse en **IA adaptativa, estadísticas profundas y rigor de datos crudos**.

---

## 1. Matriz de Evaluación — Aimlabs Plus (8 funciones)

Nota de contexto (2026): tras *Aimlabs 2.0*, los planes base (*flicking*, *tracking*, *switching*) pasaron a ser gratuitos y la capa de pago se concentró en IA, calibración de sensibilidad, estadísticas avanzadas y ecosistemas específicos por juego.

| # | Función de Aimlabs Plus | Decisión | Estado actual en `adrenalina` | Brecha real / Qué añadir |
| :-: | :--- | :---: | :--- | :--- |
| **1** | **Discovery (Coach de IA) y tareas adaptativas** | **IN** (prioridad alta) | Tier 1–2 offline en [coach_ml.py](../../ml/coach_ml.py) (Glicko-2-lite + UCB1 + penalización por repetición) y tips Nivel 0 in-game | Integrar el coach en UI nativa (`COACH`), flujo *cold-start* de 4–5 min y **generador determinista de `.admap`** validado con `validate_maps.py` para atacar defectos exactos (octante, distancia, velocidad, latencia reactiva). |
| **2** | **Sensitivity Finder 2.0 / Mouselabs (2025)** | **IN** (prioridad alta) | Fórmula exacta `cm/360` + FOV ([sensitivity.blood](../../src/sensitivity.blood)) y notas *read-only* básicas en `coach_ml.py` | **Doble modo:** (a) **monitor pasivo *rolling-window*** estilo *Mouselabs* (últimas ~100 sesiones, sin interrumpir), (b) **protocolo A/B opcional** (`-12%`, base, `+12%`). Guardarraíl anti-placebo multi-día (evitar los vaivenes de *USF*), prerrequisito de **calibrador físico de DPI**, MDM para ADS y **sensibilidad temporal de entrenamiento** (*error augmentation* estilo RefleK's). |
| **3** | **VALORANT Training Center / vinculación Riot** | **OUT** | Fuera de alcance (solo preset matemático `cm/360` + FOV) | **Ignorar.** Mantener `adrenalina` agnóstico al juego (transferencia motora pura, sin mapas 1:1 ni vinculación de cuentas). |
| **4** | **Training Programs y planes por juego + misiones/créditos** | **PARCIAL** | Ratings internos Glicko-2-lite (`1500 ± RD`) por pilar en `coach_ml.py` | **Excluir** planes por juego, misiones diarias y *Aim Credits*. **Rescatar** únicamente la **progresión por rangos agnósticos** (acotada por `RD` bajo) y **playlists por bloques** (calentamiento / foco debilidad / *hold-out benchmark*). |
| **5** | **Academy / Proguides (formación guiada)** | **PARCIAL** | Tips cortos Nivel 0 in-game y rationale textual en `coach_ml.py` | **Excluir** catálogo de vídeos/cursos de creadores. **Rescatar** el **micro-ciclo pedagógico corto**: `diagnóstico → explicación breve → tarea específica → re-medición (delta)`. |
| **6** | **Análisis avanzado / Results+** | **IN** (prioridad alta) | `SPARC`, `LDLJ`, overshoot/undershoot, `ToT%`, `RMSE`, `lag bias`, `reactive latency` y fatiga Q4–Q1 en [features.py](../../ml/features.py); tab `HISTORY` con barras y `VS PREV`/`VS AVG` | En [aimlabs.com/aimlabs](https://aimlabs.com/aimlabs) listan 8 métricas: *Pace*, *Underflicks & Overflicks*, *Smoothness*, *Shot timing*, *Flicks direction*, *Path efficiency*, *Predictions* y **Edge tracking**. Añadir **8 octantes × 3 distancias**, **heatmap 2D** (`along/cross-path`), *click-while-moving*, **edge-tracking ratio** (borde vs centro), **Score Potencial** y vista `RESULTS+` in-app. |
| **7** | **Chat de Aimlabs+** | **OUT** | Ninguno (app 100% *local-first*) | **Ignorar.** Sin servidores, sin cuentas ni ruido social. |
| **8** | **Ventajas en tienda (50% dto., skins, Battlepass)** | **OUT** | Ninguno | **Ignorar.** Sin cosméticos, monedas ni monetización. |

---

## 2. Qué Incorporar de KovaaK's (y qué NO es "exclusivo")

No existe un KPI matemático exclusivo de KovaaK's que otro entrenador no pueda calcular: la diferencia práctica está en **exposición de datos crudos, granularidad por evento, fidelidad de contexto físico y huella local de la aplicación**.

| Aspecto señalado en KovaaK's | Lectura para `adrenalina` | Acción en hoja de ruta |
| :--- | :--- | :--- |
| **Telemetría de combate/daño y lectura cruda menos "filtrada"** | Aimlabs resume en paneles; muchos jugadores avanzados necesitan inspeccionar datos sin suavizar ni ocultar. | Ofrecer **doble capa** en post-partida: resumen guiado (`RESULTS+`) + **vista técnica cruda** por *trial*/disparo, **DPS efectivo / TTK real** en *Target Switching* (`PatTS`), splits/rachas y exportación abierta (`.adraw` + CSV por *trial* + Parquet/JSON opcional). |
| **Fidelidad del contexto y escenarios de nicho** | *"Un número solo es comparable si el escenario replica bien el problema."* Mezclar configs invalida diagnósticos. | Etiquetar y agrupar cada métrica y curva histórica por **hash/parámetros exactos de `.admap`**, `cm/360`, DPI, FOV y física. Prohibir comparar silenciosamente sesiones con cambios de mapa o sensibilidad. |
| **Consistencia local y menor "ruido" de app** | Ya es una ventaja estructural de `adrenalina` (Blood `0.0.22` + shim Win32/D3D11 flip-model, cero GC, sin bloat de navegador). | Mantener como **invariante de arquitectura**: cero ML pesado ni I/O bloqueante en el bucle crítico de input/render; todo análisis pesado corre entre rondas o en el pipeline offline `ml/`. |
| **"KPIs exclusivos" de diagnóstico puro** | Falso mito: ambos giran sobre precisión, RT, overshoot/undershoot y tendencias. | **No duplicar métricas por marketing.** Priorizar métricas biomecánicamente fundamentadas (`SPARC`, `LDLJ`, submovimientos, fase/lag, 8 octantes, fatiga Q4–Q1) — ver [02-telemetry-and-ml.md](02-telemetry-and-ml.md) y [07-aim-theory-and-science.md](07-aim-theory-and-science.md). |

---

## 3. Especificación de los 5 Módulos Derivados

### 3.1 `RESULTS+` — Diagnóstico Post-Partida y Direccionalidad
1. **Sectorización polar (8 octantes × 3 distancias):**
   - Ejes: N, NE, E, SE, S, SO, O, NO; bandas angulares: micro (`<5°`), medio (`5–15°`), largo (`>15°`).
   - Por celda: `n`, precisión %, `RT`, `MT`, tasa de overshoot/undershoot con signo, `submovimientos`, eficiencia de trayectoria y `SPARC`.
   - Revela asimetrías reales de muñeca/brazo, rozamiento de alfombrilla o postura.
2. **Heatmap 2D de error y *Edge Tracking*:**
   - Coordenadas firmadas `(along_path_deg, cross_path_deg)` respecto al vector de entrada.
   - Indicador de **click-while-moving** (velocidad angular residual en el instante del clic; separa *panic clicking* de fallo de frenado).
   - **Edge tracking / center-mass dwell** *(métrica nombrada oficialmente en Aimlabs+; su fórmula interna no es pública, la definimos con rigor geométrico)*: en escenarios de tracking, fracción del tiempo *on-target* pasada en el anillo exterior (p. ej. `r > 0.7 * R_blanco`) frente al centro (`r <= 0.5 * R_blanco`) y frecuencia de salidas por el borde trasero vs delantero.
3. **Score Potencial / Techo de Ritmo (*Projected Score* accionable):**
   - En lugar de una proyección opaca, descomponer cada intento en: `RT + MT_balístico + MT_correctivo + Confirmación_clic`.
   - Estimar el incremento alcanzable en KPM/score eliminando el cuello de botella dominante (p. ej. reducir confirmación de clic `>80 ms` o bajar overshoot extremo `>15%`).

### 3.2 Vista Técnica Cruda y Comparación Contextual (Estilo KovaaK's)
- **Tabla por *trial*/disparo y splits:** tiempos entre objetivos, racha máxima, `TTK` y **DPS efectivo** en escenarios `switch` (`PatTS`), tiempo en blanco vs tiempo de transición, y curvas de cuartiles Q1–Q4.
- **Comparación estricta por contexto (`context_key`):** `(map_id + map_hash, cm_per_360_bucket, dpi_calibrated, vfov)`. Cuando cambia cualquier parámetro, mostrar un marcador visual de ruptura en el historial en lugar de promediar a ciegas.
- **Exportación abierta y reproducible:** además de `.adraw` (`ADR1`) y `sessions.csv`, añadir exportación opcional a **CSV por *trial*** y **Parquet/JSON** para inspección externa (Polars, DuckDB, notebooks).
- **Ghost replay / comparador de trayectorias:** superposición 2D (y opcional 3D) de una jugada actual frente a tu PB o frente a la línea ideal / velocidad objetivo.

### 3.3 Coach *Discovery* In-App + Generador Adaptativo `.admap`
- **Panel `COACH` nativo (o integración CLI→IPC local):** consumir la salida JSON de `ml/coach_ml.py` para mostrar rating Glicko-2-lite, `RD`, recomendación UCB1 y motivo accionable sin salir del juego.
- **Generador determinista de micro-drills `.admap`:** usando el esquema ya existente ([MAP_FORMAT.md](../MAP_FORMAT.md)) y `scripts/validate_maps.py`, generar escenarios temporales en `maps/generated/` que aíslen el defecto real:
  - Overshoot alto en flicks largos → pared más ancha y énfasis en *stopping power*.
  - *Reactive latency* alta → `switch_min_s` corto con radios generosos (`>= 2.6°`) para premiar reacción, no pixel-hunting.
  - Jitter (`SPARC` bajo) en *smooth tracking* → arcos largos sin rebotes constantes.
- **Bucle pedagógico corto (rescatado de Academy):**
  1. *Diagnóstico:* qué métrica cayó y en qué octante/rango.
  2. *Por qué:* explicación biomecánica en 1–2 frases.
  3. *Tarea:* micro-bloque `.admap` de 60–90 s.
  4. *Re-medición:* delta objetivo tras ejecutarlo.
- **Protocolo *cold-start*:** calibración guiada de 4–5 min (1 ronda corta por pilar) para inicializar ratings y descartar varianza inicial.

### 3.4 Sensitivity Finder (Pasivo + A/B) y Sensibilidad Temporal de Entrenamiento
- **Prerrequisito físico:** asistente de calibración real de DPI con regla (`DPI_real = counts * 2.54 / D_cm`) — sin esto, una desviación del ±5% contamina cualquier recomendación.
- **Modo 1 — Monitor pasivo *rolling-window* (aprendido de *Mouselabs 2025*):** sin interrumpir el entrenamiento, vigilar las últimas ~100 sesiones válidas (recalculando p. ej. cada ~7 min de juego acumulado) buscando sesgo crónico de *under/overflick* y ganancia de *tracking*. **Nota crítica:** *Mouselabs* sugiere revisar/cambiar la sens a diario según sueño o energía; en `adrenalina`, la deriva diaria se muestra como **señal de fatiga/readiness**, nunca como orden de cambiar la sensibilidad cada día.
- **Modo 2 — Protocolo A/B opcional (contra vaivenes tipo *USF*):** sesiones cortas en bloques aleatorizados sobre 3 bandas (`-12%`, `base`, `+12%`) optimizando `SPARC`, `LDLJ`, overshoot firmado, submovimientos, `ToT%`/`RMSE` y fatiga Q4–Q1. En Reddit usuarios reportaron oscilaciones enormes con *USF* (`0.39` / `0.27` / `0.15` para un jugador de `0.21`), por lo que exigimos **mínimo multi-día** y reportamos rango óptimo **por pilar** vs **compromiso universal** con intervalo de confianza.
- **Modo 3 — Sensibilidad *temporal* de entrenamiento (aprendido de *RefleK's*):** completamente separado del cambio permanente. Si hay *overshoot* crónico, proponer 5–10 rondas a sensibilidad **temporalmente más alta** para forzar micro-control fino; si hay *undershoot* crónico, 5–10 rondas **más baja** para entrenar flicks decididos — y luego volver a la sens base.
- **Alineación ADS/MDM y curvas:** soporte opcional de *Monitor Distance Matching* (`0%` focal length / `100%`) y perfiles de aceleración tipo RawAccel etiquetados en `session_meta`.

### 3.5 Progresión Agnóstica (`Peak` / `Avg` / `Versatility`) y *Hold-Out Benchmarks*
- Inspirado en el modelo de ratings de [evxl.app](https://beta.evxl.app/ratings), no depender de un único número: mostrar **Peak (PB)**, **Average Performance (consistencia)** y **Versatility (equilibrio entre pilares/sub-habilidades)** junto al rating Glicko-2-lite y `RD` (ocultando rangos mientras `RD` sea alto).
- Estructurar rutinas en **3 bloques**: *calentamiento* → *foco en debilidad / `.admap` adaptativo* → ***hold-out benchmark*** fijo.
- Añadir etiquetas de sub-habilidad en `.admap` (p. ej. `static_micro`, `wide_wall`, `linear`, `smooth`, `reactive`, `pokeball`, `evasive`) para mejorar el diagnóstico por debilidad.
- **Regla anti-overfitting:** los *hold-out benchmarks* nunca entran en el generador adaptativo; sirven para comprobar transferencia real y no memorización de spawns.

---

## 4. Benchmark de Referencia Abierto: RefleK's, Mouselabs y evxl

Verificación en navegador (2026-12-25) contra fuentes primarias:

| Referencia | Hallazgo concreto verificado | Ventaja / lección para `adrenalina` |
| :--- | :--- | :--- |
| **[Aimlabs+ (2025/2026)](https://aimlabs.com/aimlabs)** | Lista oficial de 8 métricas: *Pace*, *Underflicks & Overflicks*, *Smoothness*, *Shot timing*, *Flicks direction*, *Path efficiency*, *Predictions*, *Edge tracking*. | Incorporar **edge-tracking ratio** junto a nuestro `SPARC`/`LDLJ`/8 octantes. |
| **[Aimlabs Mouselabs (ago 2025)](https://aimlabs.com/articles/aimlabs/aimlabs-mouselabs-explained-smarter-sensitivity-finder-better-results/)** | Evolución de *USF*: corre **pasivamente en background**, ventana móvil de **hasta 100 sesiones**, recalibra cada **7 min** de tarea. | Adoptar la ventana pasiva (cero fricción), pero **no** recomendar cambiar sens diariamente por fatiga. |
| **[RefleK's Research](https://refleksapp.com/research/) y [Docs](https://refleksapp.com/docs/mouse-tracking/)** | App FOSS para KovaaK's; captura **125 Hz** Raw Input externo (con aviso de anticheats kernel); planea **GRU sobre aceleración**, **autoencoder con similitud coseno** y exportación **ONNX INT8**. Además documenta *training sensitivity* temporal (exagerar el opuesto). | **`adrenalina` ya captura 8×–64× más frecuencia (`1–8 kHz`)**, con pose exacta del blanco y **cero riesgo de anticheat**. Adoptar **INT8 ONNX**, evaluar **GRU** junto a `1D-CNN`/`TCN`, y añadir *training sens* temporal. |
| **[evxl.app Ratings](https://beta.evxl.app/ratings)** | Separa **Peak**, **Versatility**, **Average Performance** y **Experience**, con taxonomía jerárquica de sub-habilidades. | Añadir ejes **Peak vs Consistencia (Avg) vs Versatility** a nuestro Glicko-2-lite y tags de sub-habilidad en `.admap`. |

---

## 4. Riesgos y Guardarraíles de Diseño

- **Evitar el *hype* de "IA de caja negra":** los usuarios reportan fallos y poca utilidad en asistentes opacos de personalización (ej. *Discovery* en idiomas/configuraciones complejas). Un pipeline determinista local (`ml/features.py` + `coach_ml.py` + generador `.admap` validado) es auditado, reproducible y sin dependencias de red.
- **No cambiar sensibilidad por ruido diario:** el sueño, la temperatura de la mano y la fatiga mueven el score más que un ±5% de `cm/360`; nunca sugerir ajustes tras una única sesión.
- **Mantener la ventaja de peso/latencia:** no meter intérpretes Python ni UI pesada en el frame loop; las estadísticas avanzadas se calculan al terminar la ronda (`ROUND DONE`) o en segundo plano offline.
- **Separar siempre estrategia vs habilidad:** usar métricas cinemáticas (no solo score final) para distinguir un mal día de ejecución de un cambio de ritmo rápido/lento.

---

## 5. Orden de Prioridad Recomendado

1. **Fase 6 — Estadísticas `RESULTS+` y Vista Técnica Cruda (Alto ROI, cero riesgo de sobreajuste):** 8 octantes, heatmap 2D, *click-while-moving*, Score Potencial, DPS/TTK en `switch`, `context_key` estricto y CSV por *trial*.
2. **Fase 7 — Coach *Discovery* In-App y Generador `.admap`:** integración UI de `coach_ml.py`, *cold-start* de 4–5 min, micro-ciclo pedagógico y generación/validación automática de `.admap`.
3. **Fase 8 — Sensitivity Finder Empírico + Calibrador DPI + Progresión:** calibrador físico de DPI, protocolo A/B de sensibilidad, MDM/ADS, rangos por pilar gated por `RD` y *hold-out benchmarks*.
4. **Fase 9 — Modelos Secuenciales (Nivel 3) y Ghost Replay:** `1D-CNN`/`TCN` → ONNX local, detección temprana de fatiga/tensión y comparador visual de trayectorias contra PB.
