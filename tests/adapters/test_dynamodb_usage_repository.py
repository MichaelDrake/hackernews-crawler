from collections.abc import Iterator
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import boto3
import pytest
from moto import mock_aws

from hn_crawler.adapters.dynamodb.usage_repository import DynamoDbUsageRepository
from hn_crawler.domain.models import CrawlResultStatus, UsageRecord

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import DynamoDBServiceResource

TABLE = "hn-crawler-usage"


@pytest.fixture
def dynamodb(monkeypatch: pytest.MonkeyPatch) -> Iterator["DynamoDBServiceResource"]:
    """An in-memory DynamoDB (moto) with the usage table already created."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="us-east-1")
        resource.create_table(
            TableName=TABLE,
            KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        yield resource


def make_record(
    filter_name: str, status: CrawlResultStatus, duration_ms: float, error: str | None = None
) -> UsageRecord:
    return UsageRecord(
        timestamp=datetime(2026, 11, 26, 10, 30, tzinfo=UTC),
        filter_name=filter_name,
        status=status,
        entries_returned=3,
        duration_ms=duration_ms,
        error=error,
    )


def test_save_writes_an_item_to_the_table(dynamodb: "DynamoDBServiceResource") -> None:
    DynamoDbUsageRepository(TABLE, dynamodb).save(
        make_record("long_titles", CrawlResultStatus.SUCCESS, 250.5)
    )

    [item] = dynamodb.Table(TABLE).scan()["Items"]
    assert item.pop("id")
    assert item == {
        "timestamp": "2026-11-26T10:30:00+00:00",
        "filter_name": "long_titles",
        "status": "success",
        "entries_returned": 3,
        "duration_ms": pytest.approx(250.5),
    }


def test_save_keeps_the_error_message(dynamodb: "DynamoDBServiceResource") -> None:
    DynamoDbUsageRepository(TABLE, dynamodb).save(
        make_record("long_titles", CrawlResultStatus.ERROR, 1.0, error="unavailable")
    )

    [item] = dynamodb.Table(TABLE).scan()["Items"]
    assert item["error"] == "unavailable"


def test_summary_of_an_empty_table(dynamodb: "DynamoDBServiceResource") -> None:
    summary = DynamoDbUsageRepository(TABLE, dynamodb).summary()

    assert summary.total_requests == 0
    assert summary.requests_by_filter == {}
    assert summary.error_count == 0
    assert summary.average_duration_ms == 0.0


def test_summary_counts_requests_errors_and_average_duration(
    dynamodb: "DynamoDBServiceResource",
) -> None:
    repository = DynamoDbUsageRepository(TABLE, dynamodb)
    repository.save(make_record("short_titles", CrawlResultStatus.SUCCESS, 30.0))
    repository.save(make_record("long_titles", CrawlResultStatus.SUCCESS, 10.0))
    repository.save(make_record("long_titles", CrawlResultStatus.ERROR, 20.0))

    summary = repository.summary()

    assert summary.total_requests == 3
    assert list(summary.requests_by_filter.items()) == [("long_titles", 2), ("short_titles", 1)]
    assert summary.error_count == 1
    assert summary.average_duration_ms == pytest.approx(20.0)


def test_summary_follows_scan_pagination(
    dynamodb: "DynamoDBServiceResource", monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = DynamoDbUsageRepository(TABLE, dynamodb)
    pages = [
        {
            "Items": [{"status": "success", "filter_name": "a", "duration_ms": 1}],
            "LastEvaluatedKey": {"id": "x"},
        },
        {"Items": [{"status": "error", "filter_name": "b", "duration_ms": 3}]},
    ]
    start_keys: list[object] = []

    def fake_scan(**kwargs: object) -> object:
        start_keys.append(kwargs.get("ExclusiveStartKey"))
        return pages.pop(0)

    monkeypatch.setattr(repository._table, "scan", fake_scan)

    summary = repository.summary()

    assert start_keys == [None, {"id": "x"}]
    assert summary.total_requests == 2
    assert summary.error_count == 1
    assert summary.average_duration_ms == pytest.approx(2.0)
