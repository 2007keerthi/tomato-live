"""Ask PostgreSQL and Redis if they are answering."""

from app import db, redis_client


def _status(check) -> str:
    try:
        check()
        return "up"
    except Exception:
        return "down"


def check_health() -> dict[str, str]:
    postgres = _status(db.ping)
    redis = _status(redis_client.ping)
    status = "ok" if postgres == "up" and redis == "up" else "unavailable"
    return {"status": status, "postgres": postgres, "redis": redis}
