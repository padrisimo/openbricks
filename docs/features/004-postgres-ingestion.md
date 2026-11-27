# Ingesta desde PostgreSQL — marca de agua a Bronze

## Qué hace en Databricks

Databricks ingiere datos desde fuentes externas con Auto Loader, conectores gestionados y pipelines incrementales. El patrón habitual es leer solo filas nuevas o modificadas (marca de agua / CDC) y aterrizarlas en Bronze para su posterior limpieza en Silver.

Fuentes públicas consultadas:
- https://docs.databricks.com/en/ingestion/index.html
- https://docs.databricks.com/en/ingestion/auto-loader/index.html
- https://www.postgresql.org/docs/current/sql-select.html

## Contrato a replicar

- **Entradas:** tabla `orders` en una réplica PostgreSQL de solo lectura, con columna `updated_at` (`timestamptz`).
- **Salidas:** tabla Delta Bronze en `s3://openbricks/bronze/postgres/orders/` con columnas de origen más:
  - `_ingested_at` (timestamp UTC de ingesta)
  - `_source` (`postgres/<db>.<tabla>`)
  - `_batch_id` (hash determinista del lote)
- **Interfaz (SQL / API / CLI):**
  - Pipeline Python `pipelines/bronze/postgres_ingest.py`.
  - `make ingest-postgres` (levanta perfil `source` + `core` y ejecuta).
  - Variables de entorno para conexión, bucket y endpoint S3.
- **Comportamientos relevantes:**
  - Solo `SELECT`; nunca escribe en PostgreSQL.
  - Incremental por `updated_at > max(updated_at)` de Bronze.
  - Idempotencia por `_batch_id`: si el lote ya existe en Bronze, no se vuelve a escribir.
  - Sin filas nuevas → no escribe nada y termina con éxito.
  - Filas que llegan tarde con `updated_at` anterior a la marca de agua no se capturan; se resolverá con ventana de solapamiento o CDC (Debezium) en fase posterior.

## Decisión

- **Elegido:** ingesta batch incremental por marca de agua con `psycopg` + delta-rs. Ver `docs/adr/0005-postgres-ingestion-strategy.md`.
- **Fuente de desarrollo:** contenedor `postgres-source` (perfil `source`, solo dev/test) con datos semilla y rol `openbricks_ro` de solo lectura. No se toca PostgreSQL de producción.
- **Alternativas descartadas:** CDC/Debezium ahora (más infraestructura), full refresh (caro), dlt (se evaluará en Fase 3).

## Criterios de aceptación

- [x] `make ingest-postgres` levanta `postgres-source` + `core` y ejecuta el pipeline.
- [x] Primer run ingiere las 3 filas semilla en Bronze.
- [x] Segundo run no añade filas (marca de agua).
- [x] Una fila nueva con `updated_at` posterior se ingiere en el siguiente run.
- [x] Bronze contiene `_ingested_at`, `_source` y `_batch_id`.
- [x] Reejecutar el mismo lote no duplica (`_batch_id` ya existe).
- [x] El pipeline solo ejecuta `SELECT` y usa el rol de solo lectura.
- [x] `make lint`, `make test` y `make validate` pasan.

## Impacto en recursos

- **Contenedor nuevo:** `postgres-source` (perfil `source`, dev/test), RAM `512m`, CPU `0.5`, sin puertos publicados.
- **JupyterLab:** se añade `psycopg[binary]==3.2.6` a la imagen; sin cambios de CPU/RAM.
- **Almacenamiento:** volumen `openbricks_postgres_source_data` (dev) y objetos Bronze en MinIO.
- **Producción:** sin cambios; no se conecta a PostgreSQL ni Typesense reales.

## Verificación

```bash
make ingest-postgres
# segunda ejecución: 0 filas nuevas
make ingest-postgres
# insertar fila nueva en la fuente sintética
docker compose --profile source exec -T postgres-source \
  psql -U openbricks_source_admin -d openbricks_source -c \
  "INSERT INTO orders (id, customer_id, amount, status, updated_at) VALUES (4, 103, 40.00, 'new', '2026-01-03T12:00:00Z') ON CONFLICT (id) DO NOTHING;"
make ingest-postgres
# leer Bronze
docker compose --profile core exec -T jupyterlab python - <<'PY'
import os, duckdb
con = duckdb.connect()
con.execute("INSTALL delta; LOAD delta;")
con.execute(
    "CREATE SECRET (TYPE s3, "
    f"KEY_ID '{os.environ['AWS_ACCESS_KEY_ID']}', "
    f"SECRET '{os.environ['AWS_SECRET_ACCESS_KEY']}', "
    "REGION 'us-east-1', ENDPOINT 'minio:9000', USE_SSL false, URL_STYLE 'path')"
)
print(con.execute("SELECT count(*) FROM delta_scan('s3://openbricks/bronze/postgres/orders')").fetchone())
PY
make lint
make test
make validate
```

Resultado esperado: 3 filas iniciales, 0 en el segundo run, 4 tras insertar la nueva, metadatos presentes y lint/test/validate OK.