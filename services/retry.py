import asyncio
import random

async def with_retries(coro_factory, max_retries=3, base_delay=2):
    """
    coro_factory: a zero-arg function returning an awaitable. We re-create it per attempt.
    """
    last_exc = None
    for attempt in range(1, max_retries + 1):
        try:
            return await coro_factory()
        except Exception as e:
            last_exc = e
            delay = base_delay * (2 ** (attempt - 1)) + random.random()
            await asyncio.sleep(delay)
    raise last_exc
