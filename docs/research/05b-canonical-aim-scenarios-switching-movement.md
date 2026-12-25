# 05b — Escenarios Canónicos (Target Switching, Movement/TacFPS) y Esquema `ScenarioSpec`

Fecha: 2026-12-25  
Ámbito: Continuación de [05a-canonical-aim-scenarios-clicking-tracking.md](05a-canonical-aim-scenarios-clicking-tracking.md). Incluye pilares 5–6, esquema de parámetros para `adrenalina` en Blood `0.0.22` y orden de implementación en Fase 2/3.

---

## 1. Pilar 5 — Target Switching (Speed, Evasive y Stability)

En *Target Switching* (TS) se mantiene el gatillo o se encadena fuego rápido entre múltiples blancos con **TTK corto**. Combina **eficiencia de flick/pathing** (*Speed TS*) con **micro-tracking al aterrizar** (*Evasive TS*). **Voltaic S5** añade una subcategoría intermedia llamada **Stability TS** (`ControlTS`, `PentaBounce`).

### 1.1 `PatTargetSwitch` (y variantes `Easy` / `Small`)
- **Equivalente Aim Lab:** `SwitchTrack` / `PatTargetSwitch` ports en Aimlabs workshop.
- **Sub-habilidad:** Encadenado base de flicks + breve *tracking* de confirmación; *roadmapping* horizontal y freno limpio.
- **Especificación de réplica:**
  - *Geometría:* Arena semiabierta con horizonte plano y suelo de referencia.
  - *FOV:* `103° HFOV` (permite `>= 103°`).
  - *Blancos simultáneos:* `3–4` cápsulas/esferas activas.
  - *Tamaño relativo:* Mediano (`Small` reduce radio aprox. 20–30%).
  - *Movimiento:* Strafes horizontales lineales suaves/predecibles.
  - *Vida / impacto:* `~100 HP` con arma automática de alto RPS (TTK corto, `~250–500 ms` de seguimiento efectivo). Respawn instantáneo al morir.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Nº de eliminaciones (fraccional según daño parcial al bot activo al terminar el cronómetro).
- **Referencias visuales verificadas:**
  - Run de referencia (`[KovaaK | VoltaicBenchmark] patTS Voltaic - 97.5 (Master)`): <https://www.youtube.com/watch?v=qAlc91fRgUI>
  - Guía general de *Speed Target Switching* (Valkie, Part 6): <https://www.youtube.com/watch?v=MRlsxX8FkIk>

### 1.2 `voxTS` (`voxTargetSwitch`)
- **Equivalente Aim Lab:** `voxTS Voltaic` ports en Aimlabs / `SwitchTrack` amplio.
- **Sub-habilidad:** *Flicks* amplios en arco de ~180°, transferencia rápida de ángulo (*spray transfer* en TacFPS según rutina bardOZ) y adquisición periférica.
- **Especificación de réplica:**
  - *Geometría:* Arena ancha de `~180°` frente al jugador.
  - *FOV:* `103°–115° HFOV` (en VT S5, TS está calibrado desde `103° HFOV` permitiendo mayor FOV).
  - *Blancos simultáneos:* `4–5` bots.
  - *Tamaño relativo:* Mediano-pequeño (cápsulas/esferas).
  - *Movimiento:* Desplazamiento horizontal suave con cambios de dirección moderados.
  - *Vida / impacto:* HP bajo / TTK corto (`~250–400 ms`), sin regeneración.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Eliminaciones totales (con fracción por daño restante).
- **Referencias visuales verificadas:**
  - Run de referencia (`KovaaK's - voxTS Voltaic - Score:109`): <https://www.youtube.com/watch?v=_PdmCxjMRC0>
  - Guía de mejora (`How To Improve Rank Vox Target Switch Voltaic to Diamond`): <https://www.youtube.com/watch?v=fKzodWuXgh8>
  - Contexto de uso en TacFPS (rutina bardOZ Valorant Advanced): <https://voltaic.gg/resources/valorant-bardoz-advanced-kovaaks>

### 1.3 `kinTS` (`kinTargetSwitch`)
- **Equivalente Aim Lab:** Ports `VT kinTS` en Aimlabs / `MotionShot` dinámico.
- **Sub-habilidad:** **Evasive TS** — transición de flick 3D + seguimiento reactivo vertical/en profundidad al aterrizar.
- **Especificación de réplica:**
  - *Geometría:* Arena 3D despejada con volumen vertical y profundidad.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `3–4` bots.
  - *Tamaño relativo:* Pequeño-mediano.
  - *Movimiento:* Saltos en arco 3D con variación de altura y profundidad junto a strafes laterales.
  - *Vida / impacto:* TTK corto-medio (exige sostener brevemente el tracking tras aterrizar).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Eliminaciones totales + daño parcial.
- **Referencias visuales verificadas:**
  - Run de referencia (`[KovaaK | VoltaicBenchmark] kinTS Voltaic - 72.4 (Master)`): <https://www.youtube.com/watch?v=APyYLKzdRX0>

### 1.4 `devTS` (ej. `devTS Goated NR Static`)
- **Equivalente Aim Lab:** Tareas rápidas de *switch* estático (*Spidershot* / *Microshot* automático) o ports comunitarios.
- **Sub-habilidad:** **Speed TS** puro sobre blancos estáticos (`NR` = *No Regen*): velocidad de encadenado sin tiempo muerto de clic, eficiencia de ruta y *flick* limpio con botón sostenido.
- **Especificación de réplica:**
  - *Geometría:* Pared/arco frontal con múltiples alturas.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* Típicamente `5` bots (formato multi-bot `devTS`).
  - *Tamaño relativo:* Pequeño-mediano según dificultad.
  - *Movimiento:* Estático o desplazamiento mínimo (en variantes *Static*).
  - *Vida / impacto:* HP corto sin regeneración (`NR`).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Eliminaciones totales + daño fraccional.
- **Referencias visuales verificadas:**
  - Guía *How to train target switching* (Corporate Serf, YouTube): <https://www.youtube.com/watch?v=DOr5duloAog>
  - Vídeo específico `devTS`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "devTS Goated" kovaaks`

### 1.5 `bounceTS` (`VT bounceTS`)
- **Equivalente Aim Lab:** `VT bounceTS` ports / tareas de switching vertical.
- **Sub-habilidad:** Sincronización con el ápice de rebote parabólico mientras se encadenan objetivos (*vertical Evasive/Stability TS*).
- **Especificación de réplica:**
  - *Geometría:* Arena frontal con suelo rígido de rebote.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* `3–4` esferas.
  - *Tamaño relativo:* Pequeño-mediano.
  - *Movimiento:* Arcos parabólicos de rebote vertical continuo. Priorizar bots en su ápice (velocidad vertical ≈ 0) reduce el gasto motor en `pitch`.
  - *Vida / impacto:* TTK corto-medio continuo.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Eliminaciones + daño fraccional.
- **Referencias visuales verificadas:**
  - Guía *How to play evasive target switching* (MattyOW, YouTube): <https://www.youtube.com/watch?v=9YpEKjQE2cU>
  - Vídeo específico `bounceTS`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "VT bounceTS" kovaaks`

### 1.6 `skyTS` (`VT skyTS`)
- **Equivalente Aim Lab:** Ports `VT skyTS` en Aimlabs.
- **Sub-habilidad:** Evolución más limpia de `voxTS`: *switches* horizontales/aéreos de gran velocidad eliminando spawns extremos (directamente sobre la cabeza o bajo los pies).
- **Especificación de réplica:**
  - *Geometría:* Arco frontal amplio (`< 180°`, límites en elevación para evitar spawns cenitales/nadirs).
  - *FOV:* `103° HFOV` (permite `> 103°`).
  - *Blancos simultáneos:* `4–5` esferas/cápsulas.
  - *Tamaño relativo:* Mediano-pequeño.
  - *Movimiento:* Horizontal fluido con ligeras variaciones de altura y cambios de dirección suaves.
  - *Vida / impacto:* TTK corto (`NR`).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Eliminaciones totales + daño fraccional.
- **Referencias visuales verificadas:**
  - Playlist de referencia VT S5 / S3: <https://www.youtube.com/playlist?list=PLq7_Z9g_YIGcZzPNUwKlEns4XZpA0SR0c>
  - Vídeo específico `skyTS`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "VT skyTS" kovaaks`

### 1.7 `psalmTS` (`VT psalmTS`)
- **Equivalente Aim Lab:** Ports `VT psalmTS` en Aimlabs.
- **Sub-habilidad:** **Evasive TS con penalización por despegarse del blanco** (regeneración de HP): obliga a aterrizar limpio y sostener el seguimiento hasta confirmar la muerte.
- **Especificación de réplica:**
  - *Geometría:* Arena ancha abierta.
  - *FOV:* `103° HFOV` mínimo; según MattyOW ([rawinput.net/resources/scorefarm](https://rawinput.net/resources/scorefarm)), en comunidad se juega frecuentemente a **`125° HFOV`** para mitigar RNG de spawns fuera de pantalla.
  - *Blancos simultáneos:* `4–5` bots.
  - *Tamaño relativo:* Mediano-pequeño.
  - *Movimiento:* Mixto horizontal/vertical suave con cambios ocasionales.
  - *Vida / impacto:* **Con regeneración de HP** si el jugador deja de impactar antes de matar al bot (castiga *flicks* apresurados o abandonos prematuros).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Eliminaciones totales (más la pérdida implícita por HP regenerado).
- **Referencias visuales verificadas:**
  - Run de referencia (`VT PSALMTS INTERMEDIATE | Master 1040 | Kovaaks`): <https://www.youtube.com/watch?v=j59C20AMTKk>
  - Nota sobre FOV `125°` en MattyOW: <https://rawinput.net/resources/scorefarm>

### 1.8 Actualización Voltaic Season 5 (Referencia directa para TS)
En **Voltaic S5** ([voltaic.gg S5](https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks)) el repertorio TS moderno se organiza en 3 pares (todos diseñados para `103° HFOV`, sin colisiones):
- **Speed TS:** `DotTS` (puntos estáticos) + `EddieTS` (objetos moviéndose diagonalmente).
- **Evasive TS:** `DriftTS` (blancos que aceleran y *derrapan*) + `FlyTS` (movimiento XYZ).
- **Stability TS:** `ControlTS` (saltos suaves) + `PentaBounce` (rebotes dentro de un pentágono).

---

## 2. Pilar 6 — Movement, Strafe Aiming, Dodge y TacFPS

Entrena la coordinación **teclado (WASD) + ratón** (*mirroring*, *anti-mirroring*, contramovimiento) y los micro-ajustes de primer disparo en shooters tácticos (Valorant / CS2 / R6).

### 2.1 `Close LS Dodge` (y `Close LS Easy Dodge Thin`)
- **Equivalente Aim Lab:** Tareas con movimiento WASD habilitado (p. ej. `Strafe Track` con movimiento propio); no equivalente exacto 1:1 en Aimlabs estándar.
- **Sub-habilidad:** **Independencia mano izquierda/derecha** (*strafe aiming* de Aimer7), compensación de paralaje propio (*mirroring* vs *anti-mirroring*) y estabilidad del trazo al cambiar de dirección con A/D.
- **Especificación de réplica:**
  - *Geometría:* Arena cerrada horizontal con suelo texturizado para percibir velocidad propia.
  - *FOV:* `103° HFOV`.
  - *Jugador:* **Movimiento WASD activado** con aceleración similar a shooter arena (ej. Quake/Diabotical/Apex).
  - *Blancos simultáneos:* `1` cápsula vertical (versión `Thin` más estrecha).
  - *Movimiento del bot:* Strafes largos cercanos; el objetivo exige seguirlo *mientras* el jugador esquiva.
  - *Vida / impacto:* `Invincible` (con puntuación por ticks/tiempo en blanco; opcional *dodge score* si el bot dispara proyectiles simulados).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* % tiempo sobre el blanco (ideal separar métricas en `adrenalina`: `on_target_pct_mirroring` vs `on_target_pct_antimirroring`).
- **Referencias visuales verificadas:**
  - Run de referencia (`Close LS Dodge Thin 19447.2 #1`): <https://www.youtube.com/watch?v=NF6q6bk7f1w>
  - Run de referencia (`Close LS Easy Dodge Thin 20362.6 #1`): <https://www.youtube.com/watch?v=SjaqXJUyctM>
  - Rutinas oficiales de strafe Voltaic: <https://voltaic.gg/resources/fundamental-strafe-routine-kovaaks>
  - Guía *Strafe Aiming 101* (Aimer7, PDF espejo): <https://turky.org/aim/aimer7%20guides/Strafe%20Aiming%20101.pdf>

### 2.2 `LG Duel` (Arena FPS 1v1)
- **Equivalente Aim Lab:** No nativo de forma fiel en Aimlabs; específico de KovaaK's / *Quake Live* / *Diabotical* / comunidad **x76**.
- **Sub-habilidad:** Duelo continuo de *Lightning Gun* (esquiva reactiva + tracking + gestión de ritmo de *hitscan* rápido).
- **Especificación de réplica:**
  - *Geometría:* Habitación rectangular amplia estilo duelo arena (suelo marcado, paredes opacas de referencia).
  - *FOV:* `90–110°` escala Source (recomendado en rutina Voltaic Arena FPS LG 1v1).
  - *Jugador:* WASD libre + salto opcional; en modo duelo real el bot también tiene `Aim Profile` y dispara.
  - *Blancos simultáneos:* `1` cápsula/silueta humana.
  - *Movimiento:* Strafes reactivos variados (alternancia rápida/larga + saltos puntuales).
  - *Vida / impacto:* `Invincible` (para drills puros de accuracy) o `HP 100–200` por ronda en modo 1v1.
  - *Duración:* `60 s` por ronda (rutina Voltaic LG 1v1 dura `33 min`, `10` escenarios).
  - *Puntuación / penalización:* % de precisión + diferencial de daño recibido vs infligido (en modo duelo).
- **Referencias visuales verificadas:**
  - Rutina oficial Voltaic *Arena FPS LG 1v1*: <https://voltaic.gg/resources/arena-lg-1v1-kovaaks>
  - Guía *Strafe Aim Guide* (x76): <https://x76.gg/wiki/strafe-aim-guide/>

### 2.3 `Microflex` (Aim Lab nativo / micro-flick TacFPS)
- **Equivalente KovaaK's:** `5 sphere hipfire extra small`, micro-static / `Floating Heads` micro, o ejercicios de *Valorant Micro Fundamentals*.
- **Sub-habilidad:** **Micro-ajustes rápidos de dedos/muñeca** cerca del centro de la retícula (*post-crosshair placement* en Valorant/CS2).
- **Especificación de réplica:**
  - *Geometría:* Pared frontal compacta; spawns confinados a un cono estrecho alrededor del centro (`±6° a ±12°` en `yaw`, `±3° a ±6°` en `pitch`).
  - *FOV:* `103°` escala Valorant (`~70.5° VFOV`).
  - *Blancos simultáneos:* `1` esfera que desaparece si tardas demasiado (presión de tiempo) o secuencia rápida.
  - *Tamaño relativo:* Muy pequeño (`~0.5°–0.8°`, simulando cabeza a distancia media-larga).
  - *Movimiento:* Estático o micro-strafe lateral de 1–2 pasos.
  - *Vida / impacto:* `1 HP`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Puntos ponderados por **latencia de eliminación (`RT + MT`)** y precisión (bonifica confirmación rápida limpia).
- **Referencias visuales verificadas:**
  - Rutina warmup de ALEKSANDAR destacando `Microflex` (YouTube): <https://www.youtube.com/watch?v=bG_I_AU2Emc>
  - Rutina oficial *Valorant Micro Fundamentals* (VT Minigod): <https://voltaic.gg/resources/valorant-micro-fundamentals>

### 2.4 `Widow / Headshot click-timing` (y `Linear Clicking` TacFPS)
- **Equivalente Aim Lab / KovaaK's:** Escenarios de *headshot* / `Floating Heads` / `Overwatch 2 Widowmaker` de Voltaic.
- **Sub-habilidad:** Primer disparo a la cabeza (*click-timing*) sobre siluetas móviles que aparecen/cruzan a altura de cabeza.
- **Especificación de réplica:**
  - *Geometría:* Pasillo o esquina con altura de cabeza marcada (referencia horizontal sutil para entrenar *crosshair placement*).
  - *FOV:* `103° HFOV` (OW2 / Valorant).
  - *Blancos simultáneos:* `1–3` siluetas o esferas de cabeza flotantes sobre cuerpo opcional (solo la esfera de cabeza otorga `1-tap`).
  - *Tamaño relativo:* Cabeza real FPS (`~0.5°–0.9°` media-larga distancia).
  - *Movimiento:* Cruces lineales horizontales con paradas breves ocasionales o *counter-strafe* simulado.
  - *Vida / impacto:* `1 HP` en hitbox de cabeza (cuerpo = `0` daño o penalización de no-headshot).
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Headshots confirmados + tasa de primer disparo (`first-shot accuracy`).
- **Referencias visuales verificadas:**
  - Guía *Linear Clicking* para TacFPS (MattyOW): <https://rawinput.net/resources/linear> · <https://www.youtube.com/watch?v=j9Prwf5woDA>
  - Vídeo específico `Widow headshot`: `[sin enlace verificado]` — Query recomendada: `site:youtube.com "widow headshot" kovaaks OR "voltaic overwatch 2 widowmaker"`

### 2.5 `Angle Holding` (Retención de ángulo / *Defense Holding*)
- **Equivalente Aim Lab / KovaaK's:** *Defense Angle Holding* en mapas de Valorant dentro de Aimlabs; ejercicios de *reaction click* / *anti-strafe*.
- **Sub-habilidad:** **Tiempo de reacción visual pura**, estabilidad del puntero esperando el *peek* (cero *drift* ni micro-tensión) y micro-ajuste corto si el enemigo *wide-peeks*.
- **Especificación de réplica:**
  - *Geometría:* Esquina/marco vertical visible (esquina de pared a distancia fija) con el jugador pre-posicionado apuntando cerca del borde.
  - *FOV:* `103°` Valorant.
  - *Blancos simultáneos:* `1` blanco que asoma tras un retardo aleatorio (distribución *hazard* plana para evitar conteo mental).
  - *Tamaño relativo:* Silueta con cabeza `~0.6°–1.0°`.
  - *Movimiento:* *Peek* corto (*jiggle*), normal o amplio (*wide peek* con velocidad constante → *counter-strafe* → parada breve).
  - *Vida / impacto:* `1 HP` cabeza; el blanco desaparece/mata al jugador si el disparo tarda más de `T_max` (ej. `350–500 ms` según dificultad).
  - *Duración:* `60 s` (o `30` *peeks*).
  - *Puntuación / penalización:* Distribución de `RT` de disparo (mediana/p90 en ms) + % aciertos a la cabeza; fallo grave si disparas antes del *peek* (*false start*).
- **Referencias visuales verificadas:**
  - Vídeo oficial Aimlabs (*Defense Angle Holding*, 4:17): <https://www.youtube.com/watch?v=yi1fDFZo-9w>

### 2.6 `Reflex Flick` (ej. `Reflex Flick - Fair`)
- **Equivalente Aim Lab:** `Reflexshot` / `Spidershot` con *timeout* corto.
- **Sub-habilidad:** Disparo reactivo de emergencia ante amenazas inesperadas (*flick-confirm* bajo límite estricto de tiempo).
- **Especificación de réplica:**
  - *Geometría:* Pared frontal de amplitud media-ancha.
  - *FOV:* `103° HFOV`.
  - *Blancos simultáneos:* **`1`**, que **expira** rápidamente tras `ttl_ms` (`~450–750 ms` según dificultad) si no se elimina.
  - *Tamaño relativo:* Pequeño-mediano (`~0.9°–1.4°`).
  - *Movimiento:* Estático (aparece en ángulo aleatorio con retorno visual al centro opcional o encadenado desde última posición).
  - *Vida / impacto:* `1 HP`.
  - *Duración:* `60 s`.
  - *Puntuación / penalización:* Hits antes de expirar (`hits / spawns`), penalizando misclicks. Registrar `RT`, `MT` y `click_before_settle`.
- **Referencias visuales verificadas:**
  - Run de referencia (`Kovaaks - Rank 60 - Reflex Flick - Fair - 6634.2`): <https://www.youtube.com/watch?v=eOhhpZ0RXqg>

---

## 3. Esquema `ScenarioSpec` para Blood (`adrenalina`) y Prioridad Fase 2/3

Para replicar todos los escenarios anteriores **sin hardcodear 30 mapas**, el motor en Blood (`src/scenarios/`) debe exponer una única estructura declarativa `@repr(C)`/config:

```text
ScenarioSpec {
  id: str,                        // ej. "static_1w6ts", "reac_cfs_inv"
  pillar: Pillar,                 // Static | Dynamic | Linear | Smooth | Reactive | Switching | Movement | TacFPS
  hfov_deg: f64,                  // Defecto 103.0 (OW16:9); 125.0 opcional en psalmTS
  arena_kind: ArenaKind,          // FlatWall | WideWall | CornerPeek | OpenCylinder | Dome3D | Pentagon
  parallel_walls: bool,           // Estándar VT S5 (límite 1D sin perspectiva)
  wall_repel_strength: f64,       // Técnica cloverRawControl / VT S5 (0 = rebote duro)
  target_collision: bool,         // false por defecto (VT S5)
  concurrent_targets: u32,        // 1..6
  target_shape: Shape,            // Sphere | Capsule | HeadOnBody
  angular_radius_deg: f64,        // Control directo para DDA (Challenge Point)
  motion: MotionProfile,          // Static | Linear | Diagonal | ParabolicVarG | StrafeInstant | StrafeSmooth | Arc3D
  hp_mode: HpMode,                // OneTap | AutoTTK(hp, regen_per_s) | Invincible | GauntletDecay(stage_s)
  ttl_ms: u32,                    // 0 = infinito; 450..750 en Reflex Flick / Angle Holding
  scoring: ScoringRule,           // Raw | SqrtAcc | ModifiedReload(clip, cost, refund) | TicksPct | KillsFrac
  player_movement: bool,          // true solo en Close LS Dodge / LG Duel
  duration_s: u32,                // Estándar 60 s
}
```

### Orden Prioritario de Implementación (Fase 2 → Fase 3)
1. **Fase 2 (Primer vertical slice D3D11 jugable — 1 escenario):**
   - `1wall6targets small` (valida ray-sphere, `cm/360`, QPC, `RT/MT`, `error_along`, *reload modificado* vs `sqrt(acc)`).
2. **Fase 3A (Core 6 — 1 por cada pilar fundamental):**
   - `1wall6targets small` (Static) + `ww5t` (Static wide-arm).
   - `Pasu` (Dynamic con *wall repel*).
   - `Controlsphere` (Smooth/Control Tracking con `Invincible`).
   - `Close Fast Strafes Invincible` (Reactive con `direction_change_flag` para latencia ms).
   - `voxTS` o `psalmTS` (Target Switching con `AutoTTK` + opción `regen`).
3. **Fase 3B (Expansión táctica y biomecánica — +6 escenarios):**
   - `Pokeball 1w2ts` (aísla *stopping power* sin *panic clicking*), `Floating Heads` (`Linear` TacFPS), `Popcorn` (gravedad variable), `PreciseOrb` (vertical), `Angle Holding` (RT puro en esquina), `Close LS Dodge` (WASD + *mirroring/anti-mirroring*).
4. **Fase 4 (Parametrización DDA / ML):**
   - Ajustar automáticamente `angular_radius_deg`, `speed`, `strafe_switch_hz`, `wall_repel_strength` y `ttl_ms` en tiempo real entre bloques de `60–90 s` mediante el planificador *Challenge Point* / *Contextual Bandit*.
