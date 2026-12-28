# hackernews-crawler

Command-line crawler that scrapes the first 30 entries of [Hacker News](https://news.ycombinator.com/) (number, title, points, comments), filters them, and stores usage data in SQLite.

| Filter | Keeps | Ordered by |
|---|---|---|
| `long_title_filter` | titles with more than 5 words | comments, highest first |
| `short_title_filter` | titles with 5 words or fewer | points, smallest first |

Only space-separated words count, and symbols are ignored: `This is - a self-explained example` has 5 words.

## Live demo

| | URL |
|---|---|
| Frontend (React + Vite on GitHub Pages, [repo](https://github.com/MichaelDrake/hackernews-web)) | https://michaeldrake.github.io/hackernews-web/ |
| API (AWS Lambda + API Gateway, `us-east-1`) | https://bkw0mbwx49.execute-api.us-east-1.amazonaws.com |

Try the API directly:

- [`/filters`](https://bkw0mbwx49.execute-api.us-east-1.amazonaws.com/filters)
- [`/entries?filter=long_title_filter`](https://bkw0mbwx49.execute-api.us-east-1.amazonaws.com/entries?filter=long_title_filter)
- [`/stats`](https://bkw0mbwx49.execute-api.us-east-1.amazonaws.com/stats)
- [`/docs`](https://bkw0mbwx49.execute-api.us-east-1.amazonaws.com/docs) (interactive docs)

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

Dependencies: `httpx` (HTTP), `beautifulsoup4` (HTML parsing), `fastapi` (API) and `boto3` (DynamoDB). Dev tools: `pytest`, `ruff`, `mypy`, `uvicorn`, `moto`. SQLite comes with Python.

## Install and run

```bash
git clone https://github.com/MichaelDrake/hackernews-crawler.git
cd hackernews-crawler
uv sync

uv run hn-crawler long_title_filter
uv run hn-crawler short_title_filter
uv run hn-crawler --stats
```
<img width="783" height="310" alt="image" src="https://github.com/user-attachments/assets/087329ab-c5e8-40b9-9d36-24ed6baa88f6" />

<img width="612" height="167" alt="image" src="https://github.com/user-attachments/assets/ddc370bb-3df9-49e9-bf9d-22362f32a26a" />


<img width="550" height="102" alt="image" src="https://github.com/user-attachments/assets/d324282e-fe27-4108-b5ce-39e84db589ed" />

## Usage data

Every request is saved as a row in the `usage` table of `usage.db`: timestamp (UTC), filter name, status (`success` or `error`), entries returned, duration in ms, and error message.

```bash
sqlite3 -header -column usage.db "SELECT * FROM usage;"
```

<img width="783" height="71" alt="image" src="https://github.com/user-attachments/assets/cec28789-10ea-42a3-870e-8fc8af6bcd3c" />

## DynamoDB storage

Usage data can be stored in AWS DynamoDB instead of SQLite. The item has the same fields as the SQLite row, plus a generated `id`.

1. Create the table once (AWS Console → DynamoDB → Create table): name `hn-crawler-usage`, partition key `id` (String), default settings (on-demand).
2. Run with DynamoDB selected. Credentials and region come from the usual AWS settings (`AWS_PROFILE`, `~/.aws/credentials`, `AWS_REGION`):

```bash
HN_CRAWLER_STORAGE=dynamodb AWS_REGION=us-east-1 uv run hn-crawler long_title_filter
HN_CRAWLER_STORAGE=dynamodb AWS_REGION=us-east-1 uv run uvicorn hn_crawler.api:app --reload
```

| Variable | Default | Meaning |
|---|---|---|
| `HN_CRAWLER_STORAGE` | `sqlite` | `sqlite` or `dynamodb` |
| `HN_CRAWLER_DB_PATH` | `usage.db` | SQLite file |
| `HN_CRAWLER_DYNAMODB_TABLE` | `hn-crawler-usage` | DynamoDB table name |

`--stats` / `GET /stats` scan the whole table, which is fine for small volumes.

## HTTP API

The same service is also available as a JSON API (FastAPI):

```bash
uv run uvicorn hn_crawler.api:app --reload
```

| Endpoint | Returns |
|---|---|
| `GET /filters` | available filter names |
| `GET /entries?filter=long_title_filter` | filtered entries (`404` unknown filter, `502` Hacker News unreachable) |
| `GET /stats` | usage summary |

Interactive docs at http://localhost:8000/docs. The database path can be changed with `HN_CRAWLER_DB_PATH` (default `usage.db`).

## Architecture

The project uses a **hexagonal architecture** (ports and adapters). The business rules don't know about HTTP, HTML or SQLite. They talk to the outside world through two ports, which adapters implement.

<img width="2250" height="1458" alt="image" src="https://github.com/user-attachments/assets/791a0e57-d107-4cd2-908a-ffbb393b4385" />


| Folder | Contains |
|---|---|
| `domain/` | `Entry`, word counting, filters |
| `application/` | Ports and `CrawlerService` |
| `adapters/` | Hacker News scraper, SQLite and DynamoDB repositories |
| `cli.py` | Command line; |

**Patterns:** Template Method (`EntryFilter.apply`), Strategy (each filter), Registry (`FilterRegistry`), Repository (SQLite), dependency injection (`CrawlerService`).

## Tests

```bash
uv run pytest            # all tests (no internet needed)
```

Tests cover the word count, both filters, the service (with in-memory fakes), the parser (saved HTML), SQLite.

Code quality checks:

```bash
uv run ruff format . && uv run ruff check . && uv run mypy
```

## Future work

This first version is a **command-line tool**, but the hexagonal architecture means new ways to use and store the data are just new adapters. The core (`domain/` and `application/`) stays the same.

<img width="2044" height="868" alt="image" src="https://github.com/user-attachments/assets/ada05ec1-aa46-4db6-8f75-768d2dcc84b7" />
