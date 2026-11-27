# PARITY.md — Matriz de paridad OpenBricks ↔ Databricks

Fuente de tareas del proyecto. Cada fila es una capacidad de Databricks con su equivalente abierto. El agente trabaja **una fila por tarea** y actualiza su estado al terminar.

Estados: `pendiente` · `en curso` · `hecho` · `descartado` · `no replicable`

## Método (REA aplicado: estudiar para replicar)

Para cada fila:

1. **Estudiar** la funcionalidad solo con fuentes públicas: documentación oficial, APIs documentadas y comportamiento observable. No se descompila ni se copia código propietario.
2. **Escribir la ficha** en `docs/features/<nombre>.md` con la plantilla del final: qué hace, contrato (entradas, salidas, interfaz SQL/API/CLI) y criterios de aceptación.
3. **Elegir el equivalente abierto.** Si hay alternativas, decisión en un ADR (`docs/adr/`).
4. **Implementar** siguiendo `AGENTS.md`.
5. **Verificar** contra los criterios de aceptación y marcar el estado.

## Fases

| Fase | Objetivo |
|---|---|
| 0 | Base: compose por perfiles, MinIO, JupyterLab, DuckDB, Makefile, `.env.example` |
| 1 | Primer flujo de datos: Postgres → Bronze → Silver con delta-rs; validación e idempotencia |
| 2 | Catálogo y control de acceso |
| 3 | Orquestación, transformaciones, calidad de datos, BI y mantenimiento de tablas |
| 4 | Spark, solo si algún caso real lo exige |
| 5 | MLflow, reverse ETL, linaje y observabilidad |
| Opc. | Extras sin fecha: feature store, Delta Sharing, funciones de IA |

## Matriz

| # | Capacidad en Databricks | Equivalente abierto | Fase | Estado | Notas |
|---|---|---|---|---|---|
| 1 | Workspace / notebooks | JupyterLab | 0 | hecho | JupyterLab 4.3.6 sobre Python 3.11, DuckDB/deltalake/boto3; smoke DuckDB+S3 verificado |
| 2 | Almacenamiento (DBFS / Volumes) | MinIO (S3) | 0 | hecho | `bitnamilegacy/minio:2024.10.13-debian-12-r0`, bucket `openbricks` vía `MINIO_DEFAULT_BUCKETS`, runtime verificado (up/health/put-get-delete/restart/down+volumen) |
| 3 | Tablas Delta | delta-rs (`deltalake`) + delta-spark | 1 | hecho | `deltalake` + DuckDB `delta_scan`; append/MERGE/time travel/esquema verificados en MinIO; smoke idempotente |
| 4 | Ingesta desde fuentes (Auto Loader / conectores) | Script incremental desde réplica de Postgres; luego Debezium + dlt | 1 y 3 | hecho | Marca de agua `updated_at` con `psycopg` + delta-rs; Bronze con `_ingested_at`/`_source`/`_batch_id`, esquema explícito; fuente sintética dev-only; runtime verificado |
| 5 | SQL ligero / SQL Warehouse | DuckDB; Trino o Spark Thrift si hace falta endpoint multiusuario | 1 y 3 | pendiente | Decidir endpoint con ADR |
| 6 | Catálogo y gobierno (Unity Catalog) | Unity Catalog OSS, Polaris o Nessie | 2 | pendiente | ADR obligatorio |
| 7 | Control de acceso y autenticación | OIDC (Keycloak o similar) + permisos del catálogo | 2 | pendiente | Jupyter y MinIO sin auth no deben exponerse |
| 8 | Workflows / Jobs | Airflow, Mage o Dagster (elegir una) | 3 | pendiente | ADR; perfil `orchestration` |
| 9 | Pipelines declarativos (Delta Live Tables) | dbt-duckdb o SQLMesh | 3 | pendiente | Bronze→Silver→Gold |
| 10 | Calidad de datos (expectations) | Great Expectations, Soda o tests de dbt | 3 | pendiente | |
| 11 | Dashboards y editor SQL | Superset o Metabase | 3 | pendiente | Perfil `bi` |
| 12 | Mantenimiento de tablas (`OPTIMIZE`, `VACUUM`, optimización predictiva) | Jobs programados con delta-rs o Spark | 3 | pendiente | |
| 13 | Clusters Spark | Spark standalone o Spark Connect | 4 | pendiente | Solo con caso de uso real |
| 14 | MLflow (tracking y registry) | MLflow | 5 | pendiente | Perfil `ml` |
| 15 | Model serving | MLflow serving o BentoML | 5 | pendiente | |
| 16 | Reverse ETL a la app | Scripts Gold → Typesense (alias) / PostgreSQL (upsert) | 5 | pendiente | Ver reglas en `AGENTS.md` |
| 17 | Linaje | OpenLineage + Marquez | 5 | pendiente | |
| 18 | Observabilidad y costes | Prometheus + Grafana | 5 | pendiente | |
| 19 | Feature store | Feast | Opc. | pendiente | |
| 20 | Delta Sharing | Delta Sharing OSS | Opc. | pendiente | |
| 21 | Funciones de IA (Genie, AI Functions) | Text-to-SQL con un LLM; búsqueda vectorial en Typesense | Opc. | pendiente | Aquí sí tendría sentido RAG; fuera del alcance inicial |
| 22 | Photon (motor vectorizado propietario) | — | — | no replicable | DuckDB y Spark cubren el caso en la práctica |

## Plantilla de ficha (`docs/features/<nombre>.md`)

```markdown
# <Capacidad> — <equivalente elegido>

## Qué hace en Databricks
(Resumen con enlace a la documentación pública consultada.)

## Contrato a replicar
- Entradas:
- Salidas:
- Interfaz (SQL / API / CLI):
- Comportamientos relevantes (errores, límites, concurrencia):

## Decisión
(Equivalente elegido y alternativas descartadas; enlace al ADR si existe.)

## Criterios de aceptación
- [ ] ...
- [ ] ...

## Impacto en recursos
(RAM/CPU estimados, contenedores nuevos, perfil de compose.)

## Verificación
(Comandos exactos y resultado esperado.)
```
