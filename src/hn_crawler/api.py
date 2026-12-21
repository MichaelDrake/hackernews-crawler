"""HTTP API: exposes the crawler service as JSON endpoints for a frontend."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from hn_crawler.application.crawler_service import CrawlerService
from hn_crawler.application.ports import SourceError
from hn_crawler.bootstrap import build_service
from hn_crawler.domain.filters import UnknownFilterError, default_registry
from hn_crawler.domain.models import Entry, UsageSummary
from hn_crawler.domain.text import count_words

ServiceFactory = Callable[[], CrawlerService]


class EntryResponse(BaseModel):
    number: int
    title: str
    points: int
    comments: int
    words: int

    @classmethod
    def from_entry(cls, entry: Entry) -> "EntryResponse":
        return cls(
            number=entry.number,
            title=entry.title,
            points=entry.points,
            comments=entry.comments,
            words=count_words(entry.title),
        )


class StatsResponse(BaseModel):
    total_requests: int
    requests_by_filter: dict[str, int]
    error_count: int
    average_duration_ms: float

    @classmethod
    def from_summary(cls, summary: UsageSummary) -> "StatsResponse":
        return cls(
            total_requests=summary.total_requests,
            requests_by_filter=dict(summary.requests_by_filter),
            error_count=summary.error_count,
            average_duration_ms=summary.average_duration_ms,
        )


def create_app(service_factory: ServiceFactory = build_service) -> FastAPI:
    """Build the app. A new service per request keeps SQLite connections on one thread."""
    app = FastAPI(title="Hacker News Crawler")
    # Open to any origin while testing; restrict to the frontend's domain before deploying.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])

    @app.get("/filters")
    def list_filters() -> list[str]:
        return default_registry().names

    @app.get("/entries")
    def get_entries(
        service: Annotated[CrawlerService, Depends(service_factory)],
        filter_name: Annotated[str, Query(alias="filter")],
    ) -> list[EntryResponse]:
        try:
            entries = service.run(filter_name)
        except UnknownFilterError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except SourceError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error
        return [EntryResponse.from_entry(entry) for entry in entries]

    @app.get("/stats")
    def get_stats(service: Annotated[CrawlerService, Depends(service_factory)]) -> StatsResponse:
        return StatsResponse.from_summary(service.usage_summary())

    return app


app = create_app()
