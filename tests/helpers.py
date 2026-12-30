import asyncio
import heapq
from itertools import count

import httpx
import httpx2
from anthropic import DefaultAsyncHttpxClient

from gateway.app import create_app
from gateway.config import parse_config
from gateway.limiter import Limiter
from gateway.store import Store

from .fake_provider import FakeProvider


class VirtualTime:
    """A clock that jumps to the next sleeper, so hours of pacing test in milliseconds."""

    def __init__(self):
        self.now, self.heap, self.order, self.driver = 0.0, [], count(), None

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        done = asyncio.get_running_loop().create_future()
        heapq.heappush(self.heap, (self.now + seconds, next(self.order), done))
        if self.driver is None or self.driver.done():
            self.driver = asyncio.create_task(self._drive())
        await done

    async def _drive(self) -> None:
        while self.heap:
            for _ in range(50):  # let everything that can run, run
                await asyncio.sleep(0)
            at, _, done = heapq.heappop(self.heap)
            self.now = max(self.now, at)
            if not done.done():
                done.set_result(None)
            await asyncio.sleep(0)


def make_config(**overrides):
    raw = {
        "providers": {
            "p": {"base_url": "http://fake/v1", "api_key_env": "FAKE_KEY", "rpm": 60, "max_concurrent": 8},
            "small": {"base_url": "http://fake/v1", "api_key_env": "FAKE_KEY", "rpm": 60, "max_concurrent": 8,
                      "requests_per_day": 3},
            "claude": {"api": "anthropic", "base_url": "https://fake", "api_key_env": "FAKE_KEY", "rpm": 60,
                       "max_concurrent": 1, "max_usd": 0.01},
        },
        "models": {
            "a": {"provider": "p", "id": "vendor/a", "rpm": 20, "max_concurrent": 4},
            "b": {"provider": "p", "id": "vendor/b", "rpm": 20, "max_concurrent": 4},
            "c": {"provider": "small", "id": "vendor/c", "rpm": 60, "max_concurrent": 4},
            "s": {"provider": "claude", "id": "claude-x", "rpm": 60, "max_concurrent": 1, "omit": ["temperature"],
                  "extra_body": {"output_config": {"effort": "low"}}, 
                  "price": {"input": 2, "output": 10, "cache_read": 0.1, "cache_write": 2.5}},
            "h": {"provider": "claude", "id": "claude-half", "rpm": 60, "max_concurrent": 1, "omit": ["temperature"],
                  "price": {"input": 2, "output": 10, "cache_read": 0.1, "cache_write": 2.5}, "batch": True},
        },
        "retry": {"max_attempts": 8, "cooldown_s": 30, "max_cooldown_s": 600, "open_after": 5, "open_for_s": 900},
    }
    for section, values in overrides.items():
        for key, value in values.items():
            raw[section][key] = {**raw[section].get(key, {}), **value} if isinstance(value, dict) else value
    return parse_config(raw)


class Rig:
    """Gateway wired to a fake provider, both in-process and on virtual time."""

    def __init__(self, rpm=None, offline=False, store=None, **overrides):
        self.time = VirtualTime()
        self.fake = FakeProvider(rpm=rpm, clock=self.time.clock)
        self.store = store or Store(":memory:")
        self.config = make_config(**overrides)
        self.limiter = Limiter(self.config, self.time.clock, self.time.sleep, jitter=lambda: 0.0)
        upstream = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.fake.app))
        claude_http = DefaultAsyncHttpxClient(transport=httpx2.ASGITransport(app=self.fake.app))
        self.app = create_app(self.config, self.store, upstream, self.limiter, offline, claude_http)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://gateway")

    async def ask(self, text="hi", model="a", path="/v1", **body):
        return await self.client.post(
            f"{path}/chat/completions", json={"model": model, "messages": [{"role": "user", "content": text}], **body})
