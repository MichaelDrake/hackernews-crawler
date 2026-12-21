from pathlib import Path

import pytest

from hn_crawler import bootstrap
from hn_crawler.adapters.dynamodb.usage_repository import DynamoDbUsageRepository
from hn_crawler.adapters.sqlite.usage_repository import SqliteUsageRepository


def test_sqlite_is_used_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bootstrap, "DATABASE_PATH", str(tmp_path / "usage.db"))

    assert isinstance(bootstrap.build_repository(), SqliteUsageRepository)


def test_dynamodb_can_be_selected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")

    assert isinstance(bootstrap.build_repository("dynamodb"), DynamoDbUsageRepository)


def test_unknown_storage_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown HN_CRAWLER_STORAGE 'mongo'"):
        bootstrap.build_repository("mongo")
