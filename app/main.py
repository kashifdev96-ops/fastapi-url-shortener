"""FastAPI application: shorten, redirect, stats, and health endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import __version__
from app.config import Settings, get_settings
from app.database import get_db, init_db
from app.logging_config import configure_logging, get_logger
from app.models import Link
from app.ratelimit import rate_limit
from app.schemas import HealthResponse, ShortenRequest, ShortenResponse, StatsResponse
from app.shortener import encode

logger = get_logger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: configure logging and create tables on startup."""

    configure_logging()
    init_db()
    logger.info("service.startup", extra={"version": __version__})
    yield
    logger.info("service.shutdown")


app = FastAPI(
    title="FastAPI URL Shortener",
    description=(
        "A production-style URL shortener microservice: create short links, "
        "redirect visitors, and track hit counts."
    ),
    version=__version__,
    lifespan=lifespan,
)


def _get_link_by_code(db: Session, code: str) -> Link:
    """Fetch a link by code or raise a 404 ``HTTPException``."""

    link = db.execute(select(Link).where(Link.code == code)).scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short code not found")
    return link


@app.post(
    "/api/shorten",
    response_model=ShortenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit)],
    tags=["links"],
    summary="Create a short link",
)
def shorten(
    payload: ShortenRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ShortenResponse:
    """Persist a new short link and return its short URL.

    The link is inserted first to obtain an auto-incrementing id, which is then
    base62-encoded into the public short code.
    """

    target = str(payload.url)
    link = Link(code="", target_url=target)
    db.add(link)
    db.flush()  # assigns link.id without committing yet

    link.code = encode(link.id)
    db.commit()
    db.refresh(link)

    short_url = f"{settings.base_url.rstrip('/')}/{link.code}"
    logger.info(
        "link.created",
        extra={"code": link.code, "link_id": link.id, "target_url": target},
    )
    return ShortenResponse(code=link.code, short_url=short_url, target_url=target)


@app.get(
    "/api/stats/{code}",
    response_model=StatsResponse,
    tags=["links"],
    summary="Get statistics for a short link",
)
def stats(code: str, db: Session = Depends(get_db)) -> StatsResponse:
    """Return hit count and metadata for an existing short link."""

    link = _get_link_by_code(db, code)
    return StatsResponse.model_validate(link)


@app.get(
    "/healthz",
    response_model=HealthResponse,
    tags=["ops"],
    summary="Liveness probe",
)
def healthz() -> HealthResponse:
    """Lightweight liveness probe used by Docker / orchestrators."""

    return HealthResponse(status="ok")


@app.get(
    "/{code}",
    tags=["links"],
    summary="Resolve and redirect a short link",
    responses={
        307: {"description": "Temporary redirect to the target URL"},
        404: {"description": "Short code not found"},
    },
)
def redirect(code: str, db: Session = Depends(get_db)) -> RedirectResponse:
    """Resolve ``code``, increment its hit count, and 307-redirect to target."""

    link = _get_link_by_code(db, code)
    link.hits += 1
    db.commit()
    logger.info("link.redirect", extra={"code": code, "hits": link.hits})
    return RedirectResponse(
        url=link.target_url,
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )
