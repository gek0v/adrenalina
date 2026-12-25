# 01 — Investigación: Plataforma, Motor y Latencia de Entrada

Fecha: 2026-12-25  
Pregunta clave: **¿Con qué tecnología construir el aim trainer?** (Web vs Unity vs Unreal Engine vs Godot 4 vs Motor propio desde cero).

---

## 1. Requisitos Técnicos No Negociables de un Aim Trainer

A diferencia de un juego narrativo o un RPG, un entrenador de puntería serio necesita una geometría muy simple pero unas garantías de **entrada y tiempo** extremas:

1. **Input crudo sin aceleración ni suavizado del SO:** Lectura directa de cuentas físicas (*counts*) del sensor, independiente de la sensibilidad/curva de Windows (*Enhance Pointer Precision*).
2. **Soporte real de polling alto (1000 Hz, 4000 Hz, 8000 Hz):** A 8000 Hz llega un paquete cada **125 µs**. Si el bucle de eventos bloquea o satura el hilo, caen los FPS o se pierden micro-movimientos.
3. **Timestamps de alta resolución monotónicos:** Para calcular velocidad, aceleración, *jerk* y *SPARC* sin ruido artificial.
4. **Latencia input-to-photon mínima y *frame pacing* uniforme:** Sin colas de frames ocultas ni acumulación forzada a 1 frame.
5. **Integración limpia con telemetría y ML:** Export rápido de miles de muestras/segundo e inferencia local opcional sin congelar el render.

---

## 2. Qué ocurre realmente con el ratón en Windows vs Navegador

### 2.1 Stack Nativo Win32 (`WM_INPUT` + `GetRawInputBuffer` + `QPC`)
- **API:** `RegisterRawInputDevices` con `RIDEV_NOLEGACY` (o manejando eventos propios) y lectura por lotes mediante **[`GetRawInputBuffer`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getrawinputbuffer)**.
- **La trampa de los 8000 Hz:** Llamar a `GetRawInputData` mensaje a mensaje en el bucle `PeekMessage` satura la cola con 8.000 cambios de contexto/locks por segundo y desploma el framerate al mover rápido el ratón.
- **Solución real (usada en Valorant, motores modernos y recomendada aquí):** `GetRawInputBuffer` drena **múltiples structs `RAWINPUT` en una sola llamada por lotes**.
- **Reloj:** `QueryPerformanceCounter` (**QPC**) ofrece resolución sub-microsegundo (TSC/HPET) para sellar cada lote/paquete y medir *inter-arrival jitter* real.

### 2.2 Stack Web (Pointer Lock + `pointerrawupdate` + `getCoalescedEvents`)
- **Input crudo:** `element.requestPointerLock({ unadjustedMovement: true })` solicita al SO desactivar la aceleración balística, pero es ***best-effort***: puede fallar con `NotSupportedError` o hacer fallback según navegador/SO/plataforma ([MDN Pointer Lock](https://developer.mozilla.org/en-US/docs/Web/API/Element/requestPointerLock)).
- **Alta frecuencia:** [`pointerrawupdate`](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointerrawupdate_event) y [`getCoalescedEvents()`](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/getCoalescedEvents) intentan exponer los paquetes intermedios entre frames, pero el hilo principal de JavaScript sigue expuesto a:
  - Coalescencia del compositor/evento del navegador en 4k–8k Hz.
  - Pausas de Garbage Collection (GC) y jitter de `requestAnimationFrame`.
  - Redondeo/jitter de seguridad en `performance.now()` (reducido sin *Cross-Origin Isolation*).
- **WebGPU:** Reduce overhead gráfico y permite buen render 3D, pero los eventos de puntero siguen naciendo en el hilo principal y cruzando el puente JS → `device.queue.writeBuffer()`. Es excelente para **herramientas visuales, dashboards y demos accesibles**, pero **inferior como herramienta principal** para capturar telemetría competitiva de 4k–8k Hz.

---

## 3. Comparativa de las 5 Opciones

| Criterio | Web (WebGPU/WebGL) | Unity (Input System) | Unreal Engine 5 | Godot 4 | Motor propio (Rust + `SDL3` + `wgpu`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Referente real** | Aims Web / demos | **Aim Lab** | **KovaaK's** (UE4/UE5) | Prototipos / indie | Aim trainers minimalistas / apps nativas |
| **Acceso a Raw Input** | Parcial (`unadjustedMovement` *best-effort*) | Bueno (Input System sobre `WM_INPUT`) | Bueno (`RawInput`/OS API) | Bueno (OS raw input) | **Total** (`SDL3` / Win32 `GetRawInputBuffer` directo) |
| **Soporte 4k–8k Hz y telemetría sub-frame** | **Limitado** (coalescencia, jitter JS/GC) | Medio-Bueno (cuidado con GC C#) | Bueno (configurando cola/hilos) | Bueno si **`use_accumulated_input = false`** | **Óptimo** (hilo dedicado + QPC + ring buffer lock-free) |
| **Latencia por defecto** | Media-Alta (compositor navegador + rAF) | Media-Alta si se deja en `FixedUpdate` (hay que usar **Dynamic Update**) | Media (~2 frames por `r.OneFrameThreadLag=True`) | Alta por defecto (acumula 1 frame) → **Baja al desactivarlo** | **Mínima teórica** (tú controlas swapchain, `PresentMode` y queue depth) |
| **Frame pacing / Overhead** | GC + sandbox navegador | Runtime .NET/C# + `maxQueuedFrames` | Motor muy pesado (cientos de subsistemas; requiere tuning `.ini` y `r.GTSyncType`) | Ligero (vigilar overhead GDScript en loops calientes) | **Cero overhead oculto** (sin GC, binario de pocos MB) |
| **Integración ML local** | ONNX Runtime Web / TF.js (lento para training) | Barracuda / Sentis / IPC a Python | NNE / IPC a Python | GDExtension (Rust/C++) o IPC a Python | **Directa con `ort` (ONNX Runtime)** + pipeline Python/Parquet |
| **Velocidad para MVP** | Muy alta | Alta | Media-Baja (builds pesados, C++ complejo) | **Muy alta** | Media (exige construir renderer 3D básico y UI) |
| **Distribución** | Instantánea (URL) | Instalador pesado / Steam | Instalador muy pesado / Steam | Binario ligero | **Binario ultrarrápido y pequeño (<30 MB)** |
| **Riesgo de sobreingeniería** | Bajo | Medio | **Alto** (matar moscas a cañonazos) | Bajo | Medio (si se reinventa UI/editor) |

---

## 4. Notas Críticas Específicas por Motor

### Unreal Engine 5 (Referencia: KovaaK's)
- Destaca en el ecosistema competitivo, pero está optimizado para *throughput* cinematográfico, no latencia cero por defecto.
- Requiere desactivar/ajustar `r.OneFrameThreadLag=False`, revisar `r.GTSyncType`, eliminar suavizados/aceleraciones en templates y, opcionalmente, integrar **NVIDIA Reflex / AMD Anti-Lag**.
- Un proyecto UE5 consume decenas de GB en disco y compila despacio: **mala relación coste/beneficio para un proyecto personal centrado en ML y telemetría** (salvo que quieras gráficos fotorrealistas o ya domines C++/UE5).

### Unity (Referencia: Aim Lab)
- Buen equilibrio para ecosistemas comerciales grandes, editor visual potente y comunidad enorme.
- **Trampa clásica:** dejar el nuevo *Input System* en modo `FixedUpdate` (por ej. 50 Hz) desincronizado del render (144/240 Hz), causando *micro-stutter* y lag artificial. Hay que configurar **Dynamic Update** y vigilar `QualitySettings.maxQueuedFrames` + asignaciones de memoria que disparen el GC.

### Godot 4
- **Opción de prototipado más rápida** si no quieres pelear con `wgpu` desde el día 1.
- **Configuración obligatoria:**
  - `Input.use_accumulated_input = false` ([Godot Docs](https://docs.godotengine.org/en/stable/classes/class_input.html#class-input-property-use-accumulated-input)): evita que Godot fusione múltiples paquetes del ratón en un único `InputEventMouseMotion` por frame.
  - En modo ratón capturado, usar `screen_relative` en vez de `relative` para evitar errores de escalado DPI.
  - Para telemetría a 4k–8k Hz sin overhead de GDScript, mover la captura/registro a una **GDExtension en Rust o C++**.

### Motor Propio en Rust (`SDL3` + `wgpu` + Win32 opcional)
- **Opción técnicamente superior** para los objetivos exactos del proyecto:
  - Un aim trainer solo necesita renderizar primitivas limpias (esferas, cápsulas, suelos con retícula espacial para referencia de profundidad, cielo/gradiente, sombras simples o *unlit* de alto contraste, retícula 2D, partículas ligeras y UI inmediata tipo `egui`).
  - `SDL3` gestiona ventana, modo relativo (`SDL_SetWindowRelativeMouseMode`) y raw input multiplataforma; en Windows se puede usar un hilo de alta prioridad con `GetRawInputBuffer` + `QPC` para telemetría de nivel laboratorio (8 kHz sin pérdida).
  - `wgpu` ofrece Vulkan / DX12 / Metal moderno con control explícito de `PresentMode` (`Immediate` / `Mailbox` / `Fifo`) y frames-in-flight (`1`–`2`).
  - Integración nativa con **Polars/Parquet** y **`ort` (ONNX Runtime)** para ejecutar modelos ML entrenados en Python en microsegundos.
  - **Alternativa C++:** `SDL3` + Vulkan/D3D11/D3D12 + Dear ImGui ofrece rendimiento equivalente; Rust aporta seguridad de memoria y mejor tooling de empaquetado (`cargo`).

---

## 5. Estrategia Recomendada

> [!TIP]
> **Arquitectura recomendada: Núcleo nativo en Rust (`SDL3` + `wgpu` + `egui`) + Pipeline ML en Python (ONNX)**  
> Y si quieres validar la idea y los algoritmos ML en días antes de escribir el renderer `wgpu`: haz primero el **prototipo de mecánicas en Godot 4** con `use_accumulated_input = false` y la **capa de telemetría/sensibilidad compartida en un esquema agnóstico**.

**¿Y dónde encaja la Web?**
Como **companion opcional** (dashboard de análisis, comparador de `cm/360`, visor interactivo de trayectorias importando el archivo de sesión) — nunca como el único motor si la meta es medir puntería competitiva real con ratones de alta frecuencia.

---

## Fuentes Primarias

- Microsoft Win32 Docs — [`GetRawInputBuffer`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getrawinputbuffer) y `WM_INPUT`
- W3C / MDN — Pointer Lock `unadjustedMovement`, [`pointerrawupdate`](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointerrawupdate_event) y [`getCoalescedEvents()`](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/getCoalescedEvents)
- Godot 4 Docs — [`Input.use_accumulated_input`](https://docs.godotengine.org/en-us/stable/classes/class_input.html#class-input-property-use-accumulated-input)
- Epic Games Docs — Pipeline multihilo y latencia en Unreal Engine (`r.OneFrameThreadLag`, NVIDIA Reflex)
