"""Shared Redis connection and tracking event publisher."""

import json

from redis import Redis
from redis.exceptions import RedisError

from app.config import settings

client = Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
)


def ping() -> None:
    client.ping()


def publish_tracking_event(order_id, event: str, data: dict) -> None:
    """Publish an order tracking event without interrupting core operations."""
    try:
        client.publish(
            f"orders:{order_id}:tracking",
            json.dumps({"event": event, "data": data}),
        )
    except RedisError:
        pass