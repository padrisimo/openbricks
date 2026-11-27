# Almacenamiento (DBFS / Volumes) — MinIO (S3)

## Qué hace en Databricks

Databricks proporciona almacenamiento gestionado para el lakehouse mediante DBFS y Unity Catalog Volumes, respaldado por object storage cloud (S3/ADLS/GCS). Sirve como capa de persistencia para tablas Delta, archivos, checkpoints y artefactos.

Fuentes públicas consultadas:
- https://docs.databricks.com/en/dbfs/index.html
- https://docs.databricks.com/en/connect/unity-catalog/volumes.html
- https://docs.databricks.com/en/delta/index.html

## Contrato a replicar

- **Entradas:** objetos (Parquet/Delta/logs/artefactos) escritos por clientes S3-compatible (delta-rs, DuckDB, Spark, mc).
- **Salidas:** objetos legibles vía API S3; persistencia en volumen Docker; bucket inicial `openbricks` disponible para capas medallion.
- **Interfaz (SQL / API / CLI):**
  - API S3 compatible en endpoint HTTP (p. ej. `http://minio:9000` desde `openbricks_net`).
  - Consola web MinIO (opcional, para operación local).
  - CLI `mc` o cualquier SDK S3 para crear buckets, subir/leer objetos.
- **Comportamientos relevantes:**
  - Credenciales por variables de entorno, nunca hardcodeadas.
  - Bucket `openbricks` creado idempotentemente al arrancar el perfil `core` (vía `MINIO_DEFAULT_BUCKETS`).
  - Datos persistidos en volumen nombrado; `docker compose down` no debe borrar datos.
  - Servicio aislado en red `openbricks_net`; solo puertos necesarios publicados.

## Decisión

- **Elegido:** MinIO (S3 compatible), imagen fijada por versión. Es el estándar abierto de facto para S3 local/on-prem y es compatible con DuckDB, delta-rs y Spark.
- **Imagen:** `bitnamilegacy/minio:2024.10.13-debian-12-r0` (pinned). Los repos `minio/minio` y `minio/mc` en Docker Hub no estaban disponibles en el entorno de verificación; se usó la imagen Bitnami legacy para desbloquear la validación runtime. Ver `docs/adr/0001-minio-image-source.md`. El contrato S3/credenciales se mantiene; reevaluar imagen oficial/Chainguard cuando haya una fuente estable y fijarla con ADR si cambia.
- **Alternativas descartadas:** SeaweedFS / Garage / LocalStack. MinIO tiene menor fricción operativa y compatibilidad S3 amplia para el stack elegido. Si se requiere cambio, registrar ADR.
- **Ubicación de `PARITY.md`:** se mueve a `docs/PARITY.md` para cumplir la estructura definida en `AGENTS.md`.

## Criterios de aceptación

- [x] `docker compose --profile core up -d` levanta MinIO y crea el bucket `openbricks` idempotentemente.
- [x] MinIO expone API S3 y consola; puertos configurables por `.env`.
- [x] Credenciales, puertos y límites CPU/RAM parametrizados en `.env.example`; `.env` ignorado por git.
- [x] El servicio tiene `deploy.resources.limits` de memoria y CPU.
- [x] Red interna `openbricks_net` definida; MinIO no usa `localhost` para comunicación entre servicios.
- [x] Volumen nombrado para datos; `make down` no usa `-v`.
- [x] `make lint` y `make test` pasan.
- [x] La verificación de bucket y escritura/lectura S3 es reproducible (put/get/delete vía AWS CLI sobre `openbricks_net`).
- [x] Estrategia de backup a GCS documentada (obligatoria antes de cerrar Fase 1).

## Impacto en recursos

- **Contenedores nuevos:** `minio` (perfil `core`). El bucket inicial se crea idempotentemente con `MINIO_DEFAULT_BUCKETS`.
- **RAM:** MinIO `1g` por defecto (parametrizable `MINIO_MEM_LIMIT`).
- **CPU:** MinIO `1.0` por defecto (parametrizable `MINIO_CPU_LIMIT`).
- **Disco:** volumen Docker `minio_data`; tamaño depende del uso. Backup a GCS requerido antes de cerrar Fase 1.
- **Puertos publicados:** API `${MINIO_API_PORT:-9000}`, consola `${MINIO_CONSOLE_PORT:-9001}`.

## Verificación

```bash
cp .env.example .env
set -a; . ./.env; set +a
make up PROFILE=core
docker compose --profile core ps
make logs SERVICE=minio
# bucket + escritura/lectura/borrado S3 con aws-cli
docker run --rm --network openbricks_net --entrypoint sh \
  -e AWS_ACCESS_KEY_ID="$MINIO_ROOT_USER" \
  -e AWS_SECRET_ACCESS_KEY="$MINIO_ROOT_PASSWORD" \
  -e AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}" \
  amazon/aws-cli:2.22.24 -c '
    echo "openbricks-smoke" > /tmp/smoke.txt
    aws --endpoint-url http://minio:9000 s3 cp /tmp/smoke.txt s3://openbricks/_smoke/smoke.txt
    aws --endpoint-url http://minio:9000 s3 cp s3://openbricks/_smoke/smoke.txt -
    aws --endpoint-url http://minio:9000 s3 rm s3://openbricks/_smoke/smoke.txt
  '
# idempotencia: reiniciar servicio, bucket sigue
docker compose --profile core restart minio
docker run --rm --network openbricks_net --entrypoint sh \
  -e AWS_ACCESS_KEY_ID="$MINIO_ROOT_USER" \
  -e AWS_SECRET_ACCESS_KEY="$MINIO_ROOT_PASSWORD" \
  -e AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}" \
  amazon/aws-cli:2.22.24 -c \
  'aws --endpoint-url http://minio:9000 s3api head-bucket --bucket openbricks && echo BUCKET_OK'
# apagado sin borrar volumen
make down
docker volume ls | grep openbricks_minio_data
```

Resultado esperado: MinIO healthy, bucket `openbricks` existe, put/get/delete S3 funciona, reinicio no pierde bucket, volumen persiste tras `make down`.

## Backup a GCS (documentación Fase 0, obligatorio antes de Fase 1)

- **Objetivo:** respaldo del volumen `minio_data`/objetos del bucket `openbricks` a un bucket GCS dedicado.
- **Estrategia recomendada:** `mc mirror --watch` o job programado `mc mirror` desde MinIO a GCS (vía gateway/interoperabilidad S3 o `gsutil rsync` desde un volumen montado en entorno controlado). Para producción, preferir backup incremental programado y verificación de restauración.
- **Mínimo antes de Fase 1:** definir bucket GCS, credenciales de servicio (fuera de git), periodicidad, retención y procedimiento de restauración probado en entorno no productivo.
- **Nota:** no se automatiza en este repo hasta disponer de credenciales/entorno GCP; queda como requisito operativo documentado.
