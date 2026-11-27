# Tablas Delta — delta-rs (`deltalake`) + DuckDB `delta_scan`

## Qué hace en Databricks

Databricks almacena tablas en formato Delta Lake sobre object storage, con transacciones ACID, evolución/validación de esquema, time travel y operaciones `MERGE`/`UPDATE`/`DELETE`. El log `_delta_log` es la fuente de verdad de la tabla.

Fuentes públicas consultadas:
- https://docs.databricks.com/en/delta/index.html
- https://docs.delta.io/latest/delta-intro.html
- https://delta-io.github.io/delta-rs/
- https://duckdb.org/docs/stable/core_extensions/delta.html

## Contrato a replicar

- **Entradas:** datos tabulares (PyArrow/Pandas), ruta S3 `s3://openbricks/{capa}/{dominio}/{tabla}/`, claves de negocio para `MERGE`.
- **Salidas:** tabla Delta con `_delta_log/` y archivos Parquet; versiones consultables; filas actualizadas/insertadas por `MERGE`.
- **Interfaz (SQL / API / CLI):**
  - `deltalake` (delta-rs) para escritura, append, `MERGE`, time travel e historia.
  - DuckDB `delta_scan('s3://...')` para lectura analítica.
  - SQL estándar DuckDB para validación.
- **Comportamientos relevantes:**
  - ACID y log transaccional.
  - Esquema explícito; append incompatible falla (`SchemaMismatchError`).
  - Time travel por versión (`DeltaTable(path, version=0)`).
  - `MERGE` actualiza coincidentes e inserta nuevos.
  - Idempotencia: reejecutar el smoke con `overwrite` + append + merge deja el mismo conjunto final de filas.

## Decisión

- **Elegido:** delta-rs (`deltalake`) para escrituras ligeras y DuckDB `delta_scan` para lectura. Ver `docs/adr/0004-delta-write-engine.md`.
- **Alternativas descartadas:** Spark/Delta Spark para esta fase (más pesado; se reserva para la Fase 4), Parquet plano (sin ACID ni time travel).
- **Spark:** se añadirá cuando el volumen o una funcionalidad concreta lo exija; no en esta fila.

## Criterios de aceptación

- [x] Tabla Delta creada en MinIO con `_delta_log` y archivos Parquet.
- [x] Append funciona y conserva filas previas.
- [x] `MERGE` actualiza filas existentes e inserta nuevas.
- [x] Time travel lee la versión 0.
- [x] Append con esquema incompatible falla.
- [x] DuckDB `delta_scan` lee la tabla desde MinIO.
- [x] Test local con `tmp_path` cubre append, merge, time travel y esquema.
- [x] Segunda ejecución del smoke deja el mismo recuento final.
- [x] `make lint`, `make test` y `make validate` pasan.

## Impacto en recursos

- **Contenedor nuevo:** ninguno. Se reutiliza `jupyterlab` (perfil `core`) como runtime.
- **RAM/CPU:** sin cambios; el smoke es pequeño.
- **Dependencias:** `deltalake==0.25.5` y `pyarrow==21.0.0` ya presentes en la imagen de Jupyter; se añaden al venv de desarrollo para tests locales.
- **Almacenamiento:** objetos de prueba bajo `s3://openbricks/bronze/_smoke/delta_smoke/`.

## Verificación

```bash
make up PROFILE=core
make delta-smoke
# segunda ejecución para idempotencia
make delta-smoke
# lectura DuckDB local contra MinIO (desde el contenedor)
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
print(con.execute("SELECT count(*) FROM delta_scan('s3://openbricks/bronze/_smoke/delta_smoke')").fetchone())
PY
make lint
make test
make validate
```

Resultado esperado: tabla Delta legible, merge aplicado, time travel disponible, recuento estable entre ejecuciones, lint/test/validate OK.