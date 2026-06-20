"""FastAPI URL shortener microservice.

A production-style service that creates short links, redirects visitors to the
original target, and tracks per-link hit counts. Persistence is backed by
SQLite via SQLAlchemy, with per-IP token-bucket rate limiting and structured
JSON logging.
"""

__version__ = "1.0.0"
