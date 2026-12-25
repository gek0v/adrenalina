# 07 — Fundamentos Científicos de Control Motor Aplicados a `adrenalina`

Fecha: 2026-12-25  
Ámbito: Síntesis teórica y traducción matemática directa a heurísticas, diseño de escenarios y currículo adaptativo en `adrenalina`. Complementa [02-telemetry-and-ml.md](02-telemetry-and-ml.md) y [06-aim-communities-and-routines.md](06-aim-communities-and-routines.md).

---

## 1. Ley de Fitts y Límite del *Score* Agregado

- **Fuente primaria:** Fitts, P. M. (1954). *The information capacity of the human motor system in controlling the amplitude of movement*. *Journal of Experimental Psychology*, 47(6), 381–391. DOI: <https://doi.org/10.1037/h0055392>
- **Evidencia específica en FPS (Aim Lab):** Donovan, M., Saul, A., DeSimone, K., Listman, J., Mackey, W., & Heeger, D. (2022). *Assessment of human expertise and movement kinematics in first-person shooter games*. *Frontiers in Human Neuroscience*. URL: <https://pmc.ncbi.nlm.nih.gov/articles/PMC9530879/>
- **Fórmula:**
  $$MT = a + b \cdot ID, \qquad ID = \log_2\!\left(\frac{2A}{W}\right)$$
  donde $A$ es la distancia angular al blanco y $W$ el ancho angular efectivo del blanco.
- **Hallazgo clave para `adrenalina`:**
  - Donovan et al. (2022) demostraron que una puntuación única (`score`) mezcla **agudeza motora** (*motor acuity*) con **estrategia velocidad–precisión** (un usuario que dispara rápido fallando más puede sacar score similar a uno lento pero certero).
  - **Acción concreta en `src/kinematics.blood`:** registrar siempre la dupla `(MT_ms, accuracy_effective)` ajustada por $ID$ real de cada intento (usando la desviación angular efectiva $W_e = 4.133 \cdot \sigma_{\text{endpoint}}$ cuando haya suficientes muestras) y mostrar al usuario **si subió su *skill* real (desplazamiento de la curva Fitts)** o si solo cambió de estrategia en la misma curva.

---

## 2. Modelo de Dos Componentes y Submovimientos Optimizados

- **Fuentes primarias:**
  - Woodworth, R. S. (1899). *The accuracy of voluntary movement*. *Psychological Review: Monograph Supplements*, 3(2). DOI: <https://doi.org/10.1037/h0092992>
  - Meyer, D. E., Abrams, R. A., Kornblum, S., Wright, C. E., & Smith, J. E. K. (1988). *Optimality in human motor performance: Ideal control of rapid aimed movements*. *Psychological Review*, 95(3), 340–370. DOI: <https://doi.org/10.1037/0033-295X.95.3.340>
  - Elliott, D., Hansen, S., Grierson, L. E. M., Lyons, J., Bennett, S. J., & Hayes, S. J. (2010). *Goal-directed aiming: Two components but multiple processes*. *Psychological Bulletin*, 136(6), 1023–1044. DOI: <https://doi.org/10.1037/a0020958>
- **Mecánica:** Un flick dirigido consta de:
  1. **Impulso inicial (balístico / *feedforward*):** rápido, con ruido proporcional a la velocidad (*signal-dependent noise*).
  2. **Submovimientos correctivos (*feedback* visual/propioceptivo):** ajustes finales hacia el centro del blanco.
- **Conexión exacta con la práctica FPS:** El **método Bardoz** ([06-aim-communities-and-routines.md](06-aim-communities-and-routines.md)) es una operacionalización empírica del modelo de Meyer et al. (1988): aterrizar ligeramente cerca (a menudo ligero *undershoot* controlado para evitar el coste de inversión de dirección en un *overshoot*) reduce el tiempo total del segundo submovimiento.
- **Acción concreta en `adrenalina`:**
  - Segmentar cada *trial* discreto en: `RT` (spawn → inicio movimiento), `T_primary` (submovimiento balístico principal), `N_corrective` (picos secundarios / cruces por cero de aceleración) y `T_confirm` (entrada al radio del blanco → clic).
  - Reportar **bias direccional firmado** (`error_along` positivo = *overshoot*, negativo = *undershoot*) porque el *overshoot* exige revertir momento muscular (mayor riesgo de *lockout* de tensión según Viscose).

---

## 3. *Challenge Point Framework* (Dificultad Nominal vs Funcional)

- **Fuente primaria:** Guadagnoli, M. A., & Lee, T. D. (2004). *Challenge point: A framework for conceptualizing the effects of various practice conditions in motor learning*. *Journal of Motor Behavior*, 36(2), 212–224. DOI: <https://doi.org/10.3200/JMBR.36.2.212-224>
- **Principio:** El aprendizaje es máximo cuando la **dificultad funcional** (dificultad nominal del escenario ajustada al nivel actual $\theta$ del usuario) mantiene al sistema motor produciendo **errores interpretables** sin colapsar en frustración o caos.
- **Convergencia con VDIM:** Lowgravity56 formula literalmente esta misma regla en la guía oficial de **VDIM S5** ([voltaic.gg/resources/vdim-s5-kovaaks](https://voltaic.gg/resources/vdim-s5-kovaaks)): los escenarios deben ser *lo bastante difíciles* para señalar exactamente qué falla, pero *no tanto* como para no saber corregir y consolidar malos hábitos.
- **Acción concreta en `adrenalina` (DDA Fase 4):**
  - Ajustar `angular_radius_deg`, `speed` y `strafe_switch_hz` entre bloques para mantener la tasa de acierto/tiempo-en-blanco en la banda objetivo:
    - *Static / Dynamic precision:* `70%–85%` de precisión (por debajo → reducir velocidad o agrandar blanco; por encima de `90%` → achicar blanco o elevar presión temporal).
    - *Reactive Tracking:* `40%–65%` de tiempo en blanco (para que haya errores reactivos reales sin perder la noción de velocidad).
  - **Separación velocidad vs tamaño** (*Corporate Serf*): variar **una sola dimensión a la vez** en DDA para no desdibujar el diagnóstico de causa raíz.

---

## 4. Interferencia Contextual (*Blocked* vs *Interleaved* Practice)

- **Fuente primaria:** Shea, J. B., & Morgan, R. L. (1979). *Contextual interference effects on the acquisition, retention, and transfer of a motor skill*. *Journal of Experimental Psychology: Human Learning and Memory*, 5(2), 179–187. DOI: <https://doi.org/10.1037/0278-7393.5.2.179>
- **Hallazgo:** La práctica **en bloques** (repetir el mismo mapa 20 minutos seguidos) parece rendir mejor *durante* la sesión, pero la práctica **intercalada/aleatoria** genera mejor **retención y transferencia** a situaciones nuevas (como un partido real donde cada duelo tiene ángulo, velocidad y distancia distintos).
- **Acción concreta en `adrenalina` (Planificador / *Contextual Bandit*):**
  - Evitar bloques largos homogéneos por defecto; usar micro-bloques de **`60–90 s`** intercalando subcategorías relacionadas (p. ej. *Static → Micro → Linear → Dynamic → Smooth*).
  - **Excepción controlada (fase inicial):** para usuarios principiantes (*Novice* / Iron–Bronze), permitir mayor proporción en bloques cortos (`2–3 runs` seguidas) hasta estabilizar el patrón motor básico antes de subir la interferencia contextual.
  - **Variación controlada de sensibilidad:** inspirada en `bardOZ` (`1×` y `2×` sens) y reconsolidación sensoriomotora (ver cita de Wymbs et al. 2016 ya listada en [02-telemetry-and-ml.md](02-telemetry-and-ml.md)); activar **solo** cuando el usuario ya tenga varianza basal estable.

---

## 5. Práctica Deliberada (*Deliberate Practice*) vs *Grinding*

- **Fuente primaria:** Ericsson, K. A., Krampe, R. T., & Tesch-Römer, C. (1993). *The role of deliberate practice in the acquisition of expert performance*. *Psychological Review*, 100(3), 363–406. DOI: <https://doi.org/10.1037/0033-295X.100.3.363>
- **Alineación con la comunidad:** Aimlabs distingue directamente [*Grinding vs Intentional Training*](https://aimlabs.com/articles/aimlabs/whats-the-difference-between-grinding-and-intentional-training/), y MattyOW estructura el [*VOD Review*](https://rawinput.net/resources/vod%20review) como el ciclo *identificar defecto concreto → aislar con drill → medir cambio*.
- **Acción concreta en `adrenalina`:**
  - Al finalizar cada sesión o micro-bloque, mostrar **máximo 1–2 directivas focalizadas** en lugar de una pared de 20 gráficos (evita sobrecarga cognitiva). Ejemplo: *"En los últimos 3 min tu `RT` en cambios de dirección subió +42 ms y aumentó el jerk (`SPARC`); cambia a `Smoothbot` suave o descansa 5 min."*

---

## 6. Suavidad, Tensión, Fatiga y Transferencia a Juego Real

- **Suavidad cinemática (`SPARC`):** Balasubramanian et al. (2015), detallado con fórmula en [02-telemetry-and-ml.md](02-telemetry-and-ml.md). Es el puente cuantitativo directo entre *smoothness* (Viscose/MattyOW) y señal digital de ratón a `1k–8k Hz`.
- **Tensión y fatiga neuromuscular:**
  - La literatura práctica de **Viscose** (*Tension Budget & Lockout*) y **MattyOW** (*Speed Matching*, exceso = saltos adelantados, falta = *lag*) coincide con fisiología motora: la co-contracción excesiva degrada la resolución de fuerza fina y acelera la fatiga local.
  - **Regla de parada automática (anti-fatiga):** si dentro de la sesión `SPARC` empeora o `overshoot` y `RT` suben de forma monótona durante `>= 3` runs consecutivas, recomendar **terminar o cambiar a cooldown/juego real** para no fijar compensaciones fatigadas.
- **Límite de transferencia a FPS reales:**
  - Los aim trainers aíslan **control crudo del ratón**; no sustituyen *crosshair placement*, *angle clearing* (*slicing the pie*), *timing* de peeking, lectura de animaciones ni toma de decisiones.
  - **Diseño de UX honesto en `adrenalina`:** incluir una nota y métrica explícita en el perfil *TacFPS* recordando dedicar tiempo equilibrado a *Deathmatch* / juego real, y usar escenarios con **altura de cabeza y esquinas** (`Angle Holding`, `Linear Clicking`, `Microflex`) cuando el objetivo del usuario sea Valorant/CS2/R6.

---

## 7. Matriz Resumen: Teoría → Regla Implementable en `adrenalina`

| Fundamento | Módulo afectado | Regla / Invariante concreta |
| :--- | :--- | :--- |
| **Fitts (1954) + Donovan et al. (2022)** | `src/kinematics.blood` | Separar siempre `MT`, `ID` angular y precisión efectiva $W_e$; nunca juzgar mejora solo por `score`. |
| **Woodworth / Meyer / Elliott** | `src/kinematics.blood` | Segmentar cada flick en `RT`, submovimiento primario, submovimientos correctivos y `T_confirm` + `error_along` firmado. |
| **Challenge Point (2004)** | Planificador DDA (Fase 4) | Mantener éxito en `70–85%` (clicking) y `40–65%` (reactive), variando **1 dimensión a la vez** (tamaño o velocidad). |
| **Contextual Interference (1979)** | Planificador / Bandit | Intercalar micro-bloques de `60–90 s` entre subcategorías (más bloqueado solo para nivel *Novice*). |
| **Deliberate Practice (1993)** | Dashboard / Informe | 1–2 recomendaciones accionables por sesión + *hold-out benchmarks* separados del entrenamiento. |
| **SPARC + *Tension Budget*** | Detector fatiga / tensión | Alertar *exceso* (`gain > 1.05`, SPARC bajo) vs *falta* (`lag` alto, `gain < 0.92`) y parada por fatiga tras degradación sostenida. |
