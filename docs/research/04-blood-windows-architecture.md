# 04 — Arquitectura Windows en Blood (`adrenalina`)

Fecha: 2026-12-25  
Decisión cerrada: **Solo Windows · Motor desde cero · Lenguaje `Blood 0.0.22` · Nombre `adrenalina`**

---

## 1. Toolchain Verificado en Este Equipo

- Compilador: **`blood 0.0.22`** (`C:\Users\Geko\AppData\Local\Programs\Blood\bin\blood.exe`)
- Backend nativo: **`clang.exe 21.1.8`** + **`lld-link.exe`** (verificado: `blood new` → `blood test` → `blood build` → `.exe` nativo funcionando).
- Capacidades estándar relevantes de Blood `std` y `pkg/`:
  - `std.f64`: `sin`, `cos`, `sin_cos`, `tan`, `atan`, `atan2`, `hypot`, `sqrt`, `abs`, `clamp`, `lerp`, `PI`, `TAU` + contratos `requires`/`ensures`.
  - Ecosistema `pkg/` disponible para futuras fases (evita reinventar la rueda): `math`, `bsqlite` (SQLite 3), `arrow` (IPC columnar), `parquet` (lectura), `kmeans`, `blas`, `audio` / `audio.sfx`, `time`, `log`, `metrics`.
  - Control de rendimiento de primer nivel: buffers sin RC, `@budget(max_heap_allocs: 0)` en pruebas del bucle crítico, `@overflow(trap)` por defecto y SIMD nativo.

---

## 2. Arquitectura por Capas (Blood Core + Shim C Win32 Mínimo)

Para minimizar complejidad con interfaces COM de Windows sin perder control de latencia, la frontera FFI será **estrecha y plana**:

```mermaid
flowchart LR
    subgraph WIN["ffi/win32_host.c (C fino, ~250-350 LOC)"]
        RAW["RegisterRawInputDevices + GetRawInputBuffer + QPC"]
        WND["CreateWindowExW + ClipCursor + WM_INPUT"]
        D3D["D3D11 + DXGI Flip-Model (FLIP_DISCARD + ALLOW_TEARING)"]
    end

    subgraph BLOOD["adrenalina (Blood 0.0.22 puro)"]
        SENS["sensitivity.blood (cm/360, MDM, DPI calib)"]
        SIM["scenarios/ (Static, Tracking, Switching)"]
        RING["telemetry/ (Ring buffer + compactacion)"]
        KIN["kinematics.blood (RT/MT, Submov, Overshoot, SPARC)"]
        COACH["ml/ (IRT/Glicko-2, Bandits, KNN/K-means)"]
    end

    WIN <-->|"@repr(C) + extern service"| BLOOD
    BLOOD -->|"SQLite / Arrow / CSV -> Python train"| OFF["Pipeline ML offline (ONNX futuro)"]
```

### Por qué este corte funciona mejor en Windows
1. **Shim C mínimo (`ffi/win32_host.c`, Fase 2):** solo hace lo que requiere headers del Windows SDK (`user32.lib`, `kernel32.lib`, `d3d11.lib`, `dxgi.lib`):
   - `GetRawInputBuffer` en lotes (soporta **1000–8000 Hz** sin ahogar el loop de mensajes).
   - Timestamps monotónicos con **`QueryPerformanceCounter` (QPC)** convertidos a nanosegundos (`u64`).
   - Swapchain **DXGI Flip-Model** (`DXGI_SWAP_EFFECT_FLIP_DISCARD`, `Present(0, DXGI_PRESENT_ALLOW_TEARING)` opcional, `max_frame_latency = 1`).
   - Dibuja primitivas de alto contraste (instanced spheres/capsules, suelo con retícula espacial, retícula 2D) con un único shader HLSL simple.
2. **Todo lo demás en Blood puro:**
   - Conversión `cm/360`, coeficientes de juegos, `MDM` y calibración real de DPI (`src/sensitivity.blood`).
   - Lógica de escenarios, cámara FPS, hit detection ray-sphere/ray-capsule analítico (sin motor de físicas pesado).
   - Ring buffer de telemetría, segmentación de submovimientos, cálculo de `SPARC`, *overshoot/undershoot* y RMSE/lag (`src/kinematics.blood`).
   - Planificador adaptativo y persistencia local (`bsqlite` + exportación columnar).

> [!NOTE]
> **Alternativa UI para menús y gráficas:** los menús de configuración / dashboard de defectos pueden renderizarse sobre el mismo D3D11 (quads/texto simple) o en una ventana separada con `pkg/ui` (`ui.app`), manteniendo el *loop* de entrenamiento aislado sin overhead de layout.

---

## 3. Fases de Implementación en Blood

- **Fase 1 (Actual — Core Blood probado):** `package.blood`, `src/sensitivity.blood`, `src/kinematics.blood`, `src/main.blood` + tests unitarios nativos y gates `blood check/test/lint/build`.
- **Fase 2 (Host Win32 + D3D11 jugable):** `ffi/win32_host.c` con `GetRawInputBuffer` + `QPC` + swapchain flip-model, conectado vía `extern service` + `Ffi.windows`, y primer escenario *Static Clicking* jugable.
- **Fase 3 (3 escenarios + logger de sesiones):** *Smooth/Reactive Tracking* + *Target Switching*, ring buffer de entrada cruda 1k–8k Hz y guardado local en disco.
- **Fase 4 (Diagnóstico cinemático + IA adaptativa):** SPARC completo, clustering de fallos (`pkg/kmeans`), estimación IRT/Glicko-2 y *Contextual Bandit* para seleccionar el siguiente micro-bloque.
