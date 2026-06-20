# FastAPI URL Shortener

A production-style URL shortener microservice built with **FastAPI**. Create
short links, redirect visitors to the original destination, and track per-link
hit counts. The service ships with SQLite persistence via SQLAlchemy, per-IP
token-bucket rate limiting, structured JSON logging, a health endpoint, and a
multi-stage-friendly Docker setup.

> A focused backend/DevOps showcase: clean, typed Python, sensible defaults,
> tests that run fully offline, and a one-command container deployment.

---

## Features

- **Base62 short codes** — codes are a base62 encoding of the row's primary
  key: compact, collision-free, and monotonically increasing (no random-retry
  loops).
- **SQLite persistence via SQLAlchemy 2.0** — typed ORM models with the modern
  `Mapped[...]` declarative style; swap the `DATABASE_URL` for any SQLAlchemy
  backend.
- **Per-IP token-bucket rate limiting** — a thread-safe in-memory limiter
  applied to the shorten endpoint; returns `429 Too Many Requests` with a
  `Retry-After` header when exhausted.
- **Structured JSON logging** — one JSON object per log line on stdout, ready
  for Docker/Fluent Bit/Loki ingestion; uvicorn loggers are aligned to the same
  formatter.
- **Health endpoint** — `GET /healthz` for liveness probes.
- **OpenAPI docs** — interactive Swagger UI at `/docs`, ReDoc at `/redoc`.
- **Dockerized** — `python:3.12-slim`, runs as a non-root user, with a
  `docker-compose.yml` that persists the database on a named volume and wires a
  container healthcheck.

## Architecture

```
                         ┌──────────────────────────────────────────┐
   client  ──HTTP──▶     │                FastAPI app                │
                         │                                          │
   POST /api/shorten ───▶│  rate_limit (token bucket, per-IP) ─┐    │
                         │                                     ▼    │
                         │            schemas (Pydantic v2)         │
                         │                     │                    │
   GET /{code} ─────────▶│            base62 encode/decode          │
   GET /api/stats/{code} │                     │                    │
   GET /healthz          │            SQLAlchemy ORM (Link) ───────▶│──▶ SQLite
                         │                                          │
                         │      structured JSON logging → stdout    │
                         └──────────────────────────────────────────┘
```

| Layer | Module | Responsibility |
| --- | --- | --- |
| Config | `app/config.py` | Env-driven settings (pydantic-settings) |
| Persistence | `app/database.py`, `app/models.py` | Engine/session, `Link` model |
| Schemas | `app/schemas.py` | Request/response validation (Pydantic v2) |
| Codes | `app/shortener.py` | Base62 encode/decode |
| Rate limit | `app/ratelimit.py` | Token-bucket dependency |
| Logging | `app/logging_config.py` | JSON log formatter/setup |
| API | `app/main.py` | Endpoints + lifespan wiring |

## Tech stack

Python 3.12 · FastAPI · Uvicorn · SQLAlchemy 2.0 · Pydantic v2 ·
pydantic-settings · pytest · httpx · Docker / docker-compose · Ruff.

## Quickstart

### Local (virtualenv)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -r requirements-dev.txt
cp .env.example .env

uvicorn app.main:app --reload
```

Open <http://localhost:8000/docs> for interactive API documentation.

### Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

### Docker

```bash
cp .env.example .env
docker compose up --build
```

The service listens on <http://localhost:8000>; the SQLite database is
persisted on the `shortener-data` named volume.

## API reference

### `POST /api/shorten`

Create a short link.

**Request body**

```json
{ "url": "https://example.com/some/very/long/path" }
```

**Response — `201 Created`**

```json
{
  "code": "1",
  "short_url": "http://localhost:8000/1",
  "target_url": "https://example.com/some/very/long/path"
}
```

Returns `422` for an invalid URL and `429` when the per-IP rate limit is
exceeded.

### `GET /{code}`

Resolve a short code, increment its hit count, and **`307 Temporary
Redirect`** to the target URL. Returns `404` if the code is unknown.

### `GET /api/stats/{code}`

Return statistics for a short link.

```json
{
  "code": "1",
  "target_url": "https://example.com/some/very/long/path",
  "hits": 42,
  "created_at": "2026-06-20T12:00:00+00:00"
}
```

Returns `404` if the code is unknown.

### `GET /healthz`

Liveness probe.

```json
{ "status": "ok" }
```

## Example `curl`

```bash
# Create a short link
curl -s -X POST http://localhost:8000/api/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/some/very/long/path"}'

# Follow the redirect (note the 307 + Location header)
curl -i http://localhost:8000/1

# Inspect the stats
curl -s http://localhost:8000/api/stats/1

# Health check
curl -s http://localhost:8000/healthz
```

## Configuration

All settings are read from environment variables (or a `.env` file). See
[`.env.example`](.env.example).

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./shortener.db` | SQLAlchemy connection URL |
| `BASE_URL` | `http://localhost:8000` | Base used to build returned short links |
| `RATE_LIMIT_PER_MINUTE` | `60` | Per-IP shorten requests allowed per minute |

## Project layout

```
app/
  __init__.py        # package metadata / version
  config.py          # pydantic-settings configuration
  database.py        # SQLAlchemy engine, session, get_db dependency
  models.py          # Link ORM model
  schemas.py         # Pydantic request/response schemas
  shortener.py       # base62 encode/decode
  ratelimit.py       # token-bucket rate limiter dependency
  logging_config.py  # structured JSON logging
  main.py            # FastAPI app + endpoints
tests/
  test_api.py        # endpoint tests (TestClient + temp SQLite)
  test_shortener.py  # base62 + rate-limiter unit tests
Dockerfile
docker-compose.yml
```

## License

Released under the [MIT License](#license). © 2026 kashifdev96-ops.
