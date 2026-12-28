from fastapi.testclient import TestClient

from hn_crawler.api import create_app
from hn_crawler.application.crawler_service import CrawlerService
from hn_crawler.application.ports import EntrySource, SourceError, UsageRepository
from hn_crawler.domain.filters import default_registry
from hn_crawler.domain.models import CrawlResultStatus, Entry, UsageRecord, UsageSummary

ENTRIES = [
    Entry(number=1, title="This title has six words total", points=10, comments=5),
    Entry(number=2, title="Short title", points=20, comments=1),
]
SUMMARY = UsageSummary(
    total_requests=3,
    requests_by_filter={"long_title_filter": 2, "short_title_filter": 1},
    error_count=1,
    average_duration_ms=1.5,
)


class FakeSource(EntrySource):
    def __init__(self, entries: list[Entry] | None) -> None:
        self._entries = entries

    def get_entries(self) -> list[Entry]:
        if self._entries is None:
            raise SourceError("unavailable")
        return self._entries


class RecordingRepository(UsageRepository):
    def __init__(self) -> None:
        self.records: list[UsageRecord] = []

    def save(self, record: UsageRecord) -> None:
        self.records.append(record)

    def summary(self) -> UsageSummary:
        return SUMMARY


def make_client(
    entries: list[Entry] | None = ENTRIES, repository: RecordingRepository | None = None
) -> TestClient:
    service = CrawlerService(
        FakeSource(entries), repository or RecordingRepository(), default_registry()
    )
    return TestClient(create_app(lambda: service))


def test_filters_lists_registered_names() -> None:
    response = make_client().get("/filters")

    assert response.status_code == 200
    assert response.json() == ["long_title_filter", "short_title_filter"]


def test_entries_returns_filtered_entries_with_word_count() -> None:
    repository = RecordingRepository()

    response = make_client(repository=repository).get("/entries?filter=long_title_filter")

    assert response.status_code == 200
    assert response.json() == [
        {
            "number": 1,
            "title": "This title has six words total",
            "points": 10,
            "comments": 5,
            "words": 6,
        }
    ]
    [record] = repository.records
    assert record.status is CrawlResultStatus.SUCCESS


def test_entries_requires_a_filter() -> None:
    assert make_client().get("/entries").status_code == 422


def test_entries_with_unknown_filter_is_not_found() -> None:
    response = make_client().get("/entries?filter=nope")

    assert response.status_code == 404
    assert "Unknown filter 'nope'" in response.json()["detail"]


def test_entries_when_source_fails_is_bad_gateway() -> None:
    repository = RecordingRepository()

    response = make_client(entries=None, repository=repository).get(
        "/entries?filter=short_title_filter"
    )

    assert response.status_code == 502
    assert response.json() == {"detail": "unavailable"}
    [record] = repository.records
    assert record.status is CrawlResultStatus.ERROR


def test_stats_returns_usage_summary() -> None:
    response = make_client().get("/stats")

    assert response.status_code == 200
    assert response.json() == {
        "total_requests": 3,
        "requests_by_filter": {"long_title_filter": 2, "short_title_filter": 1},
        "error_count": 1,
        "average_duration_ms": 1.5,
    }


def test_cors_allows_any_origin() -> None:
    response = make_client().get("/filters", headers={"Origin": "http://localhost:5173"})

    assert response.headers["access-control-allow-origin"] == "*"


def test_cors_preflight_allows_get() -> None:
    response = make_client().options(
        "/entries",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"
