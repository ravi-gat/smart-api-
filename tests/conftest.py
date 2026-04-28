import pytest
import fakeredis.aioredis


@pytest.fixture
async def redis_client():
    client = fakeredis.aioredis.FakeRedis(encoding="utf-8", decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()
