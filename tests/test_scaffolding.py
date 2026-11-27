"""Basic scaffolding tests for OpenBricks Phase 0."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_required_paths_exist() -> None:
    required = [
        REPO_ROOT / "AGENTS.md",
        REPO_ROOT / "docs" / "PARITY.md",
        REPO_ROOT / "docs" / "features" / "001-jupyterlab-workspace.md",
        REPO_ROOT / "docs" / "features" / "002-minio-storage.md",
        REPO_ROOT / "docs" / "features" / "003-delta-tables.md",
        REPO_ROOT / "docs" / "features" / "004-postgres-ingestion.md",
        REPO_ROOT / "docs" / "adr" / "0001-minio-image-source.md",
        REPO_ROOT / "docs" / "adr" / "0002-jupyterlab-image.md",
        REPO_ROOT / "docs" / "adr" / "0003-python-runtime.md",
        REPO_ROOT / "docs" / "adr" / "0004-delta-write-engine.md",
        REPO_ROOT / "docs" / "adr" / "0005-postgres-ingestion-strategy.md",
        REPO_ROOT / "docker-compose.yml",
        REPO_ROOT / "Makefile",
        REPO_ROOT / ".env.example",
        REPO_ROOT / ".gitignore",
        REPO_ROOT / "infra" / "jupyter" / "Dockerfile",
        REPO_ROOT / "infra" / "jupyter" / "requirements.txt",
        REPO_ROOT / "scripts" / "validate_sql.py",
        REPO_ROOT / "pipelines" / "delta_smoke.py",
        REPO_ROOT / "pipelines" / "bronze" / "postgres_ingest.py",
        REPO_ROOT / "infra" / "postgres-source" / "init" / "001_schema.sql",
        REPO_ROOT / "infra" / "postgres-source" / "init" / "002_seed.sql",
        REPO_ROOT / "infra" / "postgres-source" / "init" / "003_readonly.sh",
    ]
    missing = [str(path.relative_to(REPO_ROOT)) for path in required if not path.exists()]
    assert not missing, f"Missing required paths: {missing}"


def test_env_example_has_minio_vars() -> None:
    content = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    for key in [
        "MINIO_IMAGE=",
        "MINIO_ROOT_USER=",
        "MINIO_ROOT_PASSWORD=",
        "MINIO_BUCKET=",
        "MINIO_MEM_LIMIT=",
        "MINIO_CPU_LIMIT=",
    ]:
        assert key in content, f"Missing {key} in .env.example"


def test_compose_has_minio_and_limits() -> None:
    content = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "openbricks_net" in content
    assert "minio:" in content
    assert "deploy:" in content
    assert "cpus:" in content
    assert "memory:" in content
    assert "profiles:" in content
    assert "core" in content
    assert "MINIO_DEFAULT_BUCKETS" in content


def test_compose_has_jupyterlab_service() -> None:
    content = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "jupyterlab:" in content
    assert "JUPYTER_TOKEN" in content
    assert "S3_ENDPOINT_URL" in content
    assert "./notebooks:/home/jovyan/work/notebooks" in content
    assert "JUPYTER_CPU_LIMIT" in content
    assert "JUPYTER_MEM_LIMIT" in content


def test_env_example_has_jupyter_vars() -> None:
    content = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    for key in [
        "JUPYTER_TOKEN=",
        "JUPYTER_PORT=",
        "JUPYTER_MEM_LIMIT=",
        "JUPYTER_CPU_LIMIT=",
    ]:
        assert key in content, f"Missing {key} in .env.example"
