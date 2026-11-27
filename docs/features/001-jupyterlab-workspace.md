# Workspace / notebooks — JupyterLab

## Qué hace en Databricks

Databricks Workspace proporciona notebooks interactivos para exploración, desarrollo y ejecución de código (Python/SQL/Scala/R), integrados con el almacenamiento y el cómputo de la plataforma.

Fuentes públicas consultadas:
- https://docs.databricks.com/en/notebooks/index.html
- https://docs.databricks.com/en/workspace/index.html

## Contrato a replicar

- **Entradas:** notebooks `.ipynb`, scripts Python/SQL, credenciales/config S3 vía variables de entorno.
- **Salidas:** ejecución interactiva, resultados en notebook, artefactos guardados en `notebooks/` (montado) y acceso a objetos S3 en MinIO.
- **Interfaz (SQL / API / CLI):**
  - UI web JupyterLab en puerto configurable.
  - Kernel Python con `duckdb`, `deltalake`, `boto3`.
  - Acceso a MinIO por endpoint interno `http://minio:9000` desde `openbricks_net`.
- **Comportamientos relevantes:**
  - DuckDB como motor por defecto para consultas; Spark no se incluye en esta fila.
  - Autenticación por token/password definido en `.env`.
  - Sin credenciales hardcodeadas; configuración S3 inyectada por entorno.
  - Servicio en perfil `core`, red `openbricks_net`.

## Decisión

- **Elegido:** JupyterLab sobre imagen base Python fijada, con dependencias Python fijadas en `infra/jupyter/requirements.txt`. Se construye imagen local `openbricks-jupyter` para control de versiones y paquetes. Ver `docs/adr/0002-jupyterlab-image.md`.
- **Alternativas descartadas:** imágenes `jupyter/*-notebook` preconstruidas (convenientes, pero añaden peso y menor control sobre versiones exactas de duckdb/deltalake); VS Code server (no es notebook-first). Se puede reevaluar con ADR si hace falta.
- **Python:** runtime 3.11.11 (ver `docs/adr/0003-python-runtime.md`).
- **Spark:** fuera de alcance; se añadirá cuando exista perfil/servicio Spark (fila 13/Fase 4).

## Criterios de aceptación

- [x] `docker compose --profile core up -d` levanta `jupyterlab` junto a MinIO.
- [x] JupyterLab responde en `${JUPYTER_PORT:-8888}` con autenticación por token/password de `.env`.
- [x] Kernel Python puede ejecutar `import duckdb; duckdb.sql("SELECT 1").fetchall()`.
- [x] Kernel Python puede configurar acceso S3 a MinIO usando endpoint interno y credenciales de entorno.
- [x] `notebooks/` está montado para persistir notebooks en el repo/workspace.
- [x] Contenedor tiene `deploy.resources.limits` CPU/RAM parametrizados.
- [x] `make lint` y `make test` pasan.
- [x] `.env.example` documenta variables de Jupyter.

## Impacto en recursos

- **Contenedor nuevo:** `jupyterlab` (perfil `core`).
- **RAM:** `4g` por defecto (`JUPYTER_MEM_LIMIT`).
- **CPU:** `2.0` por defecto (`JUPYTER_CPU_LIMIT`).
- **Puertos:** `${JUPYTER_PORT:-8888}:8888`.
- **Disco:** bind mount `./notebooks`; imagen Docker local con deps científicas básicas.

## Verificación

```bash
cp .env.example .env  # ajustar JUPYTER_TOKEN
make up PROFILE=core
docker compose --profile core ps
curl -fsS "http://localhost:${JUPYTER_PORT:-8888}/api" | head
# smoke notebook/python
docker compose --profile core exec jupyterlab python -c "import duckdb; print(duckdb.sql('SELECT 1').fetchall())"
docker compose --profile core exec jupyterlab python -c "import boto3, os; s3=boto3.client('s3', endpoint_url=os.environ['S3_ENDPOINT_URL'], aws_access_key_id=os.environ['AWS_ACCESS_KEY_ID'], aws_secret_access_key=os.environ['AWS_SECRET_ACCESS_KEY'], region_name=os.environ.get('AWS_DEFAULT_REGION','us-east-1')); print(s3.list_buckets()['Buckets'])"
make lint
make test
```

Resultado esperado: JupyterLab healthy/respondiendo, DuckDB ejecuta, cliente S3 lista bucket `openbricks`, lint/test OK.