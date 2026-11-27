# 0003 — Versión de Python para runtime y tooling

- **Estado:** aceptado
- **Fecha:** 2026-11-27
- **Contexto:** `AGENTS.md` exige Python 3.11+ para el código. El host de desarrollo puede tener una versión menor (en la verificación, `python3` era 3.9.6). Los contenedores de runtime ya usan `python:3.11.11-slim-bookworm`.
- **Decisión:**
  - Todo el código de pipelines, notebooks y servicios se ejecuta en contenedores con Python 3.11.11.
  - El `Makefile` usa `python3.11` si está disponible y cae a `python3` solo para lint/test de scaffolding.
  - Los tests deben ser compatibles con la versión del host usada para lint/test, pero el código de producción se valida en el contenedor 3.11.
- **Alternativas descartadas:**
  - Forzar la instalación de Python 3.11 en el host: depende de la máquina y no es reproducible.
  - Usar solo Python 3.9: incumple `AGENTS.md` y limita dependencias modernas.
- **Consecuencias:**
  - Si el host no tiene 3.11, `make lint`/`make test` siguen funcionando para scaffolding, pero la ejecución real de pipelines debe hacerse en el contenedor.
  - Documentar esta diferencia evita falsos positivos de compatibilidad.
