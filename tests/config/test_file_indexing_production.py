"""Production contract for the bounded file-indexing release."""

from pathlib import Path

from config import Settings

ROOT = Path(__file__).resolve().parents[2]
BOUND_KEYS = (
    "PDF_MAX_PAGES",
    "PDF_PARSE_TIMEOUT_SECONDS",
    "FILE_INDEX_MAX_CHARS",
    "EMBEDDING_BATCH_TIMEOUT_SECONDS",
)
BOUND_DEFAULTS = {
    "PDF_MAX_PAGES": 30,
    "PDF_PARSE_TIMEOUT_SECONDS": 45,
    "FILE_INDEX_MAX_CHARS": 80000,
    "EMBEDDING_BATCH_TIMEOUT_SECONDS": 20,
}


def test_settings_defaults_match_production_example():
    example = (ROOT / ".env.production.example").read_text(encoding="utf-8")
    for key, default in BOUND_DEFAULTS.items():
        assert Settings.model_fields[key].default == default
        assert f"{key}={default}" in example


def test_prod_compose_does_not_assign_file_index_bounds():
    compose = (ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")
    for key in BOUND_KEYS:
        assert f"{key}:" not in compose
        assert f"{key}=" not in compose


def test_indexing_migration_is_nullable_forward_only():
    migration = (
        ROOT / "alembic" / "versions" / "c4d5e6f7a8b9_add_file_indexing_status.py"
    ).read_text(encoding="utf-8")
    assert 'revision: str = "c4d5e6f7a8b9"' in migration
    assert 'down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"' in migration
    assert "indexing_status" in migration
    assert "indexing_error" in migration
    assert migration.count("nullable=True") >= 2
    assert "server_default" not in migration
