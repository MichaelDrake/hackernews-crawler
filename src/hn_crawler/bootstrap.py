"""Composition root: builds the service with the real adapters for every entry point."""

import os

from hn_crawler.adapters.hacker_news.client import HackerNewsClient
from hn_crawler.adapters.hacker_news.parser import HackerNewsParser
from hn_crawler.adapters.hacker_news.source import HackerNewsSource
from hn_crawler.adapters.sqlite.usage_repository import SqliteUsageRepository
from hn_crawler.application.crawler_service import CrawlerService
from hn_crawler.domain.filters import default_registry

DATABASE_PATH = os.environ.get("HN_CRAWLER_DB_PATH", "usage.db")


def build_service() -> CrawlerService:
    """Create the real adapters and plug them into the service."""
    return CrawlerService(
        source=HackerNewsSource(HackerNewsClient(), HackerNewsParser()),
        repository=SqliteUsageRepository(DATABASE_PATH),
        registry=default_registry(),
    )
