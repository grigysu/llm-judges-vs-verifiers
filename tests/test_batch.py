import asyncio

import pytest

from gateway.store import Store
from judge.runner import build_jobs, run_judge

from .fake_provider import claude_error
from .helpers import Rig, make_config
from .test_judge import load

RICH = {"claude": {"max_usd": 5}}


def ask(rig, text="hi"):
    return rig.ask(text, model="h", path="/r/pilot/0/v1", max_tokens=100, temperature=0)


async def test_a_grading_run_is_one_batch_at_half_price():
    rig = Rig(providers=RICH)
    jobs = build_jobs("pointwise", load("workplace_assistant"))
    rows = await run_judge(rig.client, "http://gateway", "h", "pointwise", jobs)
    assert all(r["valid"] for r in rows) and [r["id"] for r in rows] == [j["id"] for j in jobs]
    assert len(rig.fake.batches) == 1 and not rig.fake.seen  # nothing went out at full price
    sent = rig.fake.batches["msgbatch_1"]["requests"]
    assert len(sent) == 5 and all(len(r["custom_id"]) == 64 and "temperature" not in r["params"] for r in sent)
    assert rig.store.spent("claude") == pytest.approx(5 * 0.004 / 2)
    assert rig.store.open_batches() == []
    await run_judge(rig.client, "http://gateway", "h", "pointwise", jobs)
    assert len(rig.fake.batches) == 1  # the second run is free


async def test_replies_go_to_the_right_caller():
    rig = Rig(providers=RICH)
    texts = [f"q{i}" for i in range(6)]
    rig.fake.script["claude-half"].extend(
        {"type": "succeeded", "message": {
            "id": "m", "type": "message", "role": "assistant", "model": "claude-half", "stop_reason": "end_turn",
            "stop_sequence": None, "content": [{"type": "text", "text": f"answer to {t}"}],
            "usage": {"input_tokens": 1, "output_tokens": 1}}} for t in reversed(texts))
    replies = await asyncio.gather(*(ask(rig, t) for t in texts))
    assert [r.json()["choices"][0]["message"]["content"] for r in replies] == [f"answer to {t}" for t in texts]


async def test_a_restarted_gateway_collects_the_batch_without_paying_again():
    rig = Rig(providers=RICH)
    rig.fake.batch_polls = 10**9  # still running when the gateway stops
    caller = asyncio.create_task(ask(rig))
    while not rig.store.open_batches():
        await asyncio.sleep(0)
    guess = rig.store.spent("claude")
    assert guess > 0  # counted against the cap before the bill is known
    caller.cancel()
    await rig.app.state.gateway.close()

    again = Rig(providers=RICH, store=rig.store)
    again.fake.batches, again.fake.batch_polls = rig.fake.batches, 1
    assert (await ask(again)).status_code == 200
    assert len(again.fake.batches) == 1 and again.store.open_batches() == []
    assert again.store.spent("claude") == pytest.approx(0.002)


async def test_results_are_collected_at_start_even_if_nobody_asks():
    rig = Rig(providers=RICH)
    rig.fake.batch_polls = 10**9
    caller = asyncio.create_task(ask(rig))
    while not rig.store.open_batches():
        await asyncio.sleep(0)
    caller.cancel()
    await rig.app.state.gateway.close()
    again = Rig(providers=RICH, store=rig.store)
    again.fake.batches, again.fake.batch_polls = rig.fake.batches, 1
    async with again.app.router.lifespan_context(again.app):
        while again.store.open_batches():
            await asyncio.sleep(0)
    offline = Rig(offline=True, store=rig.store)
    assert (await ask(offline)).status_code == 200


async def test_failed_calls_are_not_billed_and_can_be_repeated():
    rig = Rig(providers=RICH)
    rig.fake.script["claude-half"].extend([
        {"type": "expired"},
        {"type": "errored", "error": claude_error("api_error", "oops")},
        {"type": "errored", "error": claude_error("invalid_request_error", "bad field")}])
    codes = sorted([r.status_code for r in await asyncio.gather(*(ask(rig, f"q{i}") for i in range(4)))])
    assert codes == [200, 400, 503, 503] and rig.store.spent("claude") == pytest.approx(0.002)
    codes = [r.status_code for r in await asyncio.gather(*(ask(rig, f"q{i}") for i in range(4)))]
    assert codes == [200] * 4 and len(rig.fake.batches["msgbatch_2"]["requests"]) == 3


async def test_batch_that_would_pass_the_cap_is_not_sent():
    rig = Rig()  # cap $0.01; the guess is about $0.003 a call
    replies = await asyncio.gather(*(ask(rig, f"q{i}") for i in range(10)))
    assert {r.status_code for r in replies} == {429} and not rig.fake.batches
    assert "Nothing was sent" in replies[0].json()["error"]["message"] and rig.store.spent("claude") == 0


async def test_refused_batch_costs_nothing_and_says_why():
    rig = Rig(providers=RICH)
    rig.fake.batch_errors["create"].append((400, claude_error("invalid_request_error", "credit balance is too low")))
    reply = await ask(rig)
    assert reply.status_code == 400 and "credit balance is too low" in reply.json()["error"]["message"]
    assert rig.store.spent("claude") == 0 and (await ask(rig)).status_code == 200


async def test_short_outages_while_waiting_are_ignored_but_a_lost_sign_in_is_reported():
    rig = Rig(providers=RICH)
    rig.fake.batch_errors["poll"].extend([(500, claude_error("api_error", "x")), (529, claude_error("overloaded_error", "x"))])
    assert (await ask(rig)).status_code == 200
    rig.fake.batch_errors["poll"].append((401, claude_error("authentication_error", "expired")))
    reply = await ask(rig, "other")
    assert reply.status_code == 401 and "safe at Anthropic" in reply.json()["error"]["message"]
    assert (await ask(rig, "other")).status_code == 200 and len(rig.fake.batches) == 2


async def test_six_hundred_calls_fit_in_one_batch():
    rig = Rig(providers=RICH)
    replies = await asyncio.gather(*(ask(rig, f"q{i}") for i in range(600)))
    assert {r.status_code for r in replies} == {200} and len(rig.fake.batches) == 1


def test_only_claude_models_can_be_batched():
    with pytest.raises(ValueError, match="only with Anthropic"):
        make_config(models={"a": {"batch": True}})


async def test_agent_turns_are_never_batched():
    rig = Rig(providers=RICH)
    tool = {"type": "function", "function": {"name": "add", "parameters": {"type": "object", "properties": {}}}}
    reply = await rig.ask("hi", model="h", max_tokens=100, tools=[tool])
    assert reply.status_code == 200 and len(rig.fake.seen) == 1 and not rig.fake.batches
    assert rig.store.spent("claude") == pytest.approx(0.004)  # full price
