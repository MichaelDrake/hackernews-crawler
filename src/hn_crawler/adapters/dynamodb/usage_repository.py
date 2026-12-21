"""Adapter that stores usage records in a DynamoDB table."""

import uuid
from collections import Counter
from collections.abc import Iterator, Mapping
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import boto3

from hn_crawler.application.ports import UsageRepository
from hn_crawler.domain.models import CrawlResultStatus, UsageRecord, UsageSummary

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import DynamoDBServiceResource


class DynamoDbUsageRepository(UsageRepository):
    """Saves one item per crawler request; the table's partition key is `id` (String)."""

    def __init__(self, table_name: str, dynamodb: "DynamoDBServiceResource | None" = None) -> None:
        self._table = (dynamodb or boto3.resource("dynamodb")).Table(table_name)

    def save(self, record: UsageRecord) -> None:
        item: dict[str, Any] = {
            "id": str(uuid.uuid4()),
            "timestamp": record.timestamp.isoformat(),
            "filter_name": record.filter_name,
            "status": record.status.value,
            "entries_returned": record.entries_returned,
            # boto3 rejects floats; going through str keeps the value exact.
            "duration_ms": Decimal(str(record.duration_ms)),
        }
        if record.error is not None:
            item["error"] = record.error
        self._table.put_item(Item=item)

    def summary(self) -> UsageSummary:
        """Reads the whole table, which is fine at this scale."""
        total = errors = 0
        duration = Decimal(0)
        by_filter: Counter[str] = Counter()
        for item in self._scan():
            total += 1
            errors += item["status"] == CrawlResultStatus.ERROR.value
            duration += Decimal(str(item["duration_ms"]))
            by_filter[str(item["filter_name"])] += 1
        return UsageSummary(
            total_requests=total,
            requests_by_filter=dict(sorted(by_filter.items())),
            error_count=errors,
            average_duration_ms=float(duration / total) if total else 0.0,
        )

    def _scan(self) -> Iterator[Mapping[str, object]]:
        """Yields every item, following DynamoDB's 1 MB pagination."""
        kwargs: dict[str, Any] = {
            "ProjectionExpression": "#status, filter_name, duration_ms",
            "ExpressionAttributeNames": {"#status": "status"},
        }
        while True:
            page = self._table.scan(**kwargs)
            yield from page["Items"]
            if "LastEvaluatedKey" not in page:
                return
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
