"""Pace requests per model and per provider account.

Requests are spaced evenly, because bursts trigger 429s even under the per-minute
limit. A 429 halves the model's rate and pauses it; steady successes bring the rate
back. After several 429s in a row the model is left alone for a while, since users
report that repeated tries make NVIDIA's lockout longer.
"""

import asyncio
import random
import time
from contextlib import asynccontextmanager

from .config import Config, Model

MIN_RPM = 1.0
RECOVER_AFTER = 20  # successes in a row before speeding up


class ModelBlocked(Exception):
    def __init__(self, model: str, seconds: float):
        super().__init__(f"{model} keeps returning 429; not calling it for another {seconds:.0f}s")
        self.seconds = seconds


class Lane:
    """Rate and concurrency state for one model or one provider."""

    def __init__(self, rpm: float, max_concurrent: int):
        self.base_rpm = self.rpm = rpm
        self.max_concurrent = max_concurrent
        self.active = 0
        self.next_at = 0.0
        self.freed = asyncio.Event()
        self.queue = asyncio.Lock()
        self.ok_streak = 0
        self.limited_streak = 0
        self.penalised_at = float("-inf")
        self.open_until = float("-inf")

    @property
    def full(self) -> bool:
        return self.active >= self.max_concurrent

    def take(self, now: float) -> None:
        self.active += 1
        self.next_at = now + 60 / self.rpm

    def release(self) -> None:
        self.active -= 1
        self.freed.set()


class Limiter:
    def __init__(self, config: Config, clock=time.monotonic, sleep=asyncio.sleep, jitter=random.random):
        self.retry = config.retry
        self.clock, self.sleep, self.jitter = clock, sleep, jitter
        self.providers = {n: Lane(p.rpm, p.max_concurrent) for n, p in config.providers.items()}
        self.models = {a: Lane(m.rpm, m.max_concurrent) for a, m in config.models.items()}

    @asynccontextmanager
    async def slot(self, model: Model):
        """Wait for a turn; yields the start time. Raises ModelBlocked."""
        lane, account = self.models[model.alias], self.providers[model.provider]
        async with lane.queue:  # first come, first served within a model
            while True:
                now = self.clock()
                if lane.open_until > now:
                    raise ModelBlocked(model.alias, lane.open_until - now)
                blocker = next((x for x in (lane, account) if x.full), None)
                if blocker:
                    blocker.freed.clear()
                    await blocker.freed.wait()
                elif (wait := max(lane.next_at, account.next_at) - now) > 0:
                    await self.sleep(wait)
                else:
                    break  # nothing awaits between the checks and take()
            lane.take(now)
            account.take(now)
        try:
            yield now
        finally:
            lane.release()
            account.release()

    def succeeded(self, model: Model) -> None:
        lane = self.models[model.alias]
        lane.limited_streak = 0
        lane.ok_streak += 1
        if lane.ok_streak >= RECOVER_AFTER and lane.rpm < lane.base_rpm:
            lane.rpm = min(lane.base_rpm, lane.rpm * 1.5)
            lane.ok_streak = 0

    def limited(self, model: Model, started_at: float, retry_after: float | None) -> None:
        """Handle a 429 for a request that was sent at `started_at`."""
        lane, now = self.models[model.alias], self.clock()
        if started_at <= lane.penalised_at:
            return  # sent before the last slowdown, so it says nothing new
        lane.penalised_at = now
        lane.ok_streak = 0
        lane.limited_streak += 1
        lane.rpm = max(MIN_RPM, lane.rpm / 2)
        pause = retry_after
        if pause is None:
            pause = min(self.retry.cooldown_s * 2 ** (lane.limited_streak - 1), self.retry.max_cooldown_s)
        lane.next_at = max(lane.next_at, now + pause * (1 + 0.1 * self.jitter()))
        if lane.limited_streak >= self.retry.open_after:
            lane.open_until = now + max(self.retry.open_for_s, pause)

    def state(self) -> dict:
        now = self.clock()
        return {
            alias: {
                "rpm_now": round(lane.rpm, 1),
                "rpm_configured": lane.base_rpm,
                "active": lane.active,
                "blocked_for_s": max(0, round(lane.open_until - now)) if lane.open_until > now else 0,
            }
            for alias, lane in self.models.items()
        }
