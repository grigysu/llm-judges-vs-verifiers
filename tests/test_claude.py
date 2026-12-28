import json

import pytest

from gateway.config import load_config
from judge.runner import build_jobs, run_judge

from .fake_provider import claude_error, claude_message
from .helpers import Rig, make_config
from .test_judge import load


async def ask(rig, text="hi", **body):
    return await rig.ask(text, model="s", **{"max_tokens": 100, **body})


async def test_request_is_translated_and_reply_comes_back():
    rig = Rig()
    reply = await rig.client.post("/v1/chat/completions", json={
        "model": "s", "max_tokens": 100, "temperature": 0,
        "messages": [{"role": "system", "content": "be strict"}, {"role": "user", "content": "grade"}]})
    sent = rig.fake.seen[0]
    assert sent["body"] == {
        "model": "claude-x", "max_tokens": 100, "system": "be strict", "output_config": {"effort": "low"},
        "messages": [{"role": "user", "content": "grade"}]}  # no temperature
    assert sent["auth"] == "Bearer secret-key-123"
    data = reply.json()
    assert '"verdict": "pass"' in data["choices"][0]["message"]["content"]
    assert data["choices"][0]["finish_reason"] == "stop"
    assert data["usage"] == {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1200,
                             "prompt_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0}}
    assert (await rig.client.get("/stats")).json()["runs"][0]["usd"] == 0.004  # 1000 x $2 + 200 x $10 per million


async def test_judge_runs_on_claude_and_is_cached():
    rig, jobs = Rig(providers={"claude": {"max_usd": 1}}), build_jobs("pointwise", load("workplace_assistant"))
    rows = await run_judge(rig.client, "http://gateway", "s", "pointwise", jobs)
    assert all(r["valid"] for r in rows) and len(rig.fake.seen) == 5
    await run_judge(rig.client, "http://gateway", "s", "pointwise", jobs)
    assert len(rig.fake.seen) == 5


async def test_spending_cap_stops_new_calls_but_not_the_cache():
    rig = Rig()  # cap $0.01, each call $0.004
    codes = [(await ask(rig, f"q{i}")).status_code for i in range(5)]
    assert codes == [200, 200, 200, 429, 429] and len(rig.fake.seen) == 3
    refused = (await ask(rig, "q9")).json()["error"]
    assert refused["code"] == "insufficient_quota" and "$0.01 cap" in refused["message"]
    assert (await ask(rig, "q0")).status_code == 200


@pytest.mark.parametrize("status, kind", [(529, "overloaded_error"), (500, "api_error"), (429, "rate_limit_error")])
async def test_temporary_claude_errors_are_retried(status, kind):
    rig = Rig()
    rig.fake.script["claude-x"].append((status, claude_error(kind, "try later"), {}))
    assert (await ask(rig)).status_code == 200 and len(rig.fake.seen) == 2
    assert (rig.limiter.models["s"].rpm < 60) == (status == 429)


async def test_low_credit_balance_is_reported_once():
    rig = Rig()
    rig.fake.script["claude-x"].append(
        (400, claude_error("invalid_request_error", "Your credit balance is too low"), {}))
    reply = await ask(rig)
    assert reply.status_code == 400 and "credit balance is too low" in reply.json()["error"]["message"]
    assert len(rig.fake.seen) == 1


@pytest.mark.parametrize("stop_reason, finish", [("refusal", "content_filter"), ("max_tokens", "length")])
async def test_unfinished_replies_are_marked(stop_reason, finish):
    rig = Rig()
    rig.fake.script["claude-x"].append((200, claude_message("claude-x", "", stop_reason), {}))
    data = (await ask(rig)).json()
    assert data["choices"][0]["finish_reason"] == finish and data["claude_stop_reason"] == stop_reason


@pytest.mark.parametrize("extra", [{"top_p": 0.5}, {"seed": 1}, {"max_tokens": 100, "n": 2},
                                   {"tools": [{"type": "custom"}]}, {"messages": [{"role": "critic", "content": "x"}]}])
async def test_untranslatable_requests_are_refused_not_altered(extra):
    rig = Rig()
    reply = await ask(rig, **extra)
    assert reply.status_code == 400 and "not supported" in reply.json()["error"]["message"] and not rig.fake.seen


def test_cap_without_a_price_is_a_config_error():
    with pytest.raises(ValueError, match="needs a price"):
        make_config(models={"s": {"price": None}})


def test_shipped_claude_entries():
    config = load_config()
    claude = {alias: m for alias, m in config.models.items() if m.provider == "anthropic"}
    assert {alias: m.id for alias, m in claude.items()} == {
        "opus-5": "claude-opus-5", "sonnet-5": "claude-sonnet-5", "sonnet-5.6": "claude-sonnet-5-6",
        "haiku-5.5": "claude-haiku-5-5", "opus-5.6": "claude-opus-5-6"}
    for model in claude.values():
        assert model.extra_body["output_config"] == {"effort": "low"} and "temperature" in model.omit
    assert config.providers["anthropic"].max_usd < 50


# Agents: tool calls. The request has the shape NeMo Gym's converter produces.

TOOLS = [{"type": "function", "function": {"name": name, "description": f"{name} things", "strict": True,
                                           "parameters": {"type": "object", "properties": {"x": {"type": "number"}}}}}
         for name in ("add", "sin")]
CACHE = {"type": "ephemeral"}


def gym_request(*later, **extra):
    return {"model": "s", "temperature": 1.0, "tools": TOOLS, "tool_choice": "auto", "parallel_tool_calls": False,
            "max_tokens": 100, "messages": [{"role": "system", "content": "today is Monday"},
                                            {"role": "user", "content": [{"type": "text", "text": "add 6"}]}, *later],
            **extra}


def calls(*ids, text="", usage=None, stop_reason="tool_use"):
    reply = claude_message("claude-x", text, stop_reason)
    reply["content"] += [{"type": "tool_use", "id": i, "name": "add", "input": {"x": 6, "note": "\u00e9"}} for i in ids]
    reply["usage"] |= usage or {}
    return 200, reply, {}


def results(*ids):
    return [{"role": "tool", "tool_call_id": i, "content": "7.2"} for i in ids]


async def post(rig, body, **kwargs):
    return await rig.client.post("/r/collect/0/v1/chat/completions", json=body, **kwargs)


async def test_agent_turns_keep_thinking_and_reuse_the_cached_tool_list():
    rig = Rig(providers={"claude": {"max_usd": 1}})
    rig.fake.script["claude-x"].append(calls("toolu_1", text="Adding."))
    first = (await post(rig, gym_request())).json()["choices"][0]
    assert first["finish_reason"] == "tool_calls" and first["message"]["content"] == "Adding."
    call = first["message"]["tool_calls"][0]
    assert call["id"] == "toolu_1" and call["type"] == "function" and call["function"]["name"] == "add"
    assert json.loads(call["function"]["arguments"]) == {"x": 6, "note": "\u00e9"}

    sent = rig.fake.seen[0]["body"]
    assert sent["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}
    assert sent["tools"][0] == {"name": "add", "description": "add things",
                                "input_schema": TOOLS[0]["function"]["parameters"]}
    assert sent["system"] == [{"type": "text", "text": "today is Monday", "cache_control": CACHE}]
    assert sent["cache_control"] == CACHE and "temperature" not in sent

    second = gym_request(first["message"], *results("toolu_1"))
    assert (await post(rig, second)).status_code == 200
    history = rig.fake.seen[1]["body"]["messages"]
    assert [b["type"] for b in history[1]["content"]] == ["thinking", "text", "tool_use"]
    assert history[1]["content"][0] == {"type": "thinking", "thinking": "", "signature": "s"}
    assert history[2] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_1", "content": "7.2"}]}
    # Everything before the new turn is unchanged, or Claude would reject its own thinking.
    before = {k: v for k, v in rig.fake.seen[1]["body"].items() if k != "messages"}
    assert before == {k: v for k, v in sent.items() if k != "messages"} and history[:1] == sent["messages"]

    await post(rig, gym_request())
    await post(rig, second)
    assert len(rig.fake.seen) == 2  # a repeated run comes from the cache, turn by turn


async def test_tool_list_is_cached_when_there_is_no_system_message():
    rig = Rig()
    body = gym_request()
    body["messages"] = body["messages"][1:]
    await post(rig, body)
    tools = rig.fake.seen[0]["body"]["tools"]
    assert "cache_control" not in tools[0] and tools[1]["cache_control"] == CACHE


async def test_cached_tokens_are_priced_separately():
    rig = Rig(providers={"claude": {"max_usd": 1}})
    rig.fake.script["claude-x"].append(calls("toolu_1", usage={
        "input_tokens": 1000, "cache_read_input_tokens": 6000, "cache_creation_input_tokens": 2000}))
    usage = (await post(rig, gym_request())).json()["usage"]
    assert usage["prompt_tokens"] == 9000 and usage["prompt_tokens_details"]["cached_tokens"] == 6000
    # 1000 x $2 + 6000 x $0.10 + 2000 x $2.50 + 200 x $10, per million
    assert rig.store.spent("claude") == pytest.approx(0.0096)


async def test_parallel_results_go_back_in_one_message():
    rig = Rig()
    rig.fake.script["claude-x"].append(calls("toolu_1", "toolu_2"))
    message = (await post(rig, gym_request())).json()["choices"][0]["message"]
    assert message["content"] is None
    await post(rig, gym_request(message, *results("toolu_1", "toolu_2")))
    history = rig.fake.seen[1]["body"]["messages"]
    assert len(history) == 3 and [b["tool_use_id"] for b in history[2]["content"]] == ["toolu_1", "toolu_2"]


async def test_tool_call_from_elsewhere_is_refused():
    rig = Rig()
    foreign = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "call_9", "type": "function", "function": {"name": "add", "arguments": "{}"}}]}
    reply = await post(rig, gym_request(foreign, *results("call_9")))
    assert reply.status_code == 400 and "call_9 was not made through this gateway" in reply.json()["error"]["message"]
    assert not rig.fake.seen


async def test_cut_off_tool_call_is_not_handed_to_the_agent():
    rig = Rig()
    rig.fake.script["claude-x"].append(calls("toolu_1", stop_reason="max_tokens"))
    choice = (await post(rig, gym_request())).json()["choices"][0]
    assert choice["finish_reason"] == "length" and "tool_calls" not in choice["message"]


async def test_forced_tool_calls_are_refused():
    rig = Rig()
    reply = await post(rig, gym_request(tool_choice="required"))
    assert reply.status_code == 400 and "forcing a tool call" in reply.json()["error"]["message"] and not rig.fake.seen


def test_price_must_cover_the_cache():
    with pytest.raises(ValueError, match="cache_read and cache_write"):
        make_config(models={"s": {"price": {"input": 1, "output": 2}}})


def sign_in(folder, token="signed-in-token"):
    """What `ant auth login` leaves behind, with a pretend token."""
    for name, content in {
        "configs/default.json": {"version": "1.0", "organization_id": "org", "workspace_id": "wrkspc_1",
                                 "authentication": {"type": "user_oauth"}},
        "credentials/default.json": {"version": "1.0", "type": "oauth_token", "access_token": token,
                                     "expires_at": 4102444800},
    }.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content))
        path.chmod(0o600)


async def test_sign_in_works_without_a_key(tmp_path, monkeypatch):
    monkeypatch.delenv("FAKE_KEY")
    rig = Rig()
    reply = await ask(rig)
    assert reply.status_code == 401 and "ant auth login" in reply.json()["error"]["message"] and not rig.fake.seen
    sign_in(tmp_path / "appdata" / "Anthropic")
    sign_in(tmp_path / "home" / ".config" / "anthropic")
    assert (await ask(rig)).status_code == 200  # picked up without restarting the gateway
    assert rig.fake.seen[0]["auth"] == "Bearer signed-in-token"


async def test_key_wins_over_the_sign_in(tmp_path):
    sign_in(tmp_path / "appdata" / "Anthropic")
    rig = Rig()
    await ask(rig)
    assert rig.fake.seen[0]["auth"] == "Bearer secret-key-123"


async def test_broken_sign_in_is_explained(tmp_path, monkeypatch):
    monkeypatch.delenv("FAKE_KEY")
    folder = tmp_path / "custom"
    sign_in(folder)
    (folder / "credentials" / "default.json").unlink()
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(folder))
    rig = Rig()
    reply = await ask(rig)
    assert reply.status_code == 401 and not rig.fake.seen
