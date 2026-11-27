"""Basic scaffolding tests for OpenBricks Phase 0."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_required_paths_exist() -> None:
    required = [
        REPO_ROOT / "AGENTS.md",
        REPO_ROOT / "docs" / "PARITY.md",
        REPO_ROOT / "docs" / "features" / "002-minio-storage.md",
        REPO_ROOT / "docker-compose.yml",
        REPO_ROOT / "Makefile",
        REPO_ROOT / ".env.example",
        REPO_ROOT / ".gitignore",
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
