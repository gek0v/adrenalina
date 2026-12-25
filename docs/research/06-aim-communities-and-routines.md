# 06 — Comunidades, Benchmarks, Rutinas y Autores Clave de Aim Training

Fecha: 2026-12-25  
Ámbito: Fuentes reales verificadas para diseñar el currículo, diagnósticos y UX de `adrenalina`.  
Base científica: ver [07-aim-theory-and-science.md](07-aim-theory-and-science.md).

> [!NOTE]
> Todas las URLs de este documento proceden literalmente de resultados de búsqueda y descargas de esta sesión. Se distingue explícitamente entre **fuentes primarias activas** (`voltaic.gg`, `revosect.com`, `rawinput.net`, `aimlabs.com`, `wiki.kovaaks.com`) y **archivos históricos / espejos comunitarios** (`anima.nz`, `studylib.net`, `scribd.com`, `turky.org`, etc.).

---

## 1. Voltaic (VT)

Comunidad estándar de referencia en benchmarks de puntería para **KovaaK's** y **Aimlabs**, con coaching profesional (*Amped*) y ecosistema de salud junto a **1HP**.

| Recurso | URL verificada | Estado / Formato | Aporte clave | Nivel |
| :--- | :--- | :--- | :--- | :--- |
| **Hub y App oficial** | <https://voltaic.gg> · <https://app.voltaic.gg> · <https://voltaic.gg/app> | Primaria activa (WebApp) | Tracks automáticos de rangos (Iron → Celestial) para KovaaK's y Aimlabs. | Todos |
| **Benchmarks KovaaK's S5** | <https://voltaic.gg/benchmarks/kovaaks_s5> · <https://voltaic.gg/leaderboards/kovaaks_s5> · [Anuncio S5](https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks) · [Sheet S5](https://bit.ly/VTKovaaKsS5) | Primaria activa (Web + Sheet) | 18 escenarios en 3 categorías × 3 subcategorías (incluye híbridas: **Linear**, **Control**, **Stability**). Reglas de diseño (*reload modificado*, *wall repel*, *parallel walls*, *gauntlet*). | Novice / Int / Adv |
| **Directorio de Recursos y FAQ** | <https://voltaic.gg/resources> · <https://voltaic.gg/resources/aim-faq> · <https://voltaic.gg/resources/benchmark-rules> | Primaria activa (Web) | Reglas de validación (FOV, sin pausas), relación *benchmarks* (medir) vs *rutinas* (mejorar), guía de sensibilidad y `cm/360`. | Todos |
| **Fundamental Routines** | <https://voltaic.gg/resources/fundamental-routine> | Primaria activa (Web) | Sesiones equilibradas (~65 min, 16 escenarios) por rango (Iron → GM), empezando por suavidad (`Centering 90 Easy+`) antes de dinámica/velocidad. | Iron → GM |
| **VDIM S5 (Lowgravity56)** | <https://voltaic.gg/resources/vdim-s5-kovaaks> · [Selector versión](https://bit.ly/VDIMchooseVersion) · [KovaaK's S5](https://bit.ly/VDIMkvksS5) · [Aimlabs S3](https://bit.ly/VDIMalS3) | Primaria activa (Web + Docs/Sheets) | *Voltaic Daily Improvement Method*: divide la semana por subcategoría (`clicking-i/ii`, `tracking-i/ii`, `switching-i/ii`). Filosofía explícita de dificultad óptima (ni fácil ni imposible) y sueño/consolidación. | Entry → Astra+ |
| **Rutinas por Juego** | Valorant: [Routine](https://voltaic.gg/resources/valorant-routine) · [Micro Fund.](https://voltaic.gg/resources/valorant-micro-fundamentals) · [Anti-Strafing](https://voltaic.gg/resources/valorant-anti-strafing) · [bardOZ Adv.](https://voltaic.gg/resources/valorant-bardoz-advanced-kovaaks) <br> R6 Siege: [Fund.](https://voltaic.gg/resources/siege-fundamentals) · [Routine](https://voltaic.gg/resources/siege-routine) <br> Arena FPS: [LG 1v1](https://voltaic.gg/resources/arena-lg-1v1-kovaaks) <br> Strafe: [Fund. Strafe](https://voltaic.gg/resources/fundamental-strafe-routine-kovaaks) <br> *Otros (índice VT):* CS2 (`counter-strike-warm-up`), Apex (`apex-2-kovaaks`, `apex-enhanced`), OW2 (`overwatch-2-kovaaks` + héroes), Fortnite (`fortnite-kovaaks`). | Primaria activa (Web) | Rutinas específicas por juego con FOV recomendado (`103` Valorant, `90–110` Source para Apex/Arena FPS). | Todos |
| **Guías Teóricas y Mentalidad** | [Starting Your Aim Journey](https://voltaic.gg/resources/starting-your-aim-journey) · [Muscle Memory (blog)](https://blog.voltaic.gg/muscle-memory/) · [Improvement Mentality](https://blog.voltaic.gg/constructing-an-improvement-based-mentality/) · [Getting Started](https://blog.voltaic.gg/getting-started-with-voltaic/) | Primaria activa (Blog/Guías) | Desmitifica "memoria muscular fija" (control fino generalizable), cómo leer una mala sesión sin abandonar la rutina. | Todos |
| **Salud y Ergonomía (1HP)** | [7 hand/wrist exercises](https://1healthpoint.org/blog/hpforgamers/7-best-hand-wrist-exercises-for-gamers-backed-by-science/) · [Warm up hands](https://1healthpoint.org/blog/hpforgamers/how-to-warm-up-your-gaming-hands/) · [Ergonomics & posture](https://1-hp.org/blog/hpforgamers/esports-health-it-starts-with-ergonomics-and-posture/) | Primaria activa (Web clínica) | Ejercicios reales de mano/muñeca, calentamiento físico y postura codo 90°/muñeca neutra. | Todos |

**Qué incorporar en `adrenalina` de Voltaic:**
1. **Energy score por media armónica:** impedir subir el rango global si una subcategoría está abandonada (exigir las 9 subcategorías o las 6 base para calcular `overall_energy`).
2. **Separación estricta `Benchmark` vs `Training Routine`:** los benchmarks miden habilidad (*hold-out*, 5–10 runs sin DDA), mientras las rutinas entrenan con dificultad adaptativa y sin presión de *highscore*.
3. **Subcategorías híbridas S5 (`Linear`, `Control`, `Stability`):** añadirlas como ejes en el radar de habilidades `theta_k` de `adrenalina`.
4. **Higiene de sesión:** pantalla breve de recordatorio ergonómico/calentamiento y aviso de fatiga/descanso (*sleep consolidation* de VDIM).

---

## 2. Revosect (rA / rAIM)

Comunidad enfocada en progresión técnica exhaustiva de *raw mouse control* y rutinas especializadas por shooter.

- **Fuentes primarias activas:**
  - Sitio oficial: <https://revosect.com>
  - Benchmarks KovaaK's S5: <https://revosect.com/benchmarks>
  - Recursos y rutinas (Valorant, Apex, OW2, CoD/Warzone, Battlefield, CS2, Fortnite): <https://revosect.com/resources>
  - Discord: <https://discord.gg/revosect> · YouTube: <https://youtube.com/@revosect>
  - Resumen verificado de estructura: [bassel-bakr/aim — Revosect](https://bassel-bakr.github.io/aim/wiki/resources/communities/revosect/)
  - Archivo histórico Aimlabs rA sheets (redirección citada en `anima.nz`): `http://bit.ly/ALbenchmarks` (verificar estado antes de depender en producción).

### Comparativa Metodológica: Voltaic vs Revosect

| Dimensión | Voltaic (VT) | Revosect (rA / rAIM) |
| :--- | :--- | :--- |
| **Benchmarks insignia** | KovaaK's **S5** (con híbridas *Linear/Control/Stability*) y Aimlabs **S3**. | KovaaK's **S5** (6 subcategorías: Static/Dynamic, Precise/Reactive, Speed/Evasive); Aimlabs S2 (sheet) / S4 (playlists). |
| **Dificultades** | Novice / Intermediate / Advanced (Iron → Celestial). | Entry / Intermediate / Advanced (rangos propios, no directamente comparables con VT). |
| **Sistema de cálculo** | **Energy** mediante media armónica de la mejor puntuación por subcategoría. | Progresión por umbrales y **VOD obligatorio** para los 2 mejores scores de cada subcategoría en todo rango Advanced. |
| **Volumen y foco** | Menor densidad por sesión, gran adopción estándar en la industria; coaching pago (*Amped*). | Rutinas fuertemente inclinadas hacia Aimlabs y gran cobertura de juegos específicos; coaching anunciado como próximo en su web. |

**Qué incorporar en `adrenalina` de Revosect:**
- **Verificación anti-anomalía:** replicar la lógica de *auditoría de replays* (en `adrenalina`, guardar automáticamente la telemetría completa de cada nuevo PR/récord para detectar posibles bugs de frame pacing, FOV erróneo o *polling* caído).

---

## 3. Autores y Guías Clásicas / Modernas Influyentes

### 3.1 Aimer7 & Tammas (Fundamentos clásicos y *Strafe Aiming*)
- **Aimer7 — *Strafe Aiming 101* (2019, archivo histórico):** [PDF espejo (turky.org)](https://turky.org/aim/aimer7%20guides/Strafe%20Aiming%20101.pdf) · [Guía Steam](https://steamcommunity.com/sharedfiles/filedetails/?id=1845345865) · [Archivo DROPBOX (histórico)](https://www.dropbox.com/s/sggvgbwpz9e5bih/Strafe%20Aiming%20101.pdf?dl=0). Teoría pionera de sincronización movimiento-ratón (`mirroring`, `anti-mirroring`, formas 180°).
- **Aimer7 — *Aim Workout Routines* (2019, archivo histórico):** [studylib.net](https://studylib.net/doc/25458698/kovaak-aim-workout-routines) · [Dropbox (histórico)](https://www.dropbox.com/s/vaba3potfhf9jy1/KovaaK%20aim%20workout%20routines.pdf?dl=0). *Crítica moderna consensuada:* las rutinas de 2019 están **obsoletas** en selección de escenarios (ej. escenarios antiguos de menor calidad que los estándares S5), aunque la teoría base sigue siendo referencia histórica (ver [anima.nz](https://anima.nz/aim-resources/)).
- **Tammas — *Tammas' Routine Addendum* (archivo histórico v1.9/v2):** [Scribd PDF](https://www.scribd.com/document/521582186/Tammas-Routine-Addendum) · [studylib.net](https://studylib.net/doc/27041899/aimer7-routine-addendum). Actualizó Aimer7 reemplazando mapas antiguos e introduciendo criterios claros de progresión. Tammas además colabora en el diseño moderno de **Voltaic S5** (<https://voltaic.gg/news/announcing-the-voltaic-season-5-aiming-benchmarks-beta-for-kovaaks>).
- **Actualización moderna de Strafe Aiming (2026):** [x76 Strafe Aim Guide (Bob)](https://x76.gg/wiki/strafe-aim-guide/).
- **Regla para `adrenalina`:** En escenarios `player_movement = true`, etiquetar automáticamente cada muestra con `mirroring` vs `anti-mirroring` según el signo de `dot(cam_strafe_vel, target_lateral_vel)`.

### 3.2 Bardoz (*The Bardoz Method*)
- **Static Aiming Guide (YouTube, 2021):** <https://www.youtube.com/watch?v=B0Y1KSYxuo4> (`Sixshot` y `1wall6targets small`).
- **Hardware / Sensor / Polling (YouTube):** [How does a mouse work?](https://www.youtube.com/watch?v=qu4uY1ZEX-s) · [Lower Hz IS slower](https://www.youtube.com/watch?v=RxLZyFV0ZQg).
- **Rutina oficial en Voltaic:** [bardOZ Valorant Advanced](https://voltaic.gg/resources/valorant-bardoz-advanced-kovaaks) (`44 min`, `11` escenarios, jugados **a sensibilidad normal y al doble**; regla explícita de **`>= 85%` de precisión** en `1w2ts reload`).
- **Regla para `adrenalina`:**
  1. Segmentar cada flick estático exactamente en las 3 fases de Bardoz: **Flick inicial balístico** → **Micro-corrección** → **Confirmación y clic** (midiendo ms de cada fase).
  2. Ofrecer modo opcional de práctica a `1×` y `0.5×` `cm/360` (doble sensibilidad) para forzar control fino de dedos/muñeca en usuarios intermedios/avanzados.

### 3.3 Viscose (Benchmarks, *Tension Budget* y *Smoothness*)
- **Viscose Benchmarks (2025):** [Artículo Raw Input](https://rawinput.net/resources/viscbenches) · [Google Sheet](https://docs.google.com/spreadsheets/d/1bFAlt6g_Gm8P9RBkcAoObpbIGFwVS5gXIdIK9B_YyZE/edit?pli=1&gid=734094475#gid=734094475) · [Vídeo explicación](https://www.youtube.com/watch?v=VARQNEdQYbw). Diseñados como *herramienta de práctica camuflada de benchmark* (escenarios elegidos por su valor de mejora, no solo de medición).
- **Tension Management Guide (2025):** [Artículo Raw Input](https://rawinput.net/resources/tension) · [YouTube](https://www.youtube.com/watch?v=9JoDMDXVTcg) · [Patreon](https://www.patreon.com/Viscose/posts/tension-guide-131586987). Introduce el **Tension Budget** y el **Lockout** (sobre-tensar al frenar impide micro-ajustar con fluidez hasta recuperarse), liberación de tensión *a mitad del flick* (*sprint → jog*) y presupuestos independientes (**brazo / muñeca / dedos**).
- **Otros ensayos clave en Raw Input:** [Smoothness](https://rawinput.net/resources/smoothness) · [What's the best way to flick?](https://rawinput.net/resources/flick) · [Muscle memory is a myth (kinda)](https://rawinput.net/resources/muscle-memory) · [Mouse accel / RawAccel](https://rawinput.net/resources/mouse-accel) · [How to react faster](https://rawinput.net/resources/reaction-time).
- **Regla para `adrenalina`:** Detectar posible **lockout de tensión** en telemetría: *pico muy alto de desaceleración seguido de pausa > `X ms` y micro-correcciones con jerk elevado (`SPARC` negativo)*. Recomendar soltar tensión a mitad del flick y delegar el ajuste final a muñeca/dedos.

### 3.4 MattyOW (Técnica de alto nivel, *Speed Matching* y *VOD Review*)
- **Speed Matching in Precise Tracking (2025):** [Raw Input](https://rawinput.net/resources/speedmatching) · [YouTube](https://www.youtube.com/watch?v=-7n6q33We28). Diferencia visual/cinemática exacta: **exceso de tensión** = saltos bruscos hacia delante (*overcorrection*); **falta de tensión** = *lag* por detrás y trazo fragmentado. Presión lateral sobre el ratón, evitar clavar hacia abajo en la alfombrilla (*sticky friction*).
- **Fluidity in Static Clicking (2024):** [Raw Input](https://rawinput.net/resources/staticfluidity) · [YouTube](https://www.youtube.com/watch?v=mOsBjfOGMuU). *Roadmapping*, *flick consciousness*, *cluster farming* y desaceleración fluida.
- **How to Pasu (2022):** [Raw Input](https://rawinput.net/resources/pasu) · [YouTube](https://www.youtube.com/watch?v=c1bze50DFus).
- **Linear Clicking / TacFPS (2025):** [Raw Input](https://rawinput.net/resources/linear) · [YouTube](https://www.youtube.com/watch?v=j9Prwf5woDA).
- **Pure Reactivity vs Reactive Tracking (2023):** [Raw Input](https://rawinput.net/resources/purreactivity) · [YouTube](https://www.youtube.com/watch?v=YBbcYMk8-9o).
- **Score Farming vs Cheesing (2024):** [Raw Input](https://rawinput.net/resources/scorefarm) · [YouTube](https://www.youtube.com/watch?v=qe5yyoGGP24).
- **Playlist de guías & VOD Review:** [Guides by MattyOW](https://www.youtube.com/playlist?list=PLqMr3im6WvTQ8Y7q7SCV5r0i_lx4oPaRX) · [How to VOD Review](https://rawinput.net/resources/vod%20review) · [Threshold method](https://rawinput.net/resources/threshold) · [Evasive TS](https://www.youtube.com/watch?v=9YpEKjQE2cU) · [Control Tracking](https://www.youtube.com/watch?v=FNK1LFBBZP8).
- **Regla para `adrenalina`:** Clasificador automático de **tensión excesiva vs insuficiente** en tracking usando `(ganancia_velocidad, lag_ms, SPARC)`:
  - `ganancia > 1.05` + `SPARC` muy negativo + cruces por delante → *alerta de agarre demasiado tenso*.
  - `lag_ms` alto + `ganancia < 0.92` + paradas micro → *alerta de agarre demasiado flojo / pérdida de continuidad*.

### 3.5 PureG, hnA TacFPS, Krascsi, Christmasiscancelled, Minigod y West Proter
- **PureG (Apex / Valorant sharecodes):**
  - Repositorio oficial de *sharecodes*: <https://github.com/officialpure/Resources/blob/main/Sharecodes.md> (incluye `PureG Apex`, `PureG Valorant full`, `PureG warmup`, además de enlaces históricos de Krascsi, BardOZ y Voltaic).
- **hnA TacFPS (*Speed over Accuracy*):**
  - Google Doc original referenciado en comunidad (valor histórico/conceptual): <https://docs.google.com/document/d/1WZbVuSqRiDhY77jsVDOOVaylWtHiKc06S0Xvw2QJveo/edit> *(nota: enlace verificado en resultados de búsqueda; confirmar permisos de lectura pública si se enlaza en UI)*.
  - Filosofía clave: en juegos de bajo TTK (Valorant/CS2), entrenar solo precisión lenta penaliza la velocidad de primer disparo. Alterna fases forzando **velocidad máxima** (aceptando temporalmente menor precisión) para expandir el techo neuromuscular antes de consolidar *stopping power*.
- **Krascsi & Christmasiscancelled:** Coautores de recursos de rutinas focalizadas/por debilidad de Voltaic (archivo en Scribd/Studocu citado en búsquedas; nota sobre plateaus de Krascsi en [anima.nz](https://anima.nz/aim-resources/)). Krascsi también diseñó la lista oficial *Static Clicking* de Voltaic (<https://voltaic.gg/resources/static-clicking-kovaaks>).
- **Minigod (TacFPS / micro-ajustes):**
  - [Valorant Micro Fundamentals (Voltaic)](https://voltaic.gg/resources/valorant-micro-fundamentals) (`24 min`, `12` escenarios).
  - [Steam Workshop: VT MINIGOD Weekly TacFPS Routine 1](https://steamcommunity.com/sharedfiles/filedetails/?id=3227840593).
  - Vídeos: [aim routines doesn't work](https://www.youtube.com/watch?v=Yuro9LSQMjw) · [calm aim is a joke](https://www.youtube.com/watch?v=mRoPfhZ1Tm4).
- **West Proter:** [Playlist Aim Training Tutorials (29 vídeos)](https://www.youtube.com/playlist?list=PLRB9r34UOOS98bDE85da9V2rOLRDgyM6N) (incluye episodios con MattyOW y análisis prácticos de rutinas en Aimlabs).
- **Regla para `adrenalina`:** Implementar un **modo TacFPS `Speed-Push` (`hnA`-style)** donde en un bloque corto (`60 s`) se priorice la latencia `RT + MT` sobre la precisión antes de volver a un bloque de confirmación `>= 85%` (`Bardoz`-style).

### 3.6 Documentación Oficial de Plataformas y Compendios
- **KovaaK's Official Wiki:** <https://wiki.kovaaks.com/> · [Scenario Creation Intro](https://wiki.kovaaks.com/home/KovaaK's/ScenarioCreation/Intro) (arquitectura exacta de 6 perfiles: *Character, Weapon, Bot, Dodge, Aim, Ability* — excelente plantilla conceptual para `adrenalina`).
- **Aimlabs Official & Articles:** <https://aimlabs.com/> · [Tracking Control & Stability Essentials](https://aimlabs.com/articles/aimlabs/looking-to-improve-your-tracking-control-check-out-these-playlists/) · [Grinding vs Intentional Training](https://aimlabs.com/articles/aimlabs/whats-the-difference-between-grinding-and-intentional-training/) · [Balanced Playlist](https://aimlabs.com/articles/aimlabs/how-to-build-a-well-balanced-aim-training-playlist/) · [Smoothness](https://aimlabs.com/articles/aimlabs/what-smoothness-actually-is-and-why-it-makes-everything-else-better/) · [Stop Predicting](https://aimlabs.com/articles/aimlabs/stop-predicting-and-start-reacting-get-better-at-reactive-tracking/).
- **Índices y Compendios Comunitarios:** [bassel-bakr/aim Guides](https://bassel-bakr.github.io/aim/wiki/resources/guides/) · [rawinput.net/resources](https://rawinput.net/resources) · [4BangerKovaaks Playlist Compendium](https://github.com/4BangerKovaaks/kovaaks-playlist-compendium) · [riddbtw/kovaaks-playlists](https://github.com/riddbtw/kovaaks-playlists) · [anima.nz (histórico, sin mantener desde 2021)](https://anima.nz/aim-resources/) · [Corporate Serf (separar velocidad de tamaño)](https://www.youtube.com/watch?v=EqbxpArxYHc).

**Regla extra de `Corporate Serf` para `adrenalina`:** Desacoplar **tamaño de blanco** y **velocidad del bot** en la progresión DDA (p. ej. correr la velocidad de un tier *Hard* sobre el tamaño de un tier *Easy* para adaptar la lectura sin romper la técnica).
