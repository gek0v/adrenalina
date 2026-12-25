# 09 — Deep Research: Sensitivity Finder, Adaptación Sensoriomotora y Diseño Estadístico

Fecha: 2026-12-25  
Ámbito: Monografía técnica, biomecánica, psicofísica y estadística para el **Sensitivity Finder** de `adrenalina` (`cm/360`, búsqueda empírica, recalibración motora y sensibilidad temporal de entrenamiento).  
Documentos relacionados (sin duplicar): [03-sensitivity-and-cm360.md](03-sensitivity-and-cm360.md), [07-aim-theory-and-science.md](07-aim-theory-and-science.md), [08-aimlabs-plus-and-kovaaks-gap-analysis.md](08-aimlabs-plus-and-kovaaks-gap-analysis.md).

> [!NOTE]
> **Rigor de citación y evidencia:** Todos los DOIs, papers y URLs listados en §7 provienen de verificación directa. Los datos de `data/sessions/` (§3) fueron calculados directamente desde los `.adraw` locales del jugador. Cuando una cifra comunitaria carece de dataset público único descargable, se documenta explícitamente la limitación metodológica.

---

## 1. Taxonomía y Crítica Algorítmica de Métodos Existentes

### 1.1 Comparativa Técnica Profunda

| Herramienta / Protocolo | Algoritmo subyacente | Parámetros clave | Fallo matemático o práctico | Referencia |
| :--- | :--- | :--- | :--- | :--- |
| **PSA Method** (*ioStux*) | Bisección determinista sobre `Low = 0.5*S_base`, `High = 1.5*S_base` (~7 rondas; media iterativa) | Factor de horquilla `0.5 / 1.5`; elección binaria subjetiva | Oráculo humano ruidoso **sin backtracking**: $P(\text{7 aciertos}) = p^7$. Con $p=0.65$, solo **`4.9%`** de probabilidad de no descartar el óptimo. Anclaje rígido en $S_0$, efecto orden `Low→High` y fatiga en rondas 5–7 | [OnlineMouseTester PSA](https://onlinemousetester.com) *(vídeo original ioStux `[sin enlace verificado]`)* |
| **Aimlabs Sensitivity Finder (USF v1)** | Barrido activo de sensibilidad entre rondas con selección basada en score inmediato | Bloques cortos de 60 s con ajuste adaptativo | **Sesgo *"snail sens"* (documentado por la comunidad r/Voltaic y r/aimlab):** los algoritmos guiados por score a corto plazo premian la supresión inmediata de *jitter* y micro-overflicks → empujan a **`50–70+ cm/360`** injugables para 180° y *target switching* | [Aimlabs Mouselabs (2025)](https://aimlabs.com/articles/aimlabs/aimlabs-mouselabs-explained-smarter-sensitivity-finder-better-results/) |
| **Aimlabs Mouselabs (2025)** | **Monitor pasivo** en segundo plano sobre ventana móvil de hasta **100 sesiones**; recalibra cada **7 min** analizando *under/overflicks* y *speed matching* | Sin interrupciones; re-evaluación continua | **Error de identificación causal:** invita a variar la sens *según cómo te sientas hoy* (sueño, energía, foco), confundiendo la **deriva diaria (*readiness*)** con un cambio estructural del óptimo motor | [Aimlabs Mouselabs (2025)](https://aimlabs.com/articles/aimlabs/aimlabs-mouselabs-explained-smarter-sensitivity-finder-better-results/) |
| **Oblivity** (*Steam*) | Escenarios por juego con rotación de sens por ronda a lo largo de **varios días**; ajusta una curva de rendimiento $f(s)$ e incluye escaneo físico de alfombrilla | Multi-día, mapea curva completa vs un solo punto | Caja negra sin separación explícita entre varianza intra-día (*readiness*), calentamiento y efecto *washout* tras cada cambio; exige salir de la rutina normal | [oblivity.app](https://oblivity.app) · [Steam](https://store.steampowered.com/app/1389990/Oblivity__Find_your_perfect_Sensitivity/) |
| **RawAccel** (*driver kernel*) | Curvas continuas velocidad-salida $f(v)$ con **ganancia instantánea** $g(v)=f'(v)$, *coalescing* EMA y anisotropía X/Y | Modos *Linear*, *Natural*, *Motivity*, *Jump*, *LUT* | En curvas crecientes, la baja ganancia inicial **oculta inestabilidad de micro-ajuste** y añade resistencia de arranque; acopla velocidad de mano y ganancia de forma no lineal, dificultando diagnósticos cinemáticos | [RawAccel Guide](https://github.com/RawAccelOfficial/rawaccel/blob/master/doc/Guide.md) · [Viscose: Mouse Accel](https://rawinput.net/resources/mouse-accel) |
| **Sensitivity Randomizer** (*Whisper & El Bad* / nativo) | Multiplicador continuo suavizado (`Type=1`) o escalonado (`Type=0`, p. ej. cada 10 s), rango típico `0.5×–2.0×` | Frecuencia de cambio, distribución, suavizado | Rompe el piloto automático y potencia el *feedback* visual; pero sin etiquetar `gain_instant` en la telemetría contamina estadísticas y, en versión externa (driver *Interception*), choca con anticheats | [Whisperrr/SensitivityRandomizer](https://github.com/Whisperrr/SensitivityRandomizer) |
| **RefleK's** (*FOSS*) | Tracking externo a `125 Hz` + **sensibilidad temporal de entrenamiento** (*error augmentation* opuesto al sesgo) durante 5–10 runs, con reversión obligatoria | `+10%` sens si sobran *overshoots*; `-10%` si sobran *undershoots* | Solo 125 Hz externo (8×–64× menos resolución temporal que `adrenalina`); alerta explícita sobre anticheats kernel (Vanguard/FACEIT) | [RefleK's Docs](https://refleksapp.com/docs/mouse-tracking/) · [RefleK's Research](https://refleksapp.com/research/) |

### 1.2 Por Qué los Algoritmos de Score Puro Empujan al "Snail Sens"

Sea $y(s) = \text{Score}(s)$ en una tarea de 60 s evaluada **sin** restricción de amplitud de alfombrilla ni penalización de `MT` / `reactive_latency_ms`:

- En micro-control inmediato (sin entrenamiento previo en la nueva sens), la **varianza del temblor motor** ($\sigma_{\text{hand}}$) se escala linealmente con la ganancia: $\sigma_{\theta} = G \cdot \sigma_{\text{hand}}$ (donde $G \propto 1 / \text{cm/360}$).
- Reducir $G$ (subir `cm/360`) **reduce mecánicamente** el ruido angular $\sigma_{\theta}$ en el primer minuto, *antes* de que el jugador note el coste en fatiga de brazo, resets de alfombrilla o lentitud en giros de `>90°`.
- **Consecuencia:** un buscador que solo mire `accuracy`, `RMSE` o `ToT%` en escenarios acotados (`±20°`) exhibe un **óptimo artificial desplazado hacia `cm/360` muy altos** (*snail sens*).
- **Solución arquitectónica en `adrenalina`:** incluir **simultáneamente** en la función objetivo: (a) `MT`/`TTK`/`reactive_latency_ms` y `signed_lag_bias_deg` (que penalizan sens excesivamente lenta), (b) una **restricción física dura** $\text{cm/360} \le 1.8 \times W_{\text{pad, útil}}$ (mínimo `180°` en un barrido cómodo desde el centro), y (c) evaluación multi-pilar (*clicking* + *tracking* / *switching*).

### 1.3 Consenso de Comunidades y Autores Clave

- **Voltaic / Viscose:** no existe una única *"sensibilidad nativa mágica"* codificada en tu cerebro; existe un **rango biomecánico funcional** dependiente del agarre, tamaño de mano y demanda angular del juego. Practicar con sensibilidades ligeramente distintas **mejora** la adaptabilidad sin destruir control previo ([Voltaic: Muscle Memory](https://blog.voltaic.gg/muscle-memory/) · [Viscose: Muscle Memory](https://rawinput.net/resources/muscle-memory)).
- **Bardoz (entrenamiento `1× / 2×`):** alterna sensibilidad base y doble (`0.5× cm/360`) para exponer temblor y entrenar micro-control fino en dedos/muñeca (ver [06-aim-communities-and-routines.md](06-aim-communities-and-routines.md)).
- **MattyOW (aislamiento muscular):** recomienda **fijar** la sensibilidad en partidas competitivas pero usar **sens alta** temporalmente para aislar muñeca/dedos y **sens baja** para velocidad/resistencia de brazo.

---

## 2. Neurociencia, Psicofísica y Biomecánica Cuantitativa

### 2.1 Evidencia Peer-Reviewed en Targeting FPS y Ganancia C-D

1. **Targeting 3D en primera persona vs puntero 2D:** **Boudaoud, Spjut & Kim (NVIDIA, ACM CHI '22)** ([arXiv:2203.12050](https://arxiv.org/abs/2203.12050)) demostraron que la conversión **desplazamiento físico → rotación de cámara** (`cm/360`) no obedece los parámetros clásicos de *Control-Display (C-D) gain* de escritorio. Identificaron una **curva en U estadísticamente significativa**: sensibilidades excesivamente altas disparan los *overshoots* y el coste de micro-corrección, mientras que sensibilidades excesivamente bajas degradan el tiempo de barrido y el *throughput* de Fitts.
2. **Impacto de C-D Gain y cuantización:** **Casiez, Vogel, Balakrishnan & Cockburn (2008)** ([DOI: 10.1080/07370020802278163](https://doi.org/10.1080/07370020802278163)) establecieron los dos límites duros de la curva U en dispositivos de apuntado:
   - **Límite superior (ganancia muy alta / `cm/360` muy bajo):** *motor-space quantization* — cada movimiento mínimo de la mano salta más píxeles/grados que el radio del blanco (*overshooting* e inestabilidad).
   - **Límite inferior (ganancia muy baja / `cm/360` muy alto):** *workspace clutching* — levantar y recolocar el ratón añade penalizaciones discretas de `~250–400 ms` por *clutch*, además de aumentar la fatiga de hombro/antebrazo.
3. **Ganancia vs rotación (generalización global en el cerebro):** **Krakauer, Pine, Ghilardi & Ghez (2000)** ([DOI: 10.1523/JNEUROSCI.20-23-08916.2000](https://doi.org/10.1523/JNEUROSCI.20-23-08916.2000)) probaron que el aprendizaje de una **transformación de ganancia** (escalar la amplitud del movimiento = cambiar `cm/360`) **se generaliza completamente en todas las direcciones** escalando la velocidad pico, a diferencia de una rotación angular (aprendizaje local). **Conclusión:** cambiar `cm/360` es neurobiológicamente *barato*; el mito de "tirar 2 años de memoria muscular" es falso.
4. **Reconsolidación y variabilidad motora:** **Wymbs, Bastian & Celnik (2016)** ([DOI: 10.1016/j.cub.2015.11.066](https://doi.org/10.1016/j.cub.2015.11.066)) demostraron que reactivar una habilidad motora consolidada introduciendo **variabilidad sensoriomotora** acelera notablemente el aprendizaje frente a la repetición constante rígida.
5. **Amplificación del error (*Error Augmentation*):** **Emken & Reinkensmeyer (2005)** ([DOI: 10.1109/TNSRE.2004.843173](https://doi.org/10.1109/TNSRE.2004.843173)) y **Patton, Wei, Bajaj & Scheidt (2013)** ([DOI: 10.1371/journal.pone.0046466](https://doi.org/10.1371/journal.pone.0046466)) demostraron que amplificar temporalmente el error cinemático acelera la recalibración del modelo interno ([Krakauer et al., 2019](https://doi.org/10.1002/cphy.c170043)).

### 2.2 Modelo *Dual-Rate* de Adaptación (Smith, Ghazizadeh & Shadmehr, 2006)

El modelo de dos escalas temporales ([DOI: 10.1371/journal.pbio.0040179](https://doi.org/10.1371/journal.pbio.0040179)) explica **exactamente** por qué los finders de 1 sesión mienten y cuánto *washout* requiere un experimento A/B:

$$x_f(n+1) = A_f \, x_f(n) + B_f \, e(n)$$
$$x_s(n+1) = A_s \, x_s(n) + B_s \, e(n)$$
$$x(n) = x_f(n) + x_s(n), \qquad e(n) = r(n) - x(n)$$

con restricciones biológicas $0 < A_f < A_s < 1$ y $B_f > B_s > 0$ (parámetros típicos de alcance: $A_f \approx 0.59\text{–}0.92$, $B_f \approx 0.21$; $A_s \approx 0.992$, $B_s \approx 0.02$):

- **Proceso rápido $x_f$ (*labile*):** aprende en segundos/pocas decenas de *trials*, pero **decáe rápido** entre pausas o sesiones. Explica la sensación de *"al principio iba largo/corto y a los 2 minutos ya voy fino"* y el **efecto novedad** (alta atención visual temporal).
- **Proceso lento $x_s$ (*stable*):** aprende despacio a través de **cientos de *trials* y múltiples días**, y resiste el olvido. Es el verdadero responsable de la **retención** y de si una sensibilidad es genuinamente superior.
- **Recuperación espontánea (*spontaneous recovery*):** tras cambiar de `A → B` y volver a `A` por poco tiempo, si descansas, tu salida tiende a rebotar hacia la memoria lenta previa. **Regla directa para `adrenalina`:**
  1. Descartar los primeros **10–15 s** (o `5–10` *trials*) de cada cambio de sens como **`washout`** ($x_f$ transitorio), usándolos para estimar la tasa de aprendizaje $B_f$ del usuario.
  2. **No declarar ganadora permanente** una sensibilidad con menos de **`3` días distintos** (donde $x_s$ ya contribuye de forma estable).

### 2.3 Umbrales Psicofísicos (JND / Weber) y Biomecánica Física

- **Escala logarítmica obligatoria ($\log(\text{cm/360})$):** la percepción humana de velocidad/ganancia sigue aproximadamente la **ley de Weber-Fechner** — el cambio mínimo perceptible (*Just Noticeable Difference*) es **multiplicativo**, no aditivo (`+2 cm` en `20 cm` = **`+10%`**, mientras que `+2 cm` en `60 cm` = **`+3.3%`**). Por ello **todo barrido, GP y delta** debe operar en **`log(cm/360)`**.
- **Por qué `±10–15%` es el paso mínimo útil en A/B:** diferencias de `±2–3%` caen por debajo o cerca de la variación diaria de **fricción física** (humedad sobre alfombrilla de tela, desgaste de PTFE, sudoración) y del propio **error típico de DPI nominal (`±5%`)**.
- **Acoplamiento `cm/360` ↔ articulación ↔ agarre:**
  - **Brazo (`≥ 45 cm`):** alto rango de movimiento estable y menor varianza lateral; requiere más espacio de alfombrilla y sufre más *clutching*.
  - **Muñeca (`28–45 cm`):** equilibrio entre aceleración y control fino en conos `10–25°`.
  - **Dedos / *fingertip* (`18–32 cm`):** mínima inercia para micro-ajustes verticales y rápidos; castiga cualquier tensión excesiva (*tension lockout*).
  - **Error de DPI nominal:** un sensor de `1600 DPI` que mide `1680` (`+5%`) desplaza silenciosamente `40 cm` a `38.1 cm`. La **calibración física con regla** (`DPI_real = abs(sum_dx) * 2.54 / D_cm`) es prerrequisito obligatorio.

### 2.4 Rangos Profesionales de Referencia (`ProSettings` / `SensLab`)

| Arquetipo | Juegos | eDPI típico pro | Mediana / Rango `cm/360` | Sub-habilidad dominante |
| :--- | :--- | :---: | :---: | :--- |
| **TacFPS** | VALORANT | `180–320` *(mediana ~224–267)* | **47–58 cm** | Pre-aim, *stopping power*, micro-flick `1-tap` |
| **TacFPS** | CS2 | `680–1000` *(mediana ~800)* | **~52 cm** | *Counter-strafe*, *angle holding*, spray |
| **BR / Híbrido** | Apex Legends | `960–1200` *(mediana ~1040–1120)* | **38–40 cm** | Tracking continuo + movimiento vertical y 180° |
| **Hero Shooter** | Overwatch 2 | `4000–6800` *(escala 800 DPI)* | **30–35 cm** *(Hitscan ~37; Tank/Proj ~28–32)* | Tracking 3D, switches frecuentes, verticalidad |
| **Arena FPS** | Quake / Diabotical | Variable | **20–35 cm** | Reactividad cercana y seguimiento rápido continuo |

*Fuentes:* [ProSettings Valorant](https://prosettings.net/lists/valorant/) · [SensLab](https://senslab.pro) *(los rangos por rol en OW2/Quake reflejan medianas comunitarias consolidadas).*

### 2.5 Escalado por FOV (*MDM `0%` vs `100%` vs `360°`*)

Ver base en [03-sensitivity-and-cm360.md](03-sensitivity-and-cm360.md):
- **`cm/360` (`hipfire`):** preserva ángulos 3D físicos del entorno.
- **MDM `0%` (*Focal Length*):** $\tan(\text{FOV}_z/2) / \tan(\text{FOV}_b/2)$. Iguala velocidad de pantalla en el **centro exacto**; el *aspect ratio* se cancela. Ideal para ADS/tracking preciso.
- **MDM `p > 0` (ej. `100%` borde horizontal):** **siempre usar `HFOV`**, nunca `VFOV`. En `16:9` (`70.53° VFOV → 35° VFOV`, `p=1.0`), el multiplicador real HFOV es **`0.5684`**, mientras que usar `VFOV` da **`0.4962`** (**`-12.7%` de error**).

---

## 3. Evidencia Empírica en los Datos Reales de `adrenalina` (`27` sesiones)

Se analizaron las **27 partidas reales** registradas en `data/sessions/sessions.csv` + `.adraw` (cero overflows). Durante las primeras 5 rondas de `1w6ts [MED]` (`02:11–02:48`), el jugador usó físicamente **`1600 DPI`** con la app configurada en `800 DPI` → **`20.41 cm/360` real** (log: `40.821`). Posteriormente corrigió a **`34.02 cm/360` real** (`1600 DPI · 0.24`).

### 3.1 Comparativa `20.41 cm/360` vs `34.02 cm/360` en `1w6ts [MED]` (rondas completas 60 s)

| Métrica | `20.41 cm/360` (`n=5`) | `34.02 cm/360` (`n=12`) | Delta |
| :--- | :---: | :---: | :---: |
| **Score medio ± SD** | `17,430 ± 760` | **`20,235 ± 937`** | **`+2,805 (+16.1%)`** |
| **Pico (PB)** | `18,550` | **`22,275`** | **`+3,725 (+20.1%)`** |
| **Precisión media** | `95.06%` | `94.56%` | `-0.50 pp` |
| **TTK medio** | `339.3 ms` | **`290.6 ms`** | **`-48.7 ms (-14.4%)`** |
| **Overshoot medio firmado** | `-0.103°` | **`-0.072°`** | **`+0.031°`** *(más cerca de `0°`)* |
| **Overshoot / Undershoot rate** | `27.4% / 31.1%` | **`26.5% / 28.8%`** | **`-0.9 / -2.3 pp`** |
| **`SPARC` (suavidad)** | `-10.77` | **`-9.35`** | **`+1.42` (más suave)** |
| **`LDLJ` (jerk)** | `-30.24` | `-30.27` | `-0.03` |
| **`path_efficiency`** | `1.85` | `1.96` | `+0.11` |

### 3.2 Curva Real de Recalibración del Proceso Rápido (`03:47 → 03:51`)

Justo después de subir `cm/360` un **`+66.7%`** (`20.41 → 34.02 cm`), las 4 primeras rondas consecutivas capturan **en vivo** la firma exacta del proceso rápido $x_f$ de **Smith et al. (2006)**:

| Hora | Ronda # tras cambio | Score | TTK | Overshoot firmado | Interpretación motora |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `03:47:24` | `1` | `18,475` | `316.6 ms` | **`-0.288°`** | *Undershoot* marcado: $x_f$ todavía predice la ganancia vieja (`20.4 cm`) |
| `03:48:40` | `2` | `19,625` | `299.7 ms` | **`-0.152°`** | Mitad del error corregido (~`75 s` de adaptación) |
| `03:50:26` | `3` | `19,800` | `298.4 ms` | **`-0.057°`** | Decaimiento exponencial casi completado (~`3 min`) |
| `03:51:50` | `4` | `20,000` | `295.7 ms` | **`-0.015°`** | $x_f$ convergido; error medio prácticamente nulo |
| `04:14:30` | *(consolidado)* | **`22,275`** | **`266.1 ms`** | **`-0.016°`** | Nuevo techo tras ~`27 min` de consolidación en `34.02 cm` |

> [!WARNING]
> **Por qué esto también demuestra el peligro de un solo día:** el salto `17,430 → 20,235` entre `02:48` y `03:47` mezcla el cambio de sens (`20.4 → 34.0 cm`) con **aprendizaje/calentamiento de la tarea** y **mismo día**. El *Sensitivity Finder* de `adrenalina` debe validar si `34.0 cm` gana contra `30.0 cm` (`-12%`) y `38.1 cm` (`+12%`) usando **bloques aleatorizados en `≥ 3` días distintos** antes de recomendar un cambio permanente.

---

## 4. Diseño Estadístico y Algoritmos Implementables en Python Stdlib

### 4.1 Modelo Lineal Mixto Aproximado (Centrado por Bloque + *Cluster-Robust SE*)

Para diseños *crossover* ([Senn, 2002](https://doi.org/10.1002/0470854596); [Bates et al., 2015](https://doi.org/10.18637/jss.v067.i01)):

$$y_{d,b,k} = \mu + \tau_{s(k)} + \beta_1 \, \text{pos}_{b,k} + u_d + v_{d,b} + \varepsilon_{d,b,k}$$

- **Implementación exacta sin dependencias externas:**
  1. Generar bloques completos permutados con **prohibición de frontera repetida**: `perm[0] != order[-1]`.
  2. Excluir los primeros `10–15 s` (`is_washout = true`) de cada cambio de sens al calcular `y_{d,b,k}`.
  3. **Centrar cada observación por la media de su bloque:** $\tilde{y}_{d,b,k} = y_{d,b,k} - \bar{y}_{d,b}$. Esto cancela exactamente $u_d + v_{d,b}$ (*readiness* del día + nivel del bloque).
  4. Calcular la diferencia pareada por bloque $d_{d,b} = \tilde{y}_{d,b,\text{cand}} - \tilde{y}_{d,b,\text{base}}$ y obtener el error estándar agrupado por día (**cluster-robust SE**):
     $$\text{SE}_{\text{cluster}} = \sqrt{\frac{1}{D(D-1)} \sum_{d=1}^{D} (\bar{d}_d - \bar{d})^2}$$

### 4.2 Optimización Secuencial: GP-UCB / EI en `log(cm/360)` + Thompson + SPRT

| Algoritmo | Ecuación exacta | Parámetros recomendados para `adrenalina` | Cuándo usarlo |
| :--- | :--- | :--- | :--- |
| **Gaussian Process + Expected Improvement** ([Jones et al., 1998](https://doi.org/10.1023/A:1008306431147)) | Kernel **Matérn 3/2** sobre $x = \log(\text{cm/360})$: $k(r) = \sigma_f^2(1+\sqrt{3}r/\ell)\exp(-\sqrt{3}r/\ell)$ con $r=\|x_i-x_j\|$. $\text{EI}(x) = (\mu - f^+ - \xi)\Phi(Z) + \sigma\phi(Z)$ | $\ell = 0.25$ (~`±28% cm/360` correlación), $\sigma_n = 0.04$, $\xi = 0.01$, dominio `[log(18), log(65)]` | **Calibración inicial** cuando el usuario no sabe su rango ideal (requiere resolver sistema $N \times N$ pequeño, $N \le 60$, trivial en Python stdlib con Cholesky) |
| **GP-UCB** ([Srinivas et al., 2010](https://arxiv.org/abs/0912.3995)) | $x_{t+1} = \arg\max[\mu_t(x) + \kappa_t \sigma_t(x)]$ | $\kappa_t = 1.6$ al inicio → decae a `0.8` | Igual que EI, pero **evita probar sensibilidades extremas** que arruinan la sesión |
| **Thompson Sampling** ([Russo et al., 2018](https://doi.org/10.1561/2200000070)) | `5` bandas (`-16%, -8%, base, +8%, +16%`): $\theta_k \sim \mathcal{N}(\hat{\mu}_k, \hat{\sigma}_k^2)$ con *update* Bayesiano Normal-Normal conjugado | Prior $\mu_0=0, \sigma_0=0.10$, ruido $\sigma_{\text{obs}}$ estimado por `MAD` | **Confirmación local de bajo coste** y asignación adaptativa en bloques A/B |
| **SPRT** ([Wald, 1945](https://doi.org/10.1214/aoms/1177731118)) | $\Lambda_n = \frac{\Delta}{\sigma_d^2} \sum_{i=1}^n (d_i - \frac{\Delta}{2})$; límites $A = \ln\frac{1-\beta}{\alpha} \approx +2.77$, $B = \ln\frac{\beta}{1-\alpha} \approx -1.56$ | $\alpha=0.05$, $\beta=0.20$, `MDE` $\Delta = 0.03$ (`3%` en $J_{\text{total}}$) | **Parada temprana** en cuanto se cumplan `D ≥ 2` días y $\Lambda_n \ge A$ (ganadora) o $\Lambda_n \le B$ (sin mejora real) |

### 4.3 Tamaño de Muestra Mínimo (`MDE`, $\alpha=0.05$, potencia `80%`)

$$n_{\text{pares}} \approx \frac{7.85 \cdot \sigma_d^2}{\Delta^2}$$

| $\sigma_d$ intra-par | `MDE = 5%` | `MDE = 3%` | `MDE = 2%` |
| :---: | :---: | :---: | :---: |
| **`6%`** *(score crudo ruidoso)* | `12` pares | `32` pares | `71` pares |
| **`3%`** *(índice compuesto $J_{\text{total}}$)* | `3` pares | **`8` pares** | `18` pares |

*(Nota: incluso en el escenario ideal de `σ = 3%`, en `adrenalina` se exige además `≥ 3` días distintos para evitar el sesgo del día único visto en §3.2.)*

### 4.4 Función Objetivo Multi-Métrica ($J_{\text{total}}$) con Métricas Reales del Repo

Normalizar cada métrica por z-score robusto intra-bloque (`(x - med) / max(1.4826 * MAD, eps)`), orientando el signo para que **mayor = mejor**:

| Familia | Campo exacto en `adrenalina` | Signo | Clicking/Switch | Tracking | Función |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Resultado** | `acc_or_tot` / `avg_ttk_ms` | `↑ acc/ToT`, `↓ ttk` | `0.25` | `0.25` | Bloquea *"suavidad lenta sin acertar"* |
| **Exactitud** | `mean_shot_error_deg` / `angular_rmse_deg` | `↓` | `0.10` | `0.20` | Error geométrico puro |
| **Suavidad** | `sparc`, `log_dimensionless_jerk` | `↑` | `0.15` (`0.10/0.05`) | `0.20` (`0.12/0.08`) | Detecta *jitter* / tensión excesiva |
| **Control balístico** | `\|mean_signed_error_ratio\|`, `overshoot/undershoot_rate` | `↓` | `0.15` | — | Separa *overshoot* vs *undershoot* |
| **Micro-ajuste y clic** | `corrective_ms`, `\|timing_offset_ms\|` | `↓` | `0.15` (`0.10/0.05`) | — | Penaliza corrección larga o clic precoz/tardío |
| **Fase y reactividad** | `\|signed_lag_bias_deg\|`, `reactive_latency_ms` | `↓` | — | `0.20` (`0.10/0.10`) | Bloquea el sesgo *"snail sens"* |
| **Pathing / decisión** | `path_efficiency` (`→1`), `optimal_choice` | `↓ / ↑` | `0.10` (`0.07/0.03`) | `0.05` | Evita contaminar con rutas malas |
| **Fatiga** | `max(0, rmse_q4-rmse_q1)`, `max(0, tot_q1-tot_q4)` | `↓` | `0.10` | `0.10` | Descarta sens que agote brazo/muñeca |

---

## 5. Auditoría Línea por Línea de `adrenalina` (8 Hallazgos Exactos)

| Prio | Archivo y línea | Defecto exacto encontrado | Impacto numérico / real | Arreglo concreto |
| :---: | :--- | :--- | :--- | :--- |
| **P0** | [src/sensitivity.blood:101-109](../../src/sensitivity.blood#L101-L109) vs [ml/sens_finder.py:86-97](../../ml/sens_finder.py#L86-L97) | Blood divide `p` entre `2.0` (`(p/2)*tan(fov/2)`); Python usa `p*tan(fov/2)`. Además [src/sens_tools.blood:266](../../src/sens_tools.blood#L266) pasa `VFOV` en vez de `HFOV` | Para `p=1.0`, `16:9` (`70.53°→35° VFOV`): real HFOV = **`0.5684`**, Python VFOV = **`0.4962`** (`-12.7%`), Blood = **`0.4601`** (`-19.1%`) | Unificar ambos en fórmula `HFOV` con `aspect_ratio` explícito + test cruzado Blood↔Python para `p ∈ {0.0, 0.5, 1.0, 1.778}` |
| **P0** | [src/sens_tools.blood:66-74](../../src/sens_tools.blood#L66-L74) | `dpi_calib_add_dx` suma `abs(dx_counts)` | Temblores o retrocesos junto a la regla **inflan artificialmente** el DPI medido | Acumular `sum_dx` con signo (`abs(sum_dx)`) y reportar `backtrack_ratio = (sum_abs - abs(sum_dx)) / sum_abs` |
| **P0** | [ml/sens_finder.py:249-330](../../ml/sens_finder.py#L249-L330) | `evaluate_ab_sweep` usa `abs(fatigue_delta)` | **Penaliza calentar** (`Q4 > Q1`) exactamente igual que fatigarse (`Q4 < Q1`) | Cambiar a degradación unilateral: `max(0.0, rmse_q4 - rmse_q1)` y `max(0.0, tot_q1 - tot_q4)` |
| **P1** | [ml/sens_finder.py:130-211](../../ml/sens_finder.py#L130-L211) | `analyze_passive_window`: no filtra por `context_key`, ignora *tracking* (`lag`, `reactive_latency`, `rmse`), y usa umbrales fijos | Mezcla las sesiones de `20.4 cm` con `34.0 cm` y queda ciego para Apex/OW2 | Filtrar por `context_key` (`cm360 ± 1%`), añadir rama *tracking*, exigir IC 95% del sesgo firmado y normalizar fatiga por `MAD` del mapa |
| **P1** | [src/sens_tools.blood:139-203](../../src/sens_tools.blood#L139-L203) | `SensSweepState` solo guarda `count` y `sum` (cero varianza, cero *washout*, umbral `/best_m` roto con negativos) | Puede declarar `WINNER` con `2` runs/banda pese a `σ = 10%` o fallar con `SPARC < 0` | Añadir `sum_sq` (varianza Welford), índice de bloque, flag `is_washout` y delegar veredicto final a `ml/sens_finder.py` |
| **P1** | [ml/sens_finder.py:224-228](../../ml/sens_finder.py#L224-L228) | `generate_ab_block_order` permite `...A | A...` en frontera de bloques | Introduce *carryover* asimétrico | Asegurar `block[0] != order[-1]` al permutar |
| **P1** | [ml/sens_finder.py:28-30](../../ml/sens_finder.py#L28-L30) | `MIN_PASSIVE_RUNS=6`, `MIN_DISTINCT_DAYS=2` | Potencia insuficiente para `MDE = 3%` (§4.3) y vulnerable a efecto día (§3.2) | Subir a `MIN_PASSIVE_RUNS=18`, `MIN_DISTINCT_DAYS=3` para cambio permanente + `SPRT` |
| **P2** | [src/sens_tools.blood:237-249](../../src/sens_tools.blood#L237-L249) | Multiplica por `1.11` para `-10%` sens vs Python `/ 0.90` (`1.1111...`) | Deriva menor `0.1%` entre UI y suite Python | Unificar a `base / 0.90` |

---

## 6. Roadmap Accionable de Implementación (Sin Saturar la UI)

1. **Bloque P0 (corrección matemática pura):** arreglar `mdm_multiplier` (Blood + Python + `HFOV`), `dpi_calib_add_dx` neto con `backtrack_ratio`, y `fatigue_delta` unilateral (`max(0, degradación)`), más `base / 0.90` en `sens_tools.blood`.
2. **Bloque P1 (rigor estadístico en `ml/sens_finder.py`):** filtro por `context_key`, rama *tracking* (`lag`, `reactive_latency`), pesos multi-métrica §4.4 (`corrective_ms`, `timing_offset_ms`, `path_efficiency`, `optimal_choice`), centrado por bloque + *cluster-robust SE*, `block[0] != prev[-1]`, descarte de `washout` (`10–15 s`) y `MIN_DISTINCT_DAYS = 3`.
3. **Bloque P2 (búsqueda secuencial y UX mínima):** implementar **Thompson Sampling** (`5` bandas locales) + **SPRT** ($\alpha=0.05, \beta=0.20, \Delta=0.03$) y **GP-UCB** opcional (Matérn 3/2 en `log cm/360`) con una única insignia en `SENS TOOLS`: `OK` / `FATIGA` / `DRILL TEMP` / `CAMBIO PERMANENTE (IC 95%)`.

---

## 7. Referencias Verificadas

- **Boudaoud, Spjut & Kim (NVIDIA, ACM CHI '22):** *Mouse Sensitivity Effects in First-Person Targeting Tasks* — <https://arxiv.org/abs/2203.12050>
- **Smith, Ghazizadeh & Shadmehr (2006):** *Interacting Adaptive Processes with Different Timescales Underlie Short-Term Motor Learning*, *PLoS Biology* 4(6):e179 — <https://doi.org/10.1371/journal.pbio.0040179>
- **Casiez, Vogel, Balakrishnan & Cockburn (2008):** *The Impact of Control-Display Gain on User Performance in Pointing Tasks*, *Hum.–Comput. Interact.* 23(3):215–250 — <https://doi.org/10.1080/07370020802278163>
- **Krakauer, Pine, Ghilardi & Ghez (2000):** *J. Neurosci.* 20(23):8916–8924 — <https://doi.org/10.1523/JNEUROSCI.20-23-08916.2000>
- **Krakauer, Hadjiosif, Xu, Wong & Haith (2019):** *Compr. Physiol.* — <https://doi.org/10.1002/cphy.c170043>
- **Wymbs, Bastian & Celnik (2016):** *Current Biology* 26(3):338–343 — <https://doi.org/10.1016/j.cub.2015.11.066>
- **Emken & Reinkensmeyer (2005):** *IEEE TNSRE* — <https://doi.org/10.1109/TNSRE.2004.843173>
- **Patton, Wei, Bajaj & Scheidt (2013):** *PLOS ONE* 8(1):e46466 — <https://doi.org/10.1371/journal.pone.0046466>
- **Senn (2002):** *Cross-over Trials in Clinical Research*, Wiley — <https://doi.org/10.1002/0470854596>
- **Bates, Mächler, Bolker & Walker (2015):** *J. Stat. Softw.* 67(1) — <https://doi.org/10.18637/jss.v067.i01>
- **Jones, Schonlau & Welch (1998):** *J. Glob. Optim.* — <https://doi.org/10.1023/A:1008306431147>
- **Srinivas, Krause, Kakade & Seeger (2010):** *ICML 2010* (GP-UCB) — <https://arxiv.org/abs/0912.3995>
- **Russo, Van Roy, Kazerouni, Osband & Wen (2018):** *Found. Trends Mach. Learn.* 11(1):1–96 — <https://doi.org/10.1561/2200000070>
- **Wald (1945):** *Ann. Math. Statist.* 16(2):117–186 (SPRT) — <https://doi.org/10.1214/aoms/1177731118>
- **Aimlabs Mouselabs (2025):** <https://aimlabs.com/articles/aimlabs/aimlabs-mouselabs-explained-smarter-sensitivity-finder-better-results/>
- **Oblivity:** <https://oblivity.app> · <https://store.steampowered.com/app/1389990/Oblivity__Find_your_perfect_Sensitivity/>
- **RefleK's:** <https://refleksapp.com/docs/mouse-tracking/> · <https://refleksapp.com/research/>
- **RawAccel Guide:** <https://github.com/RawAccelOfficial/rawaccel/blob/master/doc/Guide.md>
- **Sensitivity Randomizer:** <https://github.com/Whisperrr/SensitivityRandomizer>
- **Voltaic / Raw Input:** <https://blog.voltaic.gg/muscle-memory/> · <https://rawinput.net/resources/muscle-memory> · <https://rawinput.net/resources/mouse-accel>
- **ProSettings / SensLab:** <https://prosettings.net/lists/valorant/> · <https://senslab.pro>
