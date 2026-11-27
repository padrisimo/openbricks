# 0002 — Estrategia de imagen para JupyterLab

- **Estado:** aceptado
- **Fecha:** 2026-11-27
- **Contexto:** La Fase 0 necesita un workspace reproducible con JupyterLab, DuckDB, `deltalake` y `boto3`, con versiones fijadas y ejecución como usuario no root. Spark queda fuera de alcance hasta la Fase 4.
- **Decisión:** Construir una imagen local `openbricks-jupyterlab` a partir de `python:3.11.11-slim-bookworm`, con dependencias fijadas en `infra/jupyter/requirements.txt` y usuario `jovyan`.
- **Alternativas descartadas:**
  - Imágenes `jupyter/*-notebook`: cómodas, pero con menos control sobre versiones exactas de DuckDB/delta-rs y más peso.
  - VS Code Server: no es notebook-first para este caso.
  - Instalación en el host: no reproducible y contamina el entorno.
- **Consecuencias:**
  - Hay que mantener `requirements.txt` y reconstruir la imagen al cambiarla.
  - El runtime de pipelines puede reutilizar esta imagen mientras no haga falta Spark.
  - Spark se añadirá en un perfil/servicio separado (fila 13) con su propio ADR.
