# 05a — Escenarios Canónicos de Aim Training (Clicking y Tracking)

Fecha: 2026-12-25  
Ámbito: Especificación de réplica para `adrenalina` (Windows · Blood `0.0.22` · Fase 2–3).  
Continuación: [05b-canonical-aim-scenarios-switching-movement.md](05b-canonical-aim-scenarios-switching-movement.md) (*Target Switching*, *Movement/Strafe/Dodge/TacFPS* y esquema `ScenarioSpec`).

> [!NOTE]
> **Transparencia sobre referencias de vídeo:** las descripciones técnicas provienen de fuentes primarias escritas verificadas en esta sesión (`voltaic.gg`, `rawinput.net`, `aimlabs.com`, `wiki.kovaaks.com`, `yanori.gg`, `bassel-bakr.github.io/aim`). Para los vídeos de YouTube solo se citan los títulos, autores o contexto textual visibles en resultados de búsqueda/artículos; no se afirma haber inspeccionado el interior de vídeos no visionados. Donde no existe enlace directo verificado, se indica **`[sin enlace verificado]`** junto con la consulta exacta recomendada.

---

## 1. Estándares Globales de Réplica (Basados en Voltaic S5 y KovaaK's)

Antes de replicar cualquier mapa individual, `adrenalina` debe implementar estas reglas transversales extraídas del anuncio oficial de **Voltaic Season 5** ([voltaic.gg S5](https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks)) y del análisis de **MattyOW** sobre *score farming vs cheesing* ([rawinput.net/resources/scorefarm](https://rawinput.net/resources/scorefarm)):

| Regla / Invariante | Especificación para `adrenalina` | Motivo |
| :--- | :--- | :--- |
| **FOV de referencia** | `103° HFOV` (escala Overwatch 16:9) por defecto en todos los pilares; en TacFPS opcional `103°` escala Valorant. Target Switching permite `>= 103°` (ej. `125°` en `psalmTS` según MattyOW). | Impide *cheesing* con FOV bajo (que agranda artificialmente los blancos y elimina micro-correcciones). |
| **Pausa desactivada en runs puntuadas** | Bloquear pausa durante retos cronometrados (marcar como `invalidated` si ocurre). | Evita reiniciar la posición del ratón en la alfombrilla a mitad del *track*. |
| **Colisión entre blancos (`target_collision = false`)** | Desactivar colisiones entre bots por defecto en escenarios multi-blanco (atraviesan unos a otros). | Reduce aleatoriedad artificial y bloqueos físicos entre blancos (estándar VT S5). |
| **Paredes paralelas y *Wall Repel*** | Limitar movimiento con planos paralelos a la vista (límite 1D independiente de la profundidad) y fuerza suave de repulsión cerca de bordes (técnica de `cloverRawControl` y `froghouse`). | Evita rebotes bruscos/atascamientos contra paredes invisibles y mejora la consistencia de benchmark. |
| **Doble sistema de penalización en Clicking** | **(A)** `score = hits * sqrt(accuracy)` o **(B)** *Reload modificado*: cargador `100`, disparo cuesta `c` (ej. `30`), acierto devuelve `r > c` (ej. `37`, neto `+7`). Como mínimo `2` fallos seguidos para forzar recarga (regla VT S5 en `ww5t`). | Evita *spam clicking* sin castigar tanto el ritmo como una recarga instantánea de 1 bala. |
| **Gauntlet con decaimiento fijo** | En secuencias *gauntlet*, cada bot dura un tiempo fijo con HP decayendo automáticamente; se puntúan impactos/ticks totales antes de expirar. | Elimina bots "de relleno" y mantiene exposición uniforme por perfil de movimiento. |
| **Claves geométricas de escena** | Superficie texturizada tipo rampa para marcar límites de arena/paredes paralelas y suelo con cuadrícula sutil para lectura de velocidad y profundidad. | Referencia espacial periférica sin ruido visual (VT S5 *Ramp Texture*). |

---

## 2. Pilar 1 — Static Clicking

Blancos estacionarios (`1-tap`), donde el ciclo óptimo es el **método Bardoz**: *flick balístico rápido → micro-corrección con baja tensión → confirmación instantánea → disparo* (más *roadmapping* de 2–3 blancos por delante y *cluster farming* en agrupaciones cercanas; fuente: [rawinput.net/resources/staticfluidity](https://rawinput.net/resources/staticfluidity)).

### 2.1 `1wall6targets small` (y variante `1w6ts`)
- **Equivalente Aim Lab:** `Sixshot` (referenciado directamente en la guía estática de bardOZ).
- **Sub-habilidad:** Micro-correcciones finas (muñeca y dedos), *stopping power* tras flicks medios-largos, *flick consciousness*.
- **Especificación de réplica:**
  - *Geometría:* Pared plana frontal (sin profundidad), cámara fija al centro del área de spawn; límites visibles de arena rectangular.
  - *FOV:* `103° HFOV` (OW).
  - *Blancos simultáneos:* `6` esferas estáticas; respawn inmediato en posición aleatoria libre (mín. separación entre centros para controlar frecuencia de clusters).
  - *Tamaño relativo:* Muy pequeño (radio angular aprox. `0.5°–0.8°`, muy inferior a `1wall6targets TE`).
  - *Movimiento:* Estático (`v = 0`).
  - *Vida / impacto:* `1 HP` (1 disparo elimina).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Clásico `hits - misses` o `hits * (hits/shots)` / versión S5 `sqrt(accuracy)` o recarga modificada. Penalizar *click-while-moving* en telemetría.
- **Métricas clave `adrenalina`:** `RT`, `MT`, `error_along` (ratio overshoot vs undershoot), nº de submovimientos correctivos, *click confirmation delay* (tiempo dentro del radio antes del clic).
- **Referencias visuales verificadas:**
  - Guía estática bardOZ (`Sixshot`, `1wall6targets small`, YouTube): <https://www.youtube.com/watch?v=B0Y1KSYxuo4>
  - Run de referencia (`[KovaaK] 1wall 6targets small - 1,352.4`): <https://www.youtube.com/watch?v=QiNSxMu34Dg>
  - Guía (`HOW TO: 1wall 6targets small`): <https://www.youtube.com/watch?v=e4kb2BG_D-M>

### 2.2 `1wall6targets TE` (*Tournament Edition*)
- **Equivalente Aim Lab:** `Sixshot` (versión estándar más grande) / `Gridshot` (solo referencia cercana; `Gridshot` usa blancos mucho mayores y menos espacio).
- **Sub-habilidad:** Velocidad de transición/fluidez (*roadmapping*), eficiencia de ruta entre 6 objetivos, control de ritmo sin perder precisión.
- **Especificación de réplica:**
  - *Geometría:* Pared frontal idéntica a `1wall6targets small`.
  - *FOV:* `103° HFOV` (históricamente jugado en FOV por defecto del usuario `90–103°`).
  - *Blancos simultáneos:* `6` esferas estáticas, respawn instantáneo al eliminar una.
  - *Tamaño relativo:* Mediano-estándar (aprox. `1.5×–2×` mayor radio angular que `small`, `~1.2°–1.6°`).
  - *Movimiento:* Estático.
  - *Vida / impacto:* `1 HP`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Impactos totales penalizados por precisión (clásico `hits * accuracy` o `hits - misses`).
- **Referencias visuales verificadas:**
  - Guía de categoría / colección estática Voltaic: <https://voltaic.gg/resources/static-clicking-kovaaks>
  - Vídeo directo específico de `1wall6targets TE`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "1wall6targets TE" kovaaks guide`

### 2.3 `1w4ts` (y `VT 1wxts` S5)
- **Equivalente Aim Lab:** Equivalente funcional en playlists estáticas Voltaic Aimlabs (`VT 1w4ts` / `Sixshot` con menor densidad).
- **Sub-habilidad:** Balance entre *flick* medio-largo y micro-corrección precisa (menos clusters aleatorios que 6 blancos, exige *roadmapping* deliberado).
- **Especificación de réplica:**
  - *Geometría:* Pared frontal rectangular con bordes claros.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `4` esferas estáticas (variantes S5 `1wxts` ajustan `x` según tier).
  - *Tamaño relativo:* Pequeño (`~0.6°–1.0°` según nivel Novice/Intermediate/Advanced).
  - *Movimiento:* Estático.
  - *Vida / impacto:* `1 HP`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* `hits * sqrt(accuracy)` o recarga modificada VT S5.
- **Referencias visuales verificadas:**
  - Página de rutina estática Voltaic (incluye variantes `1w4t`/`1wxts`): <https://voltaic.gg/resources/static-clicking-kovaaks>
  - Ficha de variante `Pokeball 1w4ts 30%`: <https://yanori.gg/kovaaks/scenarios/pokeball-1w4ts-30>
  - Vídeo run directo `1w4ts` (sin Pokeball): `[sin enlace verificado]` — Query recomendada: `site:youtube.com "1w4ts" kovaaks voltaic`

### 2.4 `1w2ts` (y `1w2ts reload`)
- **Equivalente Aim Lab:** Variantes de 2 blancos estáticos / *Spidershot*-style horizontal-wide según separación.
- **Sub-habilidad:** *Large-angle flick* (brazo) seguido de frenado y micro-ajuste (muñeca/dedos), disciplina de 1 solo disparo por blanco (*Valorant/CS2 clutch 1v2*).
- **Especificación de réplica:**
  - *Geometría:* Pared frontal ancha; en versión `bardOZ` (`1w2ts reload`), se busca simular confirmación estricta de un disparo (`>= 85%` de precisión objetivo).
  - *FOV:* `103° HFOV` (`103°` Valorant en rutina bardOZ).
  - *Blancos simultáneos:* `2` esferas estáticas (respawn al eliminar, separadas horizontalmente para forzar flicks limpios de ida y vuelta).
  - *Tamaño relativo:* Pequeño (`~0.6°–0.9°`).
  - *Movimiento:* Estático.
  - *Vida / impacto:* `1 HP`; versión `reload` con recarga severa si fallas.
  - *Duración:* `60 s` (en rutina bardOZ se juega en bloque de `4 min`).
  - *Puntuación / penalización:* `hits` con penalización estricta por fallo (o recarga). Regla explícita bardOZ: no bajar de `85%` de precisión.
- **Referencias visuales verificadas:**
  - Especificación oficial en rutina *bardOZ Valorant Advanced*: <https://voltaic.gg/resources/valorant-bardoz-advanced-kovaaks>
  - Ficha variante *Pokeball Frenzy Auto 1w2ts*: <https://yanori.gg/kovaaks/scenarios/pokeball-frenzy-auto-1w2ts>
  - Vídeo directo `1w2ts reload`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "1w2ts reload" kovaaks bardoz`

### 2.5 `Wide Wall` (`Wide Wall 3 Targets` / `ww6t` / `VT ww5t S5`)
- **Equivalente Aim Lab:** Tareas *wide-angle* estáticas (`Wideshot` / `Spidershot` amplios; comprobar nombre exacto en Aimlabs workshop).
- **Sub-habilidad:** Barrido amplio de brazo (*arm sweeps*), reseteo de alfombrilla, integración brazo → muñeca → dedos y *target acquisition* periférico.
- **Especificación de réplica:**
  - *Geometría:* Pared frontal muy ancha (extensión horizontal significativamente mayor que vertical, abarcando gran parte del campo `103°` o ligeramente más).
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `3`, `5` (`VT ww5t S5`) o `6` (`ww6t`).
  - *Tamaño relativo:* Mediano (`~1.0°–1.5°` en `ww5t` S5).
  - *Movimiento:* Estático.
  - *Vida / impacto:* `1 HP`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* En `VT ww5t Intermediate S5`: recarga modificada (`100` munición, `-30` por tiro, `+37` por acierto = neto `+7` por hit; exige 4–5 aciertos para recuperar un fallo).
- **Referencias visuales verificadas:**
  - Diseño oficial `ww5t` en Voltaic S5: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>
  - Contexto de uso `Pokeball auto ww6t` en rutina bardOZ: <https://voltaic.gg/resources/valorant-bardoz-advanced-kovaaks>
  - Vídeo directo `ww5t` / `Wide Wall`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "VT ww5t" OR "Wide Wall 3 targets" kovaaks`

### 2.6 `Pokeball` (`Pokeball Frenzy Auto 1w2ts` / `1w4ts` / `VT 1w2ts Pokeball`)
- **Equivalente Aim Lab:** Tareas de tipo *Hold-LMB / micro-switching static* en Aimlabs workshop (`Pokeball` ports).
- **Sub-habilidad:** *Stopping power* puro, *tension release* al llegar al blanco y micro-ajuste continuo manteniendo clic presionado (elimina el error de *timing de click* para aislar el movimiento).
- **Especificación de réplica:**
  - *Geometría:* Igual que su contraparte `1w2ts` / `1w4ts` / `ww6t` en pared frontal.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `2`, `4` o `6` según variante (`1w2ts` / `1w4ts` / `ww6t`).
  - *Tamaño relativo:* Pequeño (`~0.7°–1.1°`; variantes `30%` reducen aún más la escala).
  - *Movimiento:* Estático.
  - *Vida / impacto:* Arma automática (disparo continuo manteniendo LMB). El blanco requiere una breve permanencia/hits consecutivos (pocos ticks, ej. `~150–300 ms` o `3–5` ticks rápidos; HP bajo tipo *micro-TTK*) y **no** exige un clic discreto exacto.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Eliminaciones/hits totales; sin recarga punitiva por clic prematuro, ideal para principiantes con *panic clicking*.
- **Referencias visuales verificadas:**
  - `Pokeball 1w4ts 30%` en Yanori: <https://yanori.gg/kovaaks/scenarios/pokeball-1w4ts-30>
  - `Pokeball Frenzy Auto 1w2ts` en Yanori: <https://yanori.gg/kovaaks/scenarios/pokeball-frenzy-auto-1w2ts>
  - `Pokeball Frenzy Auto 1w4ts` en Yanori: <https://yanori.gg/kovaaks/scenarios/pokeball-frenzy-auto-1w4ts>
  - `VT 1w2ts Pokeball` en Yanori: <https://yanori.gg/kovaaks/scenarios/vt-1w2ts-pokeball>
  - Vídeo directo `Pokeball`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "Pokeball Frenzy Auto" kovaaks guide`

---

## 3. Pilar 2 — Dynamic Clicking y Linear Clicking

Blancos móviles con eliminación `1-tap` (o pocos disparos). La guía de **MattyOW** sobre `Pasu` ([rawinput.net/resources/pasu](https://rawinput.net/resources/pasu)) y *Linear Clicking* ([rawinput.net/resources/linear](https://rawinput.net/resources/linear)) distingue dos sub-estilos: **Dynamic** (lectura + *click-timing* deliberado sobre trayectorias con cambios/arcos) y **Linear** (velocidad constante predecible, alta transferencia a *peeks/crosshair placement* en TacFPS).

### 3.1 `Pasu` (y `VT Pasu S5`)
- **Equivalente Aim Lab:** Variantes `VT Pasu` / `Pasu` en Aimlabs workshop.
- **Sub-habilidad:** Lectura periférica, *click-timing* deliberado (evitar *over-tracking* pasivo), *roadmapping* en movimiento y micro-ajustes diagonales.
- **Especificación de réplica:**
  - *Geometría:* Pared frontal / arena rectangular sin esquinas molestas. En VT S5: **Wall Repel Tech** para alejar bots de los bordes laterales, techo y suelo, más `target_collision = false`.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* Típicamente `3–5` (dependiendo de variante clásica `Pasu 3-click` / VT S5).
  - *Tamaño relativo:* Esferas medianas a pequeñas (`~1.0°–1.6°`).
  - *Movimiento:* Desplazamiento diagonal continuo con saltos/cambios de ángulo ocasionales. En VT S5 se corrige el bug clásico de no poder saltar en medio del aire antes de tocar el suelo/bot.
  - *Vida / impacto:* `1 HP`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* **`sqrt(accuracy)`** (`hits * sqrt(hits / shots)`) en VT S5 para frenar el *spam clicking* sin castrar el ritmo.
- **Referencias visuales verificadas:**
  - Guía *How to Pasu* (MattyOW, YouTube): <https://www.youtube.com/watch?v=c1bze50DFus>
  - Artículo completo *How to Pasu* (Raw Input): <https://rawinput.net/resources/pasu>
  - Tutorial (*Why YOU Suck At Pasu*): <https://www.youtube.com/watch?v=859IFz4D80w>
  - Diseño VT S5 `Pasu`: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>

### 3.2 `Bounceshot`
- **Equivalente Aim Lab:** `VT Bounceshot` / `rA Bouncetrack` (versión tracking/referida en comunidad Aimlabs).
- **Sub-habilidad:** *Click-timing* vertical en arcos parabólicos (predicción del ápice de rebote), lectura de gravedad y control vertical de muñeca/brazo.
- **Especificación de réplica:**
  - *Geometría:* Sala abierta de ángulo medio-ancho (`~120°` de arco de arena) con suelo rígido de rebote.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `3–5` esferas.
  - *Tamaño relativo:* Pequeño-mediano (radio ligeramente menor que `Popcorn` estándar o escalado por tier).
  - *Movimiento:* Trayectoria parabólica con rebote continuo en el suelo (`y = 0`), manteniendo componente horizontal moderada.
  - *Vida / impacto:* `1 HP`, respawn inmediato.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* `hits` ponderado por precisión o recarga.
- **Referencias visuales verificadas:**
  - Vídeo directo `Bounceshot`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "VT Bounceshot" OR "Bounceshot" kovaaks voltaic`

### 3.3 `Popcorn` (y `VT Popcorn S5`)
- **Equivalente Aim Lab:** `rA Popcorn` / variantes `Popcorn` en Aimlabs workshop.
- **Sub-habilidad:** Reactividad en despegue, lectura vertical/parabólica rápida y micro-corrección precisa sobre objetivos pequeños en el aire.
- **Especificación de réplica (regla de diseño exacta VT S5):**
  - *Geometría:* Región sub-`180°` frente al jugador (minimiza resets de alfombrilla y RNG de spawn); los bots rebotan en paredes laterales (`target_collision = false`).
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* Múltiples esferas pequeñas (parametrizable: `3–5`).
  - *Tamaño relativo:* Pequeño (`~0.8°–1.2°`).
  - *Movimiento:* **Velocidad inicial de salto constante** y altura controlada por **gravedad variable** por bot (saltos bajos duran más tiempo en el aire; saltos altos tienen aceleración más suave y mayor velocidad horizontal para igualar dificultad). Aceleración horizontal en suelo mucho mayor que en el aire, con pequeñas pausas en el suelo (evita *pogo-camping* de un solo bot).
  - *Vida / impacto:* `1 HP`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Recarga relativamente permisiva (estándar `Popcorn` VT S5) para no castigar en exceso el ritmo.
- **Referencias visuales verificadas:**
  - Especificación oficial VT S5 `Popcorn`: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>
  - Vídeo directo `Popcorn`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "VT Popcorn" kovaaks voltaic`

### 3.4 `Floating Heads` (y `Floating Heads Timing 400%` / `VT Floating Heads S5`)
- **Equivalente Aim Lab:** `Timingshot` / ports comunitarios `Floating Heads` en Aimlabs.
- **Sub-habilidad:** **Linear Clicking** — lectura de velocidad horizontal sostenida, micro-corrección vertical sutil, paciencia y sincronización exacta de disparo (alta transferencia a *tracking-click* en TacFPS y Overwatch/Apex).
- **Especificación de réplica:**
  - *Geometría:* Arena frontal de anchura media con paredes paralelas/repulsión suave en bordes.
  - *FOV:* `103° HFOV` (o `90–103°` TacFPS).
  - *Blancos simultáneos:* Típicamente `4–5` cabezas/esferas flotantes.
  - *Tamaño relativo:* Pequeño (tamaño cabeza FPS, aprox. `0.7°–1.1°`).
  - *Movimiento:* Strafes horizontales largos con sutil oscilación vertical (VT S5 los clasifica explícitamente en **Linear Clicking**).
  - *Vida / impacto:* `1 HP` (o en variantes *Timing 400%*, barra/timing de 4 disparos o tiempo de clic riguroso).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Precisión estricta (`sqrt(accuracy)` o recarga modificada).
- **Referencias visuales verificadas:**
  - Clasificación y diseño VT S5 `Floating Heads`: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>
  - Guía *Linear Clicking* de MattyOW (Raw Input + YouTube): <https://rawinput.net/resources/linear> · <https://www.youtube.com/watch?v=j9Prwf5woDA>
  - Vídeo directo `Floating Heads`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "Floating Heads Timing 400%" OR "VT Floating Heads" kovaaks`

### 3.5 Variantes micro/horizontal recomendadas (`Frogtagon`, `Linear Clicking` TacFPS)
- **Contexto:** En VT S5 se añade **`Frogtagon`** (*Linear Clicking* con bots moviéndose en múltiples direcciones lineales). MattyOW ([rawinput.net/resources/linear](https://rawinput.net/resources/linear)) destaca que *Linear Clicking* es posiblemente la subcategoría más transferible a TacFPS (Valorant/CS2) porque entrena interceptar rivales que salen haciendo *peek* horizontal constante.
- **Especificación de réplica:** `3–5` cápsulas/esferas pequeñas moviéndose estrictamente en rectas (horizontal pura o diagonal suave) a velocidad constante entre cambios limpios; `1 HP`, `60 s`, `103° HFOV`, recarga modificada.
- **Referencia visual verificada:** <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks> · <https://www.youtube.com/watch?v=j9Prwf5woDA>

---

## 4. Pilar 3 — Smooth Tracking y Control Tracking

Objetivo: mantener la retícula pegada de forma continua (*speed matching*), minimizando el *jitter* (SPARC cercano a `0`), y equilibrando la tensión (ni exceso que salta hacia delante, ni falta que produce retardo — MattyOW, [rawinput.net/resources/speedmatching](https://rawinput.net/resources/speedmatching)).

### 4.1 `Smoothbot` (y `Smoothbot 2.0`)
- **Equivalente Aim Lab:** `Smoothbot 2.0` (en playlist oficial VT *Tracking Control & Stability Essentials*), `rA Smoothbot`.
- **Sub-habilidad:** *High-velocity stability*, barridos amplios de brazo, *speed matching* ante cambios graduales de velocidad/aceleración y transferencia suave de tensión brazo ↔ muñeca.
- **Especificación de réplica:**
  - *Geometría:* Sala cilíndrica / semiesférica abierta con suelo de referencia.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1`.
  - *Tamaño relativo:* Esfera o cilindro vertical mediano (en `Smoothbot 2.0` de Aimlabs es un cilindro que vuela en arcos rápidos).
  - *Movimiento:* Arcos amplios rápidos y fluidos con aceleración/desaceleración variable; énfasis bajo en cambios instantáneos de dirección y alto en estabilidad de velocidad.
  - *Vida / impacto:* `Invincible` (HP infinito, tracking continuo).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Tiempo en blanco / ticks acertados (`hits / total_ticks` o daño acumulado).
- **Referencias visuales verificadas:**
  - Descripción oficial de `Smoothbot 2.0` (Aimlabs): <https://aimlabs.com/articles/aimlabs/looking-to-improve-your-tracking-control-check-out-these-playlists/>
  - Guía *Speed Matching in Precise Tracking* con ejemplo `Smoothbot` (MattyOW): <https://rawinput.net/resources/speedmatching> · <https://www.youtube.com/watch?v=-7n6q33We28>

### 4.2 `PreciseOrb` (y `PGT` / `PGTI` / `PreciseOrb 2.0`)
- **Equivalente Aim Lab:** `PreciseOrb 2.0` (en playlist oficial VT *Tracking Control & Stability Essentials*), `rA Precisesphere`.
- **Sub-habilidad:** Precisión vertical, lectura de arcos gravitatorios sin sobre-acelerar y micro-control de dedos/muñeca.
- **Especificación de réplica:**
  - *Geometría:* Arena frontal con suelo y espacio vertical generoso.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1`.
  - *Tamaño relativo:* Esfera pequeña (más pequeña que `Smoothbot`).
  - *Movimiento:* El blanco salta hacia arriba y cae describiendo arcos suaves en el eje vertical + componente horizontal (en VT S5 `PGT`: *Precise Goated Tracking*, bots que describen arcos sin saltos bruscos de pogo).
  - *Vida / impacto:* `Invincible`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Ticks acertados / % tiempo en blanco.
- **Referencias visuales verificadas:**
  - Descripción oficial `PreciseOrb 2.0` (Aimlabs): <https://aimlabs.com/articles/aimlabs/looking-to-improve-your-tracking-control-check-out-these-playlists/>
  - Diseño `PGT` en Voltaic S5: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>
  - Vídeo específico `PreciseOrb`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "VT PreciseOrb" kovaaks`

### 4.3 `Controlsphere` (y `Controlsphere 2.0` / `VT Controlsphere S5`)
- **Equivalente Aim Lab:** `Controlsphere 2.0` (ancla de la playlist VT *Tracking Control & Stability Essentials*), `VT Controlsphere`.
- **Sub-habilidad:** **Control Tracking** (híbrido entre preciso y reactivo): lectura paciente de strafes, micro-correcciones suaves en lugar de *flicks* bruscos al perder el blanco y presupuesto corto de tensión.
- **Especificación de réplica:**
  - *Geometría:* Arena 3D con espacio aéreo despejado y textura sutil para lectura de velocidad.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1`.
  - *Tamaño relativo:* Esfera flotante pequeña-mediana.
  - *Movimiento:* Strafes suaves en 3 ejes (X, Y, Z en Aimlabs `Controlsphere 2.0`; aéreos vertical/horizontal con cambios suaves en VT S5), combinando tramos largos con cambios controlados de dirección.
  - *Vida / impacto:* `Invincible`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Daño / ticks en blanco.
- **Referencias visuales verificadas:**
  - Descripción oficial `Controlsphere 2.0` (Aimlabs): <https://aimlabs.com/articles/aimlabs/looking-to-improve-your-tracking-control-check-out-these-playlists/>
  - Guía *How to Get Astra in Control Tracking* (`Controlsphere` / `Whisphere`, MattyOW): <https://www.youtube.com/watch?v=FNK1LFBBZP8>
  - Diseño VT S5 `Controlsphere`: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>

### 4.4 `Thin Gauntlet` (y `Thin Aiming Long` / `VT Snake Track S5`)
- **Equivalente Aim Lab:** `Thin` / `Micro Track` / variantes comunitarias en Aimlabs (sin equivalente idéntico 1:1 en el artículo citado de Aimlabs).
- **Sub-habilidad:** Suavidad extrema sobre hitboxes estrechos, eliminación de *jitter* y micro-tensión constante.
- **Especificación de réplica:**
  - *Geometría:* Arena de seguimiento frontal con bots en secuencia (*gauntlet*).
  - *FOV:* `103° HFOV` (opcional `80°` solo como *drill* diagnóstico de suavidad; nunca en benchmark).
  - *Blancos simultáneos:* `1` por etapa (múltiples etapas secuenciales con perfiles de velocidad/amplitud distintos).
  - *Tamaño relativo:* **Cápsula/píldora muy estrecha** (castiga cualquier micro-salto lateral).
  - *Movimiento:* Strafes largos horizontales con aceleración/desaceleración (en VT S5, `Snake Track` usa una "serpiente" delgada con strafes largos y velocidad variable).
  - *Vida / impacto:* `Gauntlet` VT S5: duración fija por etapa con HP decayendo automáticamente; se suman impactos antes del fin de etapa.
  - *Duración:* `~60–90 s` total (repartido entre etapas).
  - *Puntuación / penalización:* Impactos totales / precisión %.
- **Referencias visuales verificadas:**
  - Método de suavidad en tracking (`Corporate Serf` sobre `PGT`): <https://www.youtube.com/watch?v=a-MShVYe3kY>
  - Diseño VT S5 `Snake Track` + `Gauntlet`: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>
  - Vídeo específico `Thin Gauntlet`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "Thin Gauntlet" kovaaks`

### 4.5 `SYW` (*Smooth Your Wrist*)
- **Equivalente Aim Lab:** Tareas de *Centering / Wrist Smoothness* en Aimlabs workshop.
- **Sub-habilidad:** Aislamiento de muñeca, control de fricción estática en movimientos lentos y transición continua sin segmentar el trazo (*speed matching*).
- **Especificación de réplica:**
  - *Geometría:* Pasillo o pared frontal con recorrido acotado horizontal/diagonal.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1`.
  - *Tamaño relativo:* Esfera o cápsula pequeña-mediana.
  - *Movimiento:* Movimiento suave continuo horizontal (o diagonal/vertical en variantes) de amplitud diseñada para caer dentro del rango de muñeca.
  - *Vida / impacto:* `Invincible`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* % de tiempo sobre el blanco / ticks acertados.
- **Referencias visuales verificadas:**
  - Nota de transparencia: el significado `SYW = Smooth Your Wrist` es convención establecida en la comunidad KovaaK's. Vídeo directo verificado: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "SYW" "Smooth Your Wrist" kovaaks`

### 4.6 `Ground Plaza` (variante tracking / *Invincible*)
- **Equivalente Aim Lab:** `Ground Plaza` / `Controltrack 2.0` (variante conceptual más próxima en Aimlabs).
- **Sub-habilidad:** Tracking de combate en plano horizontal (híbrido *smooth* + *reactive*), lectura de aceleración instantánea y cambios de distancia (*close* ↔ *far*).
- **Especificación de réplica:**
  - *Geometría:* Plaza abierta plana (`y = 0`) con referencias visuales en suelo y horizonte.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1` activo por fase (`6` perfiles secuenciales en el formato clásico `Ground Plaza` con `TTK ~10 s` y respawn `~1.5 s`, o versión `Invincible` por duración fija).
  - *Tamaño relativo:* Cápsula/esfera mediana (`~1.5°–2.5°` según distancia).
  - *Movimiento:* Mezcla de perfiles de combate (strafes medios cercanos, largos lejanos y perfil tipo *UFO*/vertical) con aceleración en suelo casi instantánea.
  - *Vida / impacto:* `TTK` clásico (`~10 s` daño continuo) o `Invincible`.
  - *Duración:* `~60 s` (o completar la cola de 6 bots).
  - *Puntuación / penalización:* Daño/tiempo en blanco o tiempo total hasta eliminar los 6 bots (en versión TTK).
- **Referencias visuales verificadas:**
  - Artículo de Aimlabs (`Controltrack 2.0` como puente smoothness→reactivity): <https://aimlabs.com/articles/aimlabs/looking-to-improve-your-tracking-control-check-out-these-playlists/>
  - Vídeo específico `Ground Plaza`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "Ground Plaza" voltaic kovaaks`

---

## 5. Pilar 4 — Reactive Tracking

Objetivo: minimizar la **latencia de reacción direccional** tras `direction_change_flag` y evitar *over-flick* o predicción ciega (*pure reactivity vs standard reactive*, MattyOW y Ceiba: [rawinput.net/resources/purreactivity](https://rawinput.net/resources/purreactivity)).

### 5.1 `Air` (y `air close long strafes`, `VT Aether S5`)
- **Equivalente Aim Lab:** `Air Track` / variantes comunitarias `VT Air` / `rA Air`.
- **Sub-habilidad:** Tracking aéreo 3D (combinación rápida de *pitch* + *yaw*), cambios bruscos de dirección en el aire y recuperación sin rigidez de brazo.
- **Especificación de réplica:**
  - *Geometría:* Arena amplia/cúpula abierta con foco en espacio vertical.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1` activo (en formatos `gauntlet` de `Air`, varios perfiles secuenciales, p. ej. *long*, *mid*, *fast*, *vertical/UFO*).
  - *Tamaño relativo:* Esfera o cápsula pequeña-mediana.
  - *Movimiento:* Strafes verticales y horizontales combinados con cambios rápidos e impredecibles de dirección (`VT Aether S5` moderniza este concepto).
  - *Vida / impacto:* `Invincible` o `gauntlet` con decaimiento fijo.
  - *Duración:* `60 s` (o secuencia multi-etapa).
  - *Puntuación / penalización:* Impactos totales / precisión %.
- **Referencias visuales verificadas:**
  - Ficha `air close long strafes` en Yanori: <https://yanori.gg/kovaaks/scenarios/air-close-long-strafes>
  - Guía *Pure Reactivity vs. Reactive Tracking* (MattyOW / Ceiba): <https://rawinput.net/resources/purreactivity>
  - Diseño `Aether` en VT S5: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>

### 5.2 `Close Fast Strafes` (y `Close Fast Strafes Invincible`)
- **Equivalente Aim Lab:** Variantes `Close Fast Strafes` / `Controltrack 2.0` en Aimlabs.
- **Sub-habilidad:** Reactividad pura ante cambios de dirección de alta frecuencia a corta distancia (*short AD-AD strafes*), amplitud rápida de muñeca/brazo y control de tensión para no bloquearse (*lockout*).
- **Especificación de réplica:**
  - *Geometría:* Arena cerrada de corta distancia entre jugador y plano de strafe del bot.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1`.
  - *Tamaño relativo:* Cápsula vertical estilo silueta humana cercana.
  - *Movimiento:* Strafes horizontales muy rápidos y cortos con inversión de velocidad casi instantánea (sin aceleración gradual). Variar la distribución de tiempos entre cambios de dirección para impedir memorización.
  - *Vida / impacto:* `Invincible` (variante estándar de entrenamiento).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* % tiempo sobre el blanco / ticks acertados.
- **Referencias visuales verificadas:**
  - Run de referencia (`Close Fast Strafes Easy Invincible`): <https://www.youtube.com/watch?v=JeZg3QXJCXg>
  - Run de referencia (`Close Fast Strafes Invincible 13,734 58.65%`): <https://www.youtube.com/watch?v=WgL3NJfq-nU>

### 5.3 `Close Long Strafes` (y `Close Long Strafes Invincible`)
- **Equivalente Aim Lab:** `Smoothsphere 2.0` (versión más larga/suave) / ports `Close Long Strafes` en Aimlabs.
- **Sub-habilidad:** Continuidad en recorridos amplios cercanos, gestión de espacio en alfombrilla sin pausar y lectura de cambios menos frecuentes que `Fast Strafes`.
- **Especificación de réplica:**
  - *Geometría:* Igual que `Close Fast Strafes` (plano cercano al jugador, sin paredes que oculten el bot).
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1`.
  - *Tamaño relativo:* Cápsula vertical cercana.
  - *Movimiento:* Strafes horizontales largos de velocidad moderada-alta con cambios de dirección más espaciados (permite consolidar *speed matching* y *edge tracking*).
  - *Vida / impacto:* `Invincible`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* % tiempo sobre el blanco / ticks acertados.
- **Referencias visuales verificadas:**
  - Run de referencia (`KovaaK Close Long Strafes`): <https://www.youtube.com/watch?v=nDZ9xf2rhnY>
  - Run de referencia (`Close Long Strafe Kovaaks`): <https://www.youtube.com/watch?v=pmGuZfvntXc>

### 5.4 `CloverRawControl` (y `CloverRawControl 2.0`)
- **Equivalente Aim Lab:** **`CloverRawControl 2.0`** (incluido oficialmente en playlist VT *Tracking Control & Stability Essentials* de Aimlabs).
- **Sub-habilidad:** Control crudo 2D (X/Y) sin complejidad de profundidad (Z), lectura limpia de movimiento y transición suave entre seguimiento continuo y corrección ante inversión de dirección.
- **Especificación de réplica:**
  - *Geometría:* Plano 2D frontal (elimina eje Z / cambio de tamaño por perspectiva); **origen de la técnica *Wall Repel Tech*** adoptada por VT S5 (fuerza suave que empuja al bot lejos de los bordes).
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1`.
  - *Tamaño relativo:* Esfera pequeña-mediana.
  - *Movimiento:* Strafes en X e Y (horizontal + vertical) en plano equidistante al jugador, con repulsión suave de bordes.
  - *Vida / impacto:* `Invincible`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Daño continuo / ticks en blanco.
- **Referencias visuales verificadas:**
  - Ficha `cloverRawControl` en Yanori: <https://yanori.gg/kovaaks/scenarios/cloverrawcontrol>
  - Clip `CloverRawControl` en Medal.tv: <https://medal.tv/games/kovaak/clips/o6TGrAIp9aMklhp7w>
  - Descripción oficial `CloverRawControl 2.0` (Aimlabs): <https://aimlabs.com/articles/aimlabs/looking-to-improve-your-tracking-control-check-out-these-playlists/>

### 5.5 `Cata IC Fast Strafes` (y `Cata IC Long Strafes`)
- **Equivalente Aim Lab:** Variantes comunitarias `Cata IC` / `Strafe Track` rápido.
- **Sub-habilidad:** Lectura reactiva de strafes irregulares/rápidos estilo arena shooter (*Quake/OW*), recuperación de puntero con bajo *lag* y control lateral del brazo.
- **Especificación de réplica:**
  - *Geometría:* Arena abierta horizontal con referencias en suelo.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `1`.
  - *Tamaño relativo:* Cápsula vertical de silueta delgada-media (`IC` = variante clásica de strafes con perfiles de bot estilo arena).
  - *Movimiento:* Strafes rápidos con cambios frecuentes e impredecibles de dirección (variante `Long` extiende duración del tramo entre inversiones).
  - *Vida / impacto:* `Invincible` (en variante *Invincible*) o HP destructible en clásica.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* % tiempo en blanco / daño acumulado.
- **Referencias visuales verificadas:**
  - Ficha `Cata IC Fast Strafes` en Yanori: <https://yanori.gg/kovaaks/scenarios/cata-ic-fast-strafes>
  - Ficha `Cata IC Fast Strafes Invincible` en Yanori: <https://yanori.gg/kovaaks/scenarios/cata-ic-fast-strafes-invincible>
  - Run histórico (`Cata IC Long Strafes | 9582.2 81.52%`): <https://www.youtube.com/watch?v=ubUr48UPjYs>

### 5.6 `Plaza` / `VT Ground S5` (variante reactiva pura)
- **Equivalente Aim Lab:** Variantes `VT Ground` / `Reactive Plaza`.
- **Sub-habilidad:** Reactividad horizontal sostenida ante múltiples perfiles de strafe sin verticalidad distractora.
- **Especificación de réplica:** Similar a `Ground Plaza` (sección 4.6), aislando `vel_pitch = 0` en el perfil **`Ground` VT S5** para enfocar la reactividad horizontal en estado puro, usando `gauntlet` de duración fija con decaimiento automático o `Invincible`.
- **Referencias visuales verificadas:**
  - Diseño `Ground` en VT S5: <https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>
  - Guía *Pure Reactivity vs. Reactive Tracking*: <https://www.youtube.com/watch?v=YBbcYMk8-9o>
