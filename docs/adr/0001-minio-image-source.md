# 0001 — Fuente de imagen MinIO para S3 local

- **Estado:** aceptado
- **Fecha:** 2026-11-27
- **Contexto:** La Fase 0 necesita almacenamiento S3-compatible. Durante la verificación runtime, los repos `minio/minio` y `minio/mc` de Docker Hub devolvieron `repository does not exist`; `quay.io/minio/minio` devolvió `401 UNAUTHORIZED`. Se necesitaba una imagen fijada y funcional para no bloquear la validación.
- **Decisión:** Usar `bitnamilegacy/minio:2024.10.13-debian-12-r0` (pinned) y crear el bucket inicial de forma idempotente con `MINIO_DEFAULT_BUCKETS`. El contrato S3 (endpoint, credenciales, bucket) no cambia.
- **Alternativas descartadas:**
  - `minio/minio` oficial: no disponible en el entorno de verificación.
  - `quay.io/minio/minio`: 401 en el entorno de verificación.
  - Construir MinIO desde fuente: coste y mantenimiento innecesarios para Fase 0.
  - SeaweedFS / Garage / LocalStack: otras decisiones operativas; se reevaluarán si MinIO deja de encajar.
- **Consecuencias:**
  - La imagen es “legacy” de Bitnami; hay que revisarla cuando exista una fuente oficial estable.
  - Cualquier cambio de imagen debe fijarse por versión y registrarse en un ADR.
  - Los clientes (DuckDB, delta-rs, Spark, AWS CLI) no se ven afectados.
