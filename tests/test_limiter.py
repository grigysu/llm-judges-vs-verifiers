import asyncio

import pytest

from gateway.limiter import Limiter, ModelBlocked

from .helpers import VirtualTime, make_config


def make(**overrides):
    config, time = make_config(**overrides), VirtualTime()
    return config, time, Limiter(config, time.clock, time.sleep, jitter=lambda: 0.0)


async def run_many(limiter, time, model, n, hold=0.0):
    starts = []

    async def one():
        async with limiter.slot(model) as at:
            starts.append(at)
            if hold:
                await time.sleep(hold)

    await asyncio.gather(*(one() for _ in range(n)))
    return starts


async def test_requests_to_one_model_are_evenly_spaced():
    config, time, limiter = make()
    starts = await run_many(limiter, time, config.models["a"], 10)
    assert starts == pytest.approx([3.0 * i for i in range(10)])  # 20 rpm


async def test_models_share_the_account_limit():
    config, time, limiter = make(providers={"p": {"rpm": 30}})
    a, b = await asyncio.gather(run_many(limiter, time, config.models["a"], 15),
                                run_many(limiter, time, config.models["b"], 15))
    starts = sorted(a + b)
    assert min(y - x for x, y in zip(starts, starts[1:])) >= 2.0 - 1e-6  # 30 rpm together
    for lane in (a, b):
        assert min(y - x for x, y in zip(lane, lane[1:])) >= 3.0 - 1e-6  # 20 rpm each
    assert abs(len([s for s in starts if s < 40]) - 20) <= 1  # and the account is kept busy


async def test_concurrency_cap_holds_for_slow_replies():
    config, time, limiter = make(models={"a": {"max_concurrent": 2}})
    model, peak = config.models["a"], 0

    async def one():
        nonlocal peak
        async with limiter.slot(model):
            peak = max(peak, limiter.models["a"].active)
            await time.sleep(100)

    await asyncio.gather(*(one() for _ in range(6)))
    assert peak == 2
    assert limiter.models["a"].active == limiter.providers["p"].active == 0


async def test_slow_model_does_not_hold_up_another():
    config, time, limiter = make()
    limiter.limited(config.models["a"], 0.0, retry_after=500)
    a, b = await asyncio.gather(run_many(limiter, time, config.models["a"], 1),
                                run_many(limiter, time, config.models["b"], 5))
    assert max(b) < 20 and a[0] >= 500


async def test_429_slows_down_and_success_recovers():
    config, time, limiter = make()
    model, lane = config.models["a"], limiter.models["a"]
    limiter.limited(model, 0.0, None)
    assert lane.rpm == 10 and lane.next_at == 30
    time.now = 40
    limiter.limited(model, 35.0, None)
    assert lane.rpm == 5 and lane.next_at == 40 + 60  # pause doubled
    for _ in range(100):
        limiter.succeeded(model)
    assert lane.rpm == 20 and lane.limited_streak == 0


async def test_simultaneous_429s_count_once():
    config, time, limiter = make()
    time.now = 10
    for _ in range(4):
        limiter.limited(config.models["a"], 5.0, None)
    assert limiter.models["a"].limited_streak == 1 and limiter.models["a"].rpm == 10


async def test_blocked_model_is_left_alone_then_tried_once():
    config, time, limiter = make()
    model = config.models["a"]
    for _ in range(5):
        time.now += 1000
        limiter.limited(model, time.now - 1, None)
    with pytest.raises(ModelBlocked):
        async with limiter.slot(model):
            pass
    time.now += 901
    async with limiter.slot(model) as started:
        pass
    limiter.limited(model, started, None)  # still limited: blocked again at once
    with pytest.raises(ModelBlocked):
        async with limiter.slot(model):
            pass
