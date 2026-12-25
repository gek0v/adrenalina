# adrenalina

Entrenador de puntería para FPS en **Windows** escrito desde cero en **Blood** (`0.0.22`), orientado a telemetría de ratón de alta frecuencia (1000–8000 Hz), diagnóstico cinemático, currículo adaptativo con ML/IA y conversión exacta `cm/360`.

> Nombre del proyecto: **`adrenalina`** (registrado en T3 Code como `adrenalina`; carpeta actual `aim-coach-ml`).  
> Estado: **Fase 1 — Core Blood (`sensitivity` + `kinematics`) + Deep Research completado**.

## Documentación

- [AGENTS.md](AGENTS.md) — Router del repo, gates y convenciones (`pstack` + `Blood`).
- [00 — Resumen y Hoja de Ruta](docs/research/00-overview-and-roadmap.md)
- [01 — Plataforma, Motor y Latencia](docs/research/01-platform-and-engine.md)
- [02 — Telemetría, Cinemática y ML](docs/research/02-telemetry-and-ml.md)
- [03 — Sensibilidad y `cm/360`](docs/research/03-sensitivity-and-cm360.md)
- [04 — Arquitectura Windows en Blood](docs/research/04-blood-windows-architecture.md)
- [decisions.tsv](agents/decisions.tsv) — Registro de decisiones arquitectónicas.

## Comandos

```powershell
# Gate completo (pstack static + tests Python + blood check/test/lint/build)
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope full

# Ciclo rápido de Blood
blood test
blood run adrenalina.main
```
