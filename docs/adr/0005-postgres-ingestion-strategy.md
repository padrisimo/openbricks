# 0005 — Estrategia de ingesta desde PostgreSQL

- **Estado:** aceptado
- **Fecha:** 2026-11-27
- **Contexto:** La Fase 1 necesita llevar datos de PostgreSQL a Bronze de forma incremental. No hay datos reales disponibles en el entorno de desarrollo. CDC con Debezium se ha diferido a una fase posterior según `docs/PARITY.md`.
- **Decisión:**
  - Ingesta batch incremental por marca de agua (`updated_at`) con `psycopg` y delta-rs.
  - Rol de solo lectura (`openbricks_ro`) y únicamente `SELECT`.
  - Para desarrollo/test, contenedor `postgres-source` con datos semilla bajo perfil `source`.
  - Idempotencia por `_batch_id` determinista y marca de agua derivada de `max(updated_at)` en Bronze.
- **Alternativas descartadas:**
  - Debezium/Kafka Connect ahora: añade contenedores y complejidad antes de validar el flujo básico.
  - Full refresh en cada ejecución: no escala y duplica datos.
  - dlt: se evaluará en Fase 3 cuando se aborden conectores más generales.
- **Consecuencias:**
  - Las filas que llegan tarde con `updated_at` antiguo pueden perderse; se resolverá con ventana de solapamiento o CDC.
  - El pipeline es barato, reproducible y suficiente para el primer flujo Postgres → Bronze → Silver.
  - El contenedor sintético es solo para desarrollo; no sustituye a una réplica real.
