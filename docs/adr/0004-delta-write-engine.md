# 0004 — Motor de escritura Delta para la Fase 1

- **Estado:** aceptado
- **Fecha:** 2026-11-27
- **Contexto:** La Fase 1 necesita escribir tablas Delta con ACID, esquema, `MERGE` y time travel. `AGENTS.md` prefiere DuckDB y delta-rs antes que Spark. Spark añade JVM, memoria y complejidad operativa.
- **Decisión:** Usar `deltalake` (delta-rs) para escrituras ligeras y DuckDB `delta_scan` para lectura. Spark/Delta Spark se reserva para la Fase 4, solo si el volumen o una funcionalidad concreta lo exige.
- **Alternativas descartadas:**
  - Spark/Delta Spark ya en Fase 1: sobredimensionado para datasets pequeños y más caro en RAM/CPU.
  - Parquet plano: sin transacciones, esquema evolutivo ni time travel.
  - Escritura Delta desde DuckDB: la extensión `delta` de DuckDB 1.2.1 está orientada a lectura; la escritura fiable se hace con delta-rs.
- **Consecuencias:**
  - `MERGE`, append, time travel y validación de esquema quedan cubiertos con Python.
  - Algunas operaciones Spark-specific pueden no estar disponibles; se evaluarán con ADR si aparecen.
  - El runtime reutiliza la imagen de JupyterLab (Python 3.11 + `deltalake` + DuckDB).
