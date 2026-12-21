"""Composition root: builds the service with the real adapters for every entry point."""

import os

from hn_crawler.adapters.dynamodb.usage_repository import DynamoDbUsageRepository
from hn_crawler.adapters.hacker_news.client import HackerNewsClient
from hn_crawler.adapters.hacker_news.parser import HackerNewsParser
from hn_crawler.adapters.hacker_news.source import HackerNewsSource
from hn_crawler.adapters.sqlite.usage_repository import SqliteUsageRepository
from hn_crawler.application.crawler_service import CrawlerService
from hn_crawler.application.ports import UsageRepository
from hn_crawler.domain.filters import default_registry

STORAGE = os.environ.get("HN_CRAWLER_STORAGE", "sqlite")
DATABASE_PATH = os.environ.get("HN_CRAWLER_DB_PATH", "usage.db")
DYNAMODB_TABLE = os.environ.get("HN_CRAWLER_DYNAMODB_TABLE", "hn-crawler-usage")


def build_repository(storage: str = STORAGE) -> UsageRepository:
    """Pick the usage store: `sqlite` (default) or `dynamodb`."""
    if storage == "sqlite":
        return SqliteUsageRepository(DATABASE_PATH)
    if storage == "dynamodb":
        return DynamoDbUsageRepository(DYNAMODB_TABLE)
    raise ValueError(f"Unknown HN_CRAWLER_STORAGE '{storage}'. Use 'sqlite' or 'dynamodb'.")


def build_service() -> CrawlerService:
    """Create the real adapters and plug them into the service."""
    return CrawlerService(
        source=HackerNewsSource(HackerNewsClient(), HackerNewsParser()),
        repository=build_repository(),
        registry=default_registry(),
    )
