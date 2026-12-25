# 03 — Investigación: Sensibilidad y Conversión `cm/360` entre Juegos

Fecha: 2026-12-25  
Pregunta clave: **¿Cómo copiar exactamente la sensibilidad de otros FPS usando `cm/360` y qué más hay que modelar (FOV, ADS/zoom, DPI real, curvas de aceleración)?**

---

## 1. Fórmula Universal `cm/360`

La métrica física universal independiente del motor de juego y del DPI es **`cm/360`**: cuántos centímetros físicos debe recorrer el ratón sobre la alfombrilla para girar exactamente 360° en el juego.

$$\text{cm/360} = \frac{360 \times 2.54}{\text{DPI} \times \text{Sens} \times \text{Yaw}} = \frac{914.4}{\text{DPI} \times \text{Sens} \times \text{Yaw}}$$

Donde:
- `2.54` convierte pulgadas a centímetros ($360 \times 2.54 = 914.4$).
- `Yaw` son los **grados de rotación horizontal por cada cuenta (*count*) del sensor** cuando `Sens = 1`.
- Para **convertir un `cm/360` objetivo a la sensibilidad de un juego destino**:

$$\text{Sens}_{\text{juego}} = \frac{914.4}{\text{DPI} \times \text{cm/360} \times \text{Yaw}_{\text{juego}}}$$

- Para **convertir directamente del Juego A al Juego B** (manteniendo el mismo DPI físico):

$$\text{Sens}_B = \frac{\text{Sens}_A \times \text{Yaw}_A}{\text{Yaw}_B}$$

- **En nuestro propio aim trainer:** en vez de depender de un número arbitrario, la cámara se mueve directamente desde `cm/360` y `DPI` calibrado:

$$\Delta\text{yaw}_{\text{deg}} = \Delta x_{\text{counts}} \times \frac{914.4}{\text{DPI}_{\text{calibrado}} \times \text{cm/360}}$$

*(Idéntico para `pitch` si el ratio X/Y es 1:1, o multiplicado por un factor `y_x_ratio` configurable).*

---

## 2. Tabla Verificada de Coeficientes `Yaw` (Hipfire)

Todos los coeficientes están contrastados matemáticamente contra valores de referencia reales a **800 DPI**:

| Juego | Motor / Escala | `Yaw` (grados/count por 1.0 de sens) | Verificación (ejemplo 800 DPI) | Notas importantes |
| :--- | :--- | :--- | :--- | :--- |
| **Valorant** | UE4 custom | `0.07` | Sens `0.4` → **40.82 cm/360** | Pitch = Yaw por defecto |
| **Counter-Strike 2 (CS2)** | Source 2 (`m_yaw`) | `0.022` | Sens `1.0` → **51.95 cm/360** | Por defecto `m_yaw = 0.022`; si el usuario juega estirado (4:3) a veces altera `m_yaw` |
| **Apex Legends** | Source modificado | `0.022` | Sens `1.0` → **51.95 cm/360** | Misma escala base de hipfire que CS2 |
| **Overwatch 2** | Motor propio | `0.0066` | Sens `4.24` → **40.85 cm/360** | Equivalente directo a Valorant `0.4` |
| **Call of Duty** *(Warzone / MW)* | IW Engine | `0.0066` | Sens `4.24` → **40.85 cm/360** | Mismo `yaw` base que Overwatch 2 (en hipfire) |
| **Rainbow Six Siege** | AnvilNext | `0.00572957795` *(con `MultiplierUnit=0.02`)* | Sens `5` → **39.90 cm/360** | Derivado de radianes: $\frac{180}{\pi} \times 0.0001$. Fórmula general con `.ini`: `yaw_eff = slider * (MultiplierUnit / 0.02) * 0.00572957795` |
| **Fortnite** | UE5 (% slider) | `0.0055555...` *(por cada 1%)* | Sens `10%` → **20.58 cm/360** | `10%` = `0.10` en slider; `0.5555°/count` al 100% |

> [!WARNING]
> **Ojo con el archivo `.ini` de Rainbow Six Siege y la resolución estirada:**  
> En R6 Siege el slider del juego solo admite enteros, por lo que muchos jugadores editan `MouseSensitivityMultiplierUnit` en `GameSettings.ini` (por defecto `0.02`). Nuestro importador debe aceptar ese campo opcionalmente. Además, en CS2/Valorant/R6 hay que preguntar siempre el **tipo de FOV y relación de aspecto** (p. ej. 4:3 stretched no cambia el `cm/360`, pero sí cambia la *velocidad visual percibida* horizontal).

---

## 3. FOV y ADS/Zoom: Monitor Distance Matching (MDM)

Igualar `cm/360` funciona perfecto en **hipfire**, pero cuando el jugador entra en mira (**ADS / Scope**) el FOV se reduce y mantener el mismo `cm/360` hace que la mira se sienta hiper-rápida. Para replicar sensaciones de ADS entre juegos o dentro del aim trainer, se usa **Monitor Distance Matching (MDM)**:

$$\text{Multiplicador}_{\text{MDM}} = \frac{\arctan\left(\frac{p}{2} \cdot \tan\left(\frac{\text{FOV}_{\text{nuevo}}}{2}\right)\right)}{\arctan\left(\frac{p}{2} \cdot \tan\left(\frac{\text{FOV}_{\text{base}}}{2}\right)\right)}$$

Donde **$p$** es la fracción de la distancia del centro al borde del monitor a igualar:

- **$p = 0$ (0% MDM = *Focal Length Scaling*):** Límite exacto en el centro de la retícula:
  $$\text{Multiplicador}_{0\%} = \frac{\tan\left(\frac{\text{FOV}_{\text{nuevo}}}{2}\right)}{\tan\left(\frac{\text{FOV}_{\text{base}}}{2}\right)}$$
  Mantiene la misma velocidad visual de los píxeles **justo en el crosshair**. Ideal para tracking preciso y micro-correcciones.
- **$p = 1.0$ (100% MDM):** Iguala la distancia física de ratón para llegar hasta el **borde lateral del monitor**. Favorece barridos amplios.
- **$p = 1.33$ / $1.778$:** Equivalente histórico de *Monitor Distance* en 4:3 / 16:9 (*Uniform Soldier Aiming* de Battlefield / *Relative Aim* de Overwatch usa valores según coeficiente).

### Conversión entre Convenciones de FOV
No todos los juegos miden el FOV igual (por ej. **Valorant** usa **103° HFOV 16:9** ≈ **70.53° VFOV**; **CS2** usa **90° HFOV 4:3** ≈ **106.26° HFOV 16:9** ≈ **73.74° VFOV**). Guardar internamente el **FOV vertical real en radianes** evita errores:

$$\text{VFOV} = 2 \cdot \arctan\left(\frac{\tan(\text{HFOV}/2)}{\text{aspect\_ratio}}\right)$$

---

## 4. Dos Detalles del Mundo Real que Casi Todos Ignoran

### 4.1 Desviación Real de DPI (*DPI Deviation*)
Un ratón configurado a "800 DPI" suele rendir en realidad entre **760 y 840 DPI** (±5%) según el sensor, desgaste de los *skates* y altura LOD.  
**Solución dentro del programa (gran feature diferenciadora):** un **asistente de calibración física de DPI** de 15 segundos:
1. El usuario apoya el ratón junto a una regla (p. ej. `0 cm` → `10 cm`).
2. Desliza horizontalmente una distancia conocida $D_{\text{cm}}$ (sin pulsar botones) y pulsa una tecla.
3. El programa calcula `DPI_real = (counts_medidos * 2.54) / D_cm` y corrige el `cm/360` real automáticamente.

### 4.2 Curvas de Aceleración de Ratón (estilo RawAccel)
Algunos jugadores competitivos usan aceleración personalizada por software (`RawAccel` en kernel driver). Conviene soportar dos opciones en `sensitivity`:
- **Modo puro 1:1** (recomendado por defecto).
- **Perfil opcional de curva** (lineal, clásica, *natural*, *motivity* / *synchronous* con cap), aplicable solo al simulador y etiquetado claramente en `session_meta` para no mezclar métricas cinemáticas.

---

## 5. Esquema JSON Sugerido para la Base de Datos de Juegos

Preparado para enchufarse directamente al módulo `sensitivity/` en el futuro:

```json
{
  "schema_version": 1,
  "games": [
    {
      "id": "valorant",
      "name": "Valorant",
      "yaw_deg_per_count": 0.07,
      "pitch_multiplier": 1.0,
      "sens_unit": "scalar",
      "default_hfov_16_9": 103.0,
      "fov_basis": "hfov_16_9",
      "extra_params": []
    },
    {
      "id": "cs2",
      "name": "Counter-Strike 2",
      "yaw_deg_per_count": 0.022,
      "pitch_multiplier": 1.0,
      "sens_unit": "scalar",
      "default_hfov_16_9": 106.26,
      "fov_basis": "hfov_4_3_90",
      "extra_params": [{ "key": "m_yaw", "default": 0.022 }]
    },
    {
      "id": "overwatch2",
      "name": "Overwatch 2",
      "yaw_deg_per_count": 0.0066,
      "pitch_multiplier": 1.0,
      "sens_unit": "scalar",
      "default_hfov_16_9": 103.0,
      "fov_basis": "hfov_16_9",
      "extra_params": []
    },
    {
      "id": "apex_legends",
      "name": "Apex Legends",
      "yaw_deg_per_count": 0.022,
      "pitch_multiplier": 1.0,
      "sens_unit": "scalar",
      "default_hfov_16_9": 104.0,
      "fov_basis": "hfov_4_3_90",
      "extra_params": []
    },
    {
      "id": "call_of_duty",
      "name": "Call of Duty (Warzone / MW)",
      "yaw_deg_per_count": 0.0066,
      "pitch_multiplier": 1.0,
      "sens_unit": "scalar",
      "default_hfov_16_9": 120.0,
      "fov_basis": "hfov_16_9",
      "extra_params": []
    },
    {
      "id": "rainbow_six_siege",
      "name": "Rainbow Six Siege",
      "yaw_deg_per_count": 0.00572957795,
      "pitch_multiplier": 1.0,
      "sens_unit": "integer_slider",
      "default_hfov_16_9": 90.0,
      "fov_basis": "vfov",
      "extra_params": [{ "key": "MouseSensitivityMultiplierUnit", "default": 0.02 }]
    },
    {
      "id": "fortnite",
      "name": "Fortnite",
      "yaw_deg_per_count": 0.00555555556,
      "pitch_multiplier": 1.0,
      "sens_unit": "percent_slider",
      "default_hfov_16_9": 80.0,
      "fov_basis": "hfov_16_9",
      "extra_params": []
    }
  ]
}
```

> **Regla futura para tests:** Cada entrada añadida a `games` deberá incluir un test unitario con al menos un par `(DPI, sens) -> cm/360` contrastado con la comunidad/motor real (tolerancia `< 0.1 cm`).
