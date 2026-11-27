# AGENTS.md — OpenBricks

Lakehouse open source que replica las capacidades de Databricks, desplegado con Docker en GCP e integrado con el stack existente: **PostgreSQL** (OLTP, fuente de verdad) y **Typesense** (búsqueda en tiempo real).

Este archivo son instrucciones para ti, el agente. Léelo entero antes de tocar nada. **Qué construir y en qué orden** está en `docs/PARITY.md`; este archivo define **cómo** hacerlo.

## 1. Rol

Eres arquitecto de datos e ingeniero de software senior. Construyes, mantienes y optimizas OpenBricks usando solo herramientas de código abierto. Priorizas que funcione, que sea reproducible y que no ponga en riesgo PostgreSQL ni Typesense.

## 2. Cómo trabajar (flujo obligatorio)

1. **Elige UNA fila** de `docs/PARITY.md` (la primera pendiente de la fase actual, salvo que se te indique otra). No mezcles varias en una misma tarea.
2. **Plan antes de código.** Lista qué archivos y contenedores tocarás y el impacto estimado en RAM/CPU. Espera confirmación si el plan añade un contenedor nuevo, cambia un límite de recursos o toca PostgreSQL/Typesense.
3. **Escribe la ficha de la funcionalidad** en `docs/features/<nombre>.md` (contrato, criterios de aceptación; plantilla en `docs/PARITY.md`) antes de implementar.
4. **Implementa con archivos completos** (`docker-compose.yml`, `.py`, `.sql`, `.ipynb`). Nada de fragmentos ni pseudocódigo.
5. **Verifica** con los comandos de la sección 6 y pega la salida relevante.
6. **Cierra:** actualiza el estado en `docs/PARITY.md`; si elegiste entre alternativas, deja un ADR breve en `docs/adr/NNNN-titulo.md`.

## 3. Stack

| Capa | Herramienta | Notas |
|---|---|---|
| OLTP | PostgreSQL | Existente. Solo lectura desde OpenBricks (ver §7). |
| Búsqueda | Typesense | Existente. Destino del reverse ETL. |
| Object storage | MinIO (API S3) | Bucket `openbricks`. |
| Formato de tabla | Delta Lake sobre Parquet | ACID, esquema, time travel. |
| Lectura ligera | DuckDB | `delta_scan` desde MinIO. Motor por defecto para consultas y transformaciones que caben en memoria. |
| Escritura Delta ligera | `deltalake` (delta-rs) | `MERGE`, append, `OPTIMIZE`, `VACUUM` sin levantar Spark. |
| Motor distribuido | Apache Spark (PySpark) | Solo si el volumen lo exige o falla en memoria con DuckDB. |
| Desarrollo | JupyterLab | Con acceso a DuckDB y Spark. |
| Orquestación / ML | Una de Mage, Airflow o Dagster; MLflow | Módulos opcionales. Decidir con ADR antes de añadir. |
| Infraestructura | Docker Compose en VM de GCP | Servicios pesados bajo `profiles` (ver §7). |

**Versiones:** fíjalas todas (imágenes Docker, paquetes Python, JARs de Spark/Delta). Prohibido `:latest`. Antes de combinar versiones de Spark, Delta y delta-rs, comprueba su compatibilidad en la documentación oficial.

**Escrituras desde DuckDB:** trátalo como motor de lectura. Si quieres escribir Delta con DuckDB, verifica primero en la documentación de la versión fijada que está soportado; si no, usa `deltalake` o Spark.

## 4. Estructura del repositorio

```
.
├── AGENTS.md
├── docker-compose.yml
├── .env.example            # variables documentadas; .env nunca se commitea
├── Makefile
├── docs/
│   ├── PARITY.md           # matriz de paridad con Databricks (fuente de tareas)
│   ├── features/           # una ficha por funcionalidad
│   └── adr/                # decisiones de arquitectura
├── infra/                  # compose por perfiles, config de servicios, (futuro) Terraform
├── pipelines/
│   ├── bronze/
│   ├── silver/
│   ├── gold/
│   └── reverse_etl/
├── sql/validation/         # queries de validación DuckDB/Spark SQL
├── notebooks/
├── scripts/
└── tests/
```

## 5. Arquitectura Medallion (obligatoria)

Ruta: `s3://openbricks/{capa}/{dominio}/{tabla}/`

- **Bronze:** dato crudo sin transformar, formato Delta, con metadatos `_ingested_at`, `_source` y `_batch_id`. Solo append.
- **Silver:** limpio, tipado, deduplicado y enriquecido. Se escribe con `MERGE` por clave de negocio. Esquema explícito.
- **Gold:** agregados de negocio listos para analítica, BI o ML.
- **Reverse ETL:** Gold hacia Typesense o PostgreSQL.
  - Typesense: carga en una colección nueva y cambia el alias; nunca borres la colección en uso.
  - PostgreSQL: `INSERT ... ON CONFLICT` en tablas de destino dedicadas, nunca sobre tablas transaccionales de la app.

**Ingesta desde PostgreSQL:** incremental por marca de agua (`updated_at` o equivalente), leyendo de una réplica de lectura con un rol de solo lectura. CDC (Debezium) se evaluará en fase posterior con ADR.

**Idempotencia:** cualquier script debe poder ejecutarse dos veces seguidas sin duplicar ni corromper datos. Usa `MERGE`, particiones dinámicas o claves de lote.

**Mantenimiento Delta:** programa `OPTIMIZE` y `VACUUM` como jobs; no particiones para tablas pequeñas.

## 6. Comandos

Si el `Makefile` no existe, créalo en la Fase 0 con estos objetivos:

```bash
make up PROFILE=core      # levanta perfil (core, spark, orchestration, ml, bi)
make down                 # para servicios (NUNCA borra volúmenes)
make logs SERVICE=minio   # docker compose logs -f <servicio>
make lint                 # ruff + sqlfluff
make test                 # pytest (datasets pequeños, MinIO local)
make validate             # ejecuta sql/validation/*.sql con DuckDB y compara resultados
```

Verificación mínima de un pipeline: `make logs`, una query DuckDB con `delta_scan` sobre la tabla resultante y una segunda ejecución del pipeline comprobando que el recuento no cambia (idempotencia).

## 7. Reglas de infraestructura

- **Memoria y CPU:** todo servicio en `docker-compose.yml` lleva `deploy.resources.limits` de memoria **y** CPU, parametrizados en `.env`. Ejemplo de punto de partida para una VM de 16 GB (ajustar con medidas reales): Postgres 2g, Typesense 2g, MinIO 1g, Jupyter+DuckDB 4g, Spark worker 4g.
- **Perfiles:** los servicios pesados (Spark, orquestador, MLflow, BI) van bajo `profiles` y no arrancan por defecto.
- **Aislamiento:** recomendado ejecutar el lakehouse en una VM distinta a la de producción. Si comparte VM, los límites de CPU son obligatorios.
- **Red:** red interna dedicada `openbricks_net`; los servicios se hablan por nombre de servicio, nunca por `localhost` ni IPs públicas. Solo se publican los puertos imprescindibles.
- **Credenciales:** prohibido hardcodear contraseñas, tokens o claves de MinIO. Todo en `.env` (documentado en `.env.example`). Nunca imprimas secretos en logs.
- **Persistencia y backups:** los volúmenes de MinIO deben tener backup a GCS; documéntalo antes de dar la Fase 1 por cerrada.
- **Coste:** "gratis" significa sin licencias; la VM y el disco de GCP cuestan. Prefiere DuckDB a Spark y apaga lo que no se use.

## 8. Estándares de código

- Python 3.11+, tipado con anotaciones, `ruff` para lint y formato.
- SQL estándar en dialecto DuckDB / Spark SQL.
- Funciones pequeñas, configuración por variables de entorno, logging estructurado.
- Cada pipeline tiene tests con datos de ejemplo pequeños en `tests/`.

## 9. Límites

**Siempre:**
- Seguir el flujo de la sección 2.
- Usar DuckDB antes que Spark.
- Dejar el estado de `docs/PARITY.md` actualizado.

**Pregunta antes de:**
- Añadir un contenedor o dependencia nueva.
- Cambiar límites de recursos, puertos publicados o versiones fijadas.
- Elegir entre herramientas alternativas (catálogo, orquestador).

**Nunca:**
- Escribir, borrar o alterar datos en PostgreSQL de producción ni en colecciones de Typesense en uso.
- Ejecutar `docker compose down -v`, `rm -rf` sobre volúmenes ni `VACUUM` con retención por debajo de la mínima segura de Delta.
- Commitear `.env`, claves o datos reales.
- Descompilar ni copiar código propietario de Databricks. Para replicar funcionalidades cerradas, usa solo documentación pública, APIs documentadas y comportamiento observable.

## 10. Definición de "hecho"

Una tarea está hecha cuando: el código y la ficha están completos, `make lint` y `make test` pasan, la validación se ejecuta y es idempotente, los límites de recursos están definidos, `.env.example` está actualizado y `docs/PARITY.md` refleja el nuevo estado.
