import redis.asyncio as redis
from dockerkubnets.configurations.config import settings


redis_client = redis.from_url(
    settings.REDIS_URL,
    decode_responses=True
)