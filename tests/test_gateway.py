import asyncio
import time

import httpx
import pytest

from gateway.__main__ import save_stats
from gateway.app import retry_after_seconds
from gateway.config import load_config, load_env
from gateway.store import Store, request_key

from .fake_provider import completion
from .helpers import Rig

BUSY = (429, {"status": 429, "title": "Too Many Requests"}, {})


async def test_second_identical_request_comes_from_cache():
    rig = Rig()
    first, second = await rig.ask(), await rig.ask()
    assert (first.headers["x-gateway-source"], second.headers["x-gateway-source"]) == ("fresh", "cache")
    assert first.json() == second.json() and len(rig.fake.seen) == 1


async def test_alias_becomes_full_id_and_key_is_added():
    rig = Rig()
    await rig.ask()
    assert rig.fake.seen[0]["body"]["model"] == "vendor/a"
    assert rig.fake.seen[0]["auth"] == "Bearer secret-key-123"
    await rig.ask(model="vendor/a")
    assert len(rig.fake.seen) == 1  # alias and ID share one cache entry


async def test_your_own_server_needs_no_key_and_gets_none(monkeypatch):
    rig = Rig(providers={"p": {"api_key_env": None}})
    assert (await rig.ask()).status_code == 200
    assert rig.fake.seen[0]["auth"] is None
    monkeypatch.delenv("FAKE_KEY")
    assert (await rig.ask(model="c")).status_code == 401  # a hosted model still needs its key


LOCAL = {"providers": {"local": {"base_url": "$LOCAL_URL", "rpm": 600, "max_concurrent": 2}},
         "models": {"local": {"provider": "local", "id": "$LOCAL_MODEL", "rpm": 600, "max_concurrent": 2}}}


async def test_your_own_model_is_set_in_env(monkeypatch):
    for name in ("LOCAL_URL", "LOCAL_MODEL"):
        monkeypatch.delenv(name, raising=False)
    rig = Rig(**LOCAL)
    reply = await rig.ask(model="local")
    assert reply.status_code == 400 and "LOCAL_URL is not set; add it to .env" in reply.json()["error"]["message"]
    assert "$LOCAL_MODEL" not in (await rig.client.get("/v1/models")).text
    monkeypatch.setenv("LOCAL_URL", "http://fake/v1/")
    monkeypatch.setenv("LOCAL_MODEL", "vendor/a")  # may be the name of a hosted model too
    rig = Rig(**LOCAL)
    assert (await rig.ask(model="local")).status_code == 200
    assert (rig.fake.seen[0]["body"]["model"], rig.fake.seen[0]["auth"]) == ("vendor/a", None)


async def test_a_stopped_local_server_is_reported_at_once(monkeypatch):
    monkeypatch.setenv("LOCAL_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("LOCAL_MODEL", "m")
    rig = Rig(**LOCAL)
    rig.app.state.gateway.client = httpx.AsyncClient()  # a real connection, to a port where nothing listens
    reply = await rig.ask(model="local")
    assert reply.status_code == 400 and "no model server answers at http://127.0.0.1:9/v1" in reply.json()["error"]["message"]


async def test_anything_that_changes_the_reply_changes_the_key():
    rig = Rig()
    await rig.ask()
    await rig.ask("other")
    await rig.ask(temperature=0)
    await rig.ask(model="b")
    await rig.ask(path="/r/collect/1/v1")
    assert len(rig.fake.seen) == 5
    await rig.ask(path="/r/another-run/0/v1", user="trace-id")  # labels only
    assert len(rig.fake.seen) == 5


async def test_identical_requests_at_the_same_time_share_one_call():
    rig = Rig()
    rig.fake.gate = asyncio.Event()
    waiting = [asyncio.create_task(rig.ask()) for _ in range(5)]
    await asyncio.sleep(0.05)
    rig.fake.gate.set()
    sources = sorted([(await t).headers["x-gateway-source"] for t in waiting])
    assert sources == ["fresh"] + ["shared"] * 4 and len(rig.fake.seen) == 1


async def test_caller_leaving_does_not_waste_the_reply():
    rig = Rig()
    rig.fake.gate = asyncio.Event()
    body = {"model": "a", "messages": [{"role": "user", "content": "hi"}]}
    gateway = rig.app.state.gateway
    caller = asyncio.create_task(gateway.complete(body, "default", 0))
    await asyncio.sleep(0.05)
    caller.cancel()
    rig.fake.gate.set()
    await asyncio.sleep(0.05)
    assert (await gateway.complete(body, "default", 0))[1] == "cache"


async def test_never_exceeds_a_provider_that_enforces_its_limit():
    rig = Rig(rpm=20)
    replies = await asyncio.gather(*(rig.ask(f"q{i}", model=m) for i in range(60) for m in "ab"))
    assert all(r.status_code == 200 for r in replies)
    assert len(rig.fake.seen) == 120  # not a single 429


async def test_adapts_when_the_real_limit_is_lower_than_configured():
    rig = Rig(rpm=6)  # we think 20
    replies = await asyncio.gather(*(rig.ask(f"q{i}") for i in range(60)))
    assert all(r.status_code == 200 for r in replies)
    limited = len(rig.fake.seen) - 60
    assert 0 < limited < 30


async def test_429_waits_as_told_then_succeeds():
    rig = Rig()
    rig.fake.script["vendor/a"].append((429, {"title": "busy"}, {"retry-after": "45"}))
    assert (await rig.ask()).status_code == 200
    assert rig.fake.seen[1]["at"] - rig.fake.seen[0]["at"] >= 45


async def test_model_that_stays_limited_is_given_up_not_hammered():
    rig = Rig()
    rig.fake.script["vendor/a"].extend([BUSY] * 50)
    reply = await rig.ask()
    assert reply.status_code == 503 and reply.json()["error"]["code"] == "model_blocked"
    assert len(rig.fake.seen) == 5
    assert (await rig.ask("again")).status_code == 503
    assert len(rig.fake.seen) == 5  # refused locally
    assert (await rig.ask(model="b")).status_code == 200  # other models carry on


@pytest.mark.parametrize("failure", [
    (500, {"error": "boom"}, {}),
    (504, "gateway timeout", {}),
    (200, "<html>We'll be right back</html>", {}),
    (200, {"error": {"code": 502, "message": "provider down"}}, {}),
    (200, {"choices": []}, {}),
    (200, {"choices": [{"error": {"code": 502, "message": "died midway"}, "message": {"content": "par"}}]}, {}),
    httpx.ReadTimeout("slow"),
])
async def test_temporary_failures_are_retried_and_never_cached(failure):
    rig = Rig()
    rig.fake.script["vendor/a"].extend([failure, failure])
    reply = await rig.ask()
    assert reply.status_code == 200 and "looks fine" in reply.text
    assert len(rig.fake.seen) == 3
    assert rig.limiter.models["a"].rpm == 20  # only a 429 changes the rate


async def test_gives_up_after_the_configured_tries():
    rig = Rig()
    rig.fake.script["vendor/a"].extend([(500, {"error": "boom"}, {})] * 50)
    reply = await rig.ask()
    assert reply.status_code == 503 and reply.json()["error"]["code"] == "gave_up"
    assert len(rig.fake.seen) == 8


@pytest.mark.parametrize("upstream, returned", [(400, 400), (402, 400), (404, 400), (401, 401), (403, 401)])
async def test_permanent_errors_are_not_retried(upstream, returned):
    rig = Rig()
    rig.fake.script["vendor/a"].append((upstream, {"detail": "Function not found for account"}, {}))
    reply = await rig.ask()
    assert reply.status_code == returned and "Function not found" in reply.json()["error"]["message"]
    assert len(rig.fake.seen) == 1
    assert (await rig.ask()).status_code == 200  # and the error was not cached


async def test_daily_limit_counts_every_try_and_stops():
    rig = Rig()
    rig.fake.script["vendor/c"].append((500, {"error": "boom"}, {}))
    replies = [await rig.ask(f"q{i}", model="c") for i in range(3)]
    assert [r.status_code for r in replies] == [200, 200, 429]  # 1 failed try + 2 good ones = 3
    assert replies[2].json()["error"]["code"] == "insufficient_quota"
    assert len(rig.fake.seen) == 3
    assert (await rig.ask("q0", model="c")).status_code == 200  # cached replies still work


async def test_daily_limit_holds_under_concurrency():
    rig = Rig()
    replies = await asyncio.gather(*(rig.ask(f"q{i}", model="c") for i in range(10)))
    assert sorted(r.status_code for r in replies) == [200] * 3 + [429] * 7


async def test_very_long_wait_is_reported_instead_of_waited_out():
    rig = Rig()
    reset = str(int((time.time() + 7200) * 1000))
    rig.fake.script["vendor/a"].append((429, {"error": "free-models-per-day"}, {"x-ratelimit-reset": reset}))
    reply = await rig.ask()
    assert reply.status_code == 429 and reply.json()["error"]["code"] == "insufficient_quota"
    assert "2.0 h" in reply.json()["error"]["message"] and rig.time.now < 1


async def test_bad_requests_are_refused_locally():
    rig = Rig()
    assert (await rig.ask(model="gpt-nope")).status_code == 400
    assert (await rig.ask(stream=True)).status_code == 400
    plain = await rig.client.post("/v1/chat/completions", content='{"model": "a"}', headers={"content-type": "text/plain"})
    assert plain.status_code == 400
    assert rig.fake.seen == []


async def test_missing_key_is_explained_but_cache_still_works(monkeypatch):
    rig = Rig()
    await rig.ask()
    monkeypatch.delenv("FAKE_KEY")
    assert (await rig.ask()).status_code == 200
    reply = await rig.ask("new")
    assert reply.status_code == 401 and "FAKE_KEY is not set" in reply.json()["error"]["message"]


async def test_offline_mode_never_calls_out(tmp_path):
    online = Rig(store=Store(tmp_path / "db.sqlite"))
    first = await online.ask()
    offline = Rig(store=Store(tmp_path / "db.sqlite"), offline=True)
    assert (await offline.ask()).json() == first.json()
    assert (await offline.ask("new")).status_code == 409
    assert offline.fake.seen == []


async def test_key_is_never_stored(tmp_path):
    rig = Rig(store=Store(tmp_path / "db.sqlite"))
    await rig.ask()
    rig.store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    assert b"secret-key-123" not in (tmp_path / "db.sqlite").read_bytes()


async def test_cost_log():
    rig = Rig()
    rig.fake.script["vendor/a"].append(BUSY)
    await rig.ask(path="/r/judge-pointwise/0/v1")
    await rig.ask(path="/r/judge-pointwise/0/v1")
    await rig.ask(model="nope", path="/r/judge-pointwise/0/v1")
    row, = (await rig.client.get("/stats")).json()["runs"]
    assert (row["run"], row["model"], row["calls"], row["from_cache"]) == ("judge-pointwise", "a", 2, 1)
    assert (row["tries"], row["limited"]) == (2, 1)
    assert (row["prompt_tokens"], row["completion_tokens"]) == (100, 20)  # the cache hit is free


async def test_model_list():
    ids = [m["id"] for m in (await Rig().client.get("/v1/models")).json()["data"]]
    assert ids == ["vendor/a", "vendor/b", "vendor/c", "claude-x", "claude-half"]


def test_retry_after_formats():
    get = lambda **h: retry_after_seconds(httpx.Headers({k.replace("_", "-"): v for k, v in h.items()}))
    assert get(retry_after="12") == 12
    assert get(retry_after="Wed, 21 Oct 2015 07:28:00 GMT") == 0
    assert get(x_ratelimit_reset=str(time.time() + 50)) == pytest.approx(50, abs=1)
    assert get(retry_after="soon") is None and get() is None


def test_request_key_ignores_key_order():
    assert request_key("p", {"a": 1, "b": 2}, 0) == request_key("p", {"b": 2, "a": 1}, 0)


def test_shipped_config_is_valid(tmp_path, monkeypatch):
    config = load_config()
    assert {"bolt", "lightning", "qwen", "minimax"} <= set(config.models)
    for provider in config.providers.values():
        # Only your own local server may go without a key and without https.
        assert provider.name == "local" if provider.api_key_env is None else provider.base_url.startswith("https://")
    env = tmp_path / ".env"
    env.write_text("# note\nNEW_KEY = 'abc'\nEMPTY=\nFAKE_KEY=other\n")
    monkeypatch.delenv("NEW_KEY", raising=False)
    load_env(env)
    import os
    assert os.environ.pop("NEW_KEY") == "abc" and "EMPTY" not in os.environ
    assert os.environ["FAKE_KEY"] == "secret-key-123"  # real environment wins


def test_fake_completion_shape():
    assert completion("m", "x")["choices"][0]["message"]["content"] == "x"


async def test_last_error_explains_a_failure_until_a_call_works():
    rig = Rig()
    rig.fake.script["vendor/a"].append((401, {"detail": "bad key"}, {}))
    await rig.ask("q", path="/r/agents-main/0/v1")
    url = "/last_error/agents-main/a"
    assert "bad key" in (await rig.client.get(url)).json()["error"]
    await rig.ask("q", path="/r/agents-main/0/v1")
    assert (await rig.client.get(url)).json()["error"] is None


async def test_cost_table_can_be_saved_for_sharing(tmp_path):
    rig = Rig()
    await rig.ask("q", path="/r/agents-main/0/v1")
    save_stats(rig.store, tmp_path / "costs" / "me.csv")
    header, row = (tmp_path / "costs" / "me.csv").read_text().splitlines()
    assert header.startswith("run,model,calls") and row.startswith("agents-main,a,1,")
