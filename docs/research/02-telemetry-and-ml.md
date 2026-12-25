# 02 — Investigación: Telemetría, Cinemática y Coaching con ML/IA

Fecha: 2026-12-25  
Pregunta clave: **¿Qué datos exactos debemos registrar y cómo plantear el uso de Machine Learning para diagnosticar defectos y optimizar el tiempo de entrenamiento?**

---

## 1. Taxonomía de Habilidades (Base: Voltaic + Cinemática Motora)

Para que el ML pueda diagnosticar defectos útiles (y no dar solo una "puntuación mágica"), el programa debe mapear cada escenario a sub-habilidades concretas inspiradas en la taxonomía **Voltaic**:

| Categoría | Sub-habilidad | Qué exige biomecánicamente | Transferencia a FPS |
| :--- | :--- | :--- | :--- |
| **Clicking** (discreto) | *Static Clicking* | Flick balístico inicial, freno seco (*stopping power*) y micro-corrección final sobre blanco fijo | Ángulos estáticos, one-taps (Valorant, CS2) |
| **Clicking** (discreto) | *Dynamic Clicking* | Lectura de velocidad, predicción de trayectoria y *click-timing* sobre blanco en movimiento | Rivales haciendo *strafe* o en el aire (Apex, OW2) |
| **Tracking** (continuo) | *Smooth / Precise Tracking* | Velocidad constante, mínima vibración (*jitter*), control de fricción estática | Blancos en movimiento largo/predecible |
| **Tracking** (continuo) | *Reactive Tracking* | Reacción rápida a cambios bruscos de dirección (*AD-AD*), recuperación sin sobre-corrección | Duelos cercanos con strafes evasivos |
| **Target Switching** | *Speed Switching* | Eficiencia de trayectoria encadenada entre múltiples blancos | Limpieza rápida de varios ángulos |
| **Target Switching** | *Evasive Switching* | Equilibrio entre velocidad de flick y micro-tracking al aterrizar | *Team fights* caóticos con blancos móviles |
| **Transversal** | *Micro-adjustments* | Control fino de dedos/muñeca (últimos 5–10% del recorrido) | Corrección a cabeza y estabilidad en *head glitch* |

---

## 2. Esquema de Telemetría (Qué Registrar)

Principio de oro: **guardar el flujo crudo sin pérdida en local** para poder recalcular cualquier nueva métrica o reentrenar modelos en el futuro sin perder sesiones antiguas.

### 2.1 Metadatos de Sesión (`session_meta`)
- `session_id`, `user_id` (local), `timestamp_utc`, `app_version`
- **Hardware y config:** `dpi_reported`, `dpi_calibrated`, `polling_rate_hz`, `cm_per_360`, `fov_deg`, `fov_mode` (`hfov_16_9` / `vfov`), `resolution`, `refresh_rate_hz`, `present_mode`, `raw_input_api`, `accel_curve_id`
- **Escenario:** `scenario_id`, `category`, `difficulty_params` (tamaño, rango angular, velocidad, frecuencia de strafe, nº de blancos)

### 2.2 Flujo 1 — Entrada Cruda de Ratón (1000–8000 Hz)
```text
input_event {
  t_ns: u64,          // QueryPerformanceCounter convertido a ns monotónicos
  dx_counts: i32,     // Cuentas crudas horizontales (sin aceleración SO)
  dy_counts: i32,     // Cuentas crudas verticales
  btn_mask: u16,      // Flancos down/up (LMB, RMB, etc.)
  frame_id: u32,      // Frame en el que se consumió este paquete
}
```
> **Por qué guardar `dx_counts`/`dy_counts` crudos + `cm_per_360`:** permite distinguir cuantización del sensor, desviación real de DPI, *polling rate* efectivo y tiempo exacto de pulsación (*click dwell time*).

### 2.3 Flujo 2 — Estado de Mundo y Cámara (1 por frame renderizado / tick)
```text
world_sample {
  t_sim_ns: u64,
  t_present_ns: u64,  // Para medir frame pacing real y stutters
  frame_id: u32,
  cam_yaw_deg: f32,
  cam_pitch_deg: f32,
  active_targets: [{
    target_id: u32,
    spawn_t_ns: u64,
    yaw_deg: f32,
    pitch_deg: f32,
    angular_radius_deg: f32,
    vel_yaw_deg_s: f32,
    vel_pitch_deg_s: f32,
    direction_change_flag: bool, // Clave para Reactive Tracking
  }]
}
```

### 2.4 Flujo 3 — Eventos Discretos (`trial_events`)
- `TARGET_SPAWN`, `TARGET_DIRECTION_CHANGE`, `SHOT_FIRED` (hit/miss + error angular firmado en ejes *along-path* y *cross-path*), `TARGET_DESTROYED`, `TARGET_EXPIRED`, `ON_TARGET_ENTER` / `ON_TARGET_EXIT`.

### 2.5 Formato de Almacenamiento Recomendado
- Durante el juego: **ring buffer lock-free** en memoria → volcado asíncrono en hilo de I/O a archivo binario plano (cero allocs en el bucle crítico).
- Al terminar la sesión: compactar a **Parquet** (compresión Zstd, lectura columnar directa desde Python/Polars/DuckDB) + índice en **SQLite** para consultas instantáneas de historial.

---

## 3. Métricas Cinemáticas y Features (Respaldadas por la Literatura)

Basado en control motor humano (*Woodworth*, teoría de submovimientos optimizados), estudios con Aim Lab (**Donovan, Listman et al., 2022**, *Frontiers in Human Neuroscience*) y suavidad de movimiento (**Balasubramanian et al., 2012/2015**):

### 3.1 Para Tareas Discretas (Clicking / Target Switching)
1. **Reaction Time (RT) vs Movement Time (MT):**
   - `RT`: tiempo desde `TARGET_SPAWN` hasta el primer inicio de movimiento hacia el blanco (umbral de velocidad angular > ruido basal). Separa percepción/reflejo de ejecución motora.
   - `MT`: desde inicio del movimiento hasta el clic.
2. **Segmentación en Submovimientos:**
   - **Submovimiento primario (balístico):** primer gran pico de velocidad que cubre la mayor parte de la distancia.
   - **Submovimientos correctivos (feedback visual):** picos secundarios de velocidad o cruces por cero de aceleración/jerk tras la desaceleración inicial.
   - *Diagnóstico clave:* jugadores avanzados hacen menos submovimientos o los mezclan de forma continua; principiantes muestran múltiples micro-paradas escalonadas cerca del blanco.
3. **Overshoot / Undershoot firmado (eje *along-path*):**
   - `error_along = dot(pos_fin_primario - target, dir_inicial)`.
   - Positivo → **overshoot** (pasarse); negativo → **undershoot** (quedarse corto). Guardar frecuencia (%) y amplitud en grados.
   - Muy útil para saber si el problema es falta de *stopping power*, exceso de prisa o sensibilidad mal adaptada.
4. **Desviación lateral (*cross-path*) y Eficiencia de Trayectoria:**
   - `efficiency = distancia_recorrida / distancia_recta_ideal` (ideal = `1.0`).
   - Curvatura / arco anormal indica mala postura de muñeca/brazo o diagonal débil.
5. **Click Timing & Dwell:**
   - Diferencia entre *llegar al radio del blanco* y *hacer clic*. Un jugador que ya está sobre el blanco pero tarda 80 ms extra en disparar tiene defecto de **confirmación/clic**, no de flick.
   - *Click-while-moving error:* si el ratón sigue a alta velocidad en el instante del clic (propio de *panic clicking* o *overspeeding*).
6. **Trade-off Velocidad–Precisión (Fitts's Law adaptada / Motor Acuity):**
   - Donovan et al. (2022) demostraron que un solo score agregado mezcla *motor acuity* y estrategia (rápido pero impreciso vs lento pero seguro), y que la ley de Fitts clásica falla al mezclar tamaños de blanco sin separar la cinemática.

### 3.2 Para Tareas Continuas (Tracking)
1. **RMSE angular descompuesto:**
   - **Error de fase / lag:** correlación cruzada temporal entre velocidad de cámara y velocidad del blanco (mide cuántos ms vas por detrás).
   - **Error de ganancia / amplitud:** si te mueves sistemáticamente más rápido (>1.0) o más lento (<1.0) que el blanco.
2. **Suavidad mediante SPARC (Spectral Arc Length — Balasubramanian et al., 2012/2015):**
   - Mide la longitud de arco del espectro de Fourier normalizado del perfil de velocidad:
     $$\lambda_S = -\int_0^{\omega_c} \sqrt{\left(\frac{1}{\omega_c}\right)^2 + \left(\frac{d\hat{V}(\omega)}{d\omega}\right)^2} \, d\omega$$
     donde $\hat{V}(\omega) = V(\omega)/V(0)$ y $\omega_c$ es la frecuencia de corte adaptativa.
   - Más cercano a `0` = movimiento más suave; más negativo = más brusco/irregular (*jitter*). Superior al jerk bruto porque es mucho menos sensible a la duración y amplitud del movimiento.
3. **Dimensionless Jerk Cost:**
   - Derivada tercera de la posición ($\frac{d^3 x}{dt^3}$) normalizada por tiempo y amplitud. Buen indicador complementario de micro-tensión y agarre crispado.
4. **Reactividad ante cambios de dirección (`direction_change_flag`):**
   - Latencia exacta (en ms) desde que el blanco cambia de dirección hasta que el usuario invierte el signo de su velocidad angular.

### 3.3 Métricas Transversales de Sesión
- **Asimetría direccional (8 octantes):** rendimiento moviendo a izquierda vs derecha, arriba vs abajo y diagonales (delata limitaciones de muñeca/brazo, postura o rozamiento del ratón).
- **Curva de fatiga intra-sesión:** pendiente de degradación de `SPARC`, overshoot y `RT` a lo largo de los minutos. Permite recomendar parar o cambiar de escenario **antes** de reforzar malos hábitos.

---

## 4. Cómo Plantear el Machine Learning (Estrategia en 4 Capas)

> [!IMPORTANT]
> **No empezar con Deep Learning de caja negra.** Sin decenas de miles de sesiones etiquetadas, un Transformer desde cero se sobreajustará. El camino profesional es una arquitectura **por capas**, donde cada nivel aporta valor inmediato y alimenta al siguiente.

### Capa 0 — Motor de Diagnóstico Determinista (Día 1, 0 datos previos)
- Reglas claras sobre las features de la sección 3 comparadas contra percentiles propios y referencias por banda de habilidad.
- Ejemplos de salida accionable:
  - *"En flicks largos a la derecha (>25°), haces overshoot el 68% de las veces con 2.4 submovimientos correctivos."*
  - *"Tu tracking suave es sólido, pero tras cada cambio de dirección tardas 245 ms de media (retardo alto)."*

### Capa 1 — Psicometría y Clustering de Defectos (Pocos datos por usuario)
- **IRT (Item Response Theory) / Glicko-2 multi-dimensional:** estima la habilidad latente $\theta_k$ del usuario para cada sub-habilidad (static, dynamic, smooth, reactive, switching, micro) y la dificultad $b$ de cada escenario/parámetro.
- **Clustering no supervisado (GMM / HDBSCAN sobre vectores cinemáticos normalizados):** agrupa tus propios *misses* en modos de fallo reales (p. ej. "underflick + clic prematuro", "arco curvo + sobre-ajuste", "pérdida por fatiga").
- **Calibración personal de sensibilidad (exploratoria):** regresiones simples (Ridge/XGBoost) correlacionando `cm/360` usado con ratio de overshoot, SPARC y tasa de micro-corrección.

### Capa 2 — Currículo Adaptativo (Maximizar Mejora por Minuto)
Aquí está el verdadero valor diferencial del producto:
- **Dynamic Difficulty Adjustment (DDA) con *Challenge Point Framework* (Guadagnoli & Lee):** ajustar continuamente tamaño, distancia, velocidad y erraticidad para mantener una tasa de éxito óptima (p. ej. ~70–85% en fases de precisión, zona de aprendizaje productivo).
- **Contextual Bandits (LinUCB / Thompson Sampling):** elegir qué micro-bloque de 60–90 s va después maximizando la **ganancia de aprendizaje estimada por minuto** en función de:
  - Debilidad actual más alta (vector $\theta_k$).
  - Pendiente reciente de mejora (evitar machacar un ejercicio ya estancado en la sesión).
  - Fatiga estimada (alternar alta exigencia motora y precisión/suavidad).
- **Interferencia Contextual y Práctica Variable (*Shea & Morgan, 1979*; *Wymbs, Bastian & Celnik, 2016*):**
  - Intercalar escenarios variados mejora la **retención y transferencia** frente a bloques repetitivos largos.
  - **Variación controlada de sensibilidad (±10–20%):** la literatura neurobiológica sugiere que pequeñas perturbaciones del mapeo sensoriomotor *después* de consolidar una base ayudan a la adaptabilidad; **NO** debe activarse para principiantes (solo cuando la varianza basal es baja).

### Capa 3 — Modelos Secuenciales Profundos (Cuando exista dataset suficiente)
- **Arquitectura:** `1D-CNN` / `TCN` o `Transformer` ligero sobre ventanas crudas `[dx, dy, dt, err_yaw, err_pitch, target_vel, btn]`.
- **Tareas:**
  - Clasificación automática de micro-patrones sin depender de umbrales rígidos de segmentación.
  - Detección temprana de fatiga o pérdida de foco.
  - Recomendación fina de ejercicios personalizados (generación procedural de trayectorias que ataquen *exactamente* el ángulo o velocidad donde el usuario falla).
- **Despliegue:** entrenar en Python (PyTorch) → exportar a **ONNX** → ejecutar localmente vía `ort` (Rust) entre rondas o sesiones (cero latencia en mitad del disparo y privacidad total).

---

## 5. Riesgos y Errores Comunes a Evitar

- **Optimizar para el "score" en vez de la transferencia:** repetir un único escenario fijo dispara el *highscore* por memorización de spawns, no la puntería real. Solución: *hold-out benchmarks* no vistos por el optimizador.
- **Frío inicial (*cold start*):** en la primera sesión, el ML no sabe nada. Solución: *baseline calibration* de 5 minutos (4 mini-pruebas cortas) que inicialice el perfil $\theta_k$ y la desviación de DPI.
- **Mezclar hardware/sensibilidad sin etiquetar:** un cambio de alfombrilla, ratón o DPI rompe las tendencias si no queda registrado en `session_meta`.

---

## Fuentes Primarias

- Donovan, M., Saul, A., DeSimone, K., Listman, J., Mackey, W., & Heeger, D. (2022) — [*Assessment of human expertise and movement kinematics in first-person shooter games*](https://pmc.ncbi.nlm.nih.gov/articles/PMC9530879/) (*Frontiers in Human Neuroscience*)
- Balasubramanian, S., Melendez-Calderon, A., Roby-Brami, A., & Burdet, E. (2015) — *On the analysis of movement smoothness* (*Journal of NeuroEngineering and Rehabilitation*) — SPARC
- Shea, J. B., & Morgan, R. L. (1979) — *Contextual interference effects on the acquisition, retention, and transfer of a motor skill* (*JEP: Human Learning and Memory*)
- Wymbs, N. F., Bastian, A. J., & Celnik, P. A. (2016) — *Motor Learning through Reconsolidation* (*Current Biology*)
- Guadagnoli, M. A., & Lee, T. D. (2004) — *Challenge Point: A Framework for Conceptualizing the Effects of Various Practice Conditions in Motor Learning*
- Taxonomía Voltaic — Categorías Clicking / Tracking / Switching y benchmarks de puntería
