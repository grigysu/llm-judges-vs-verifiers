"""Translate chat-completions requests to and from Claude's Messages API.

Claude's OpenAI-style endpoint ignores the effort setting, so Claude models go through
Anthropic's own API. Anything this file cannot translate is refused, never dropped. The one
exception is a tool's `strict` flag: other providers may ignore it, so no agent gets it.

Claude's thinking has no place in a chat-completions message, but Claude needs it back with
each tool result. So the gateway saves every reply that calls a tool, and `recall` finds it
again by tool call ID.
"""

import json
from collections.abc import Callable

from anthropic.types import Message

ACCEPTED = {"model", "messages", "max_tokens", "output_config", "tools", "tool_choice", "parallel_tool_calls",
            "stream", "user"}  # stream=true is refused earlier; user is only a label
FINISH = {"tool_use": "tool_calls", "max_tokens": "length", "model_context_window_exceeded": "length",
          "refusal": "content_filter"}
CACHE = {"type": "ephemeral"}
Recall = Callable[[str], list[dict] | None]


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list) and all(isinstance(p, dict) and p.get("type") == "text" for p in content):
        return "".join(p["text"] for p in content)
    raise ValueError("Claude models here accept only plain text messages")


def _assistant(message: dict, recall: Recall):
    calls = message.get("tool_calls")
    if not calls:
        return _text(message.get("content"))
    ids = [call["id"] for call in calls]
    blocks = recall(ids[0])
    if blocks is None or [b["id"] for b in blocks if b["type"] == "tool_use"] != ids:
        raise ValueError(f"tool call {ids[0]} was not made through this gateway, so Claude's reply cannot be restored")
    return blocks


def _tool(tool: dict) -> dict:
    if tool.get("type") != "function":
        raise ValueError(f"not supported for Claude models here: {tool.get('type')} tools")
    function = tool["function"]
    return {"name": function["name"], "description": function.get("description") or "",
            "input_schema": function.get("parameters") or {"type": "object", "properties": {}}}


def to_claude(payload: dict, recall: Recall = lambda _: None) -> dict:
    """Arguments for `client.messages.create`. Raises ValueError for unsupported requests."""
    payload = {k: v for k, v in payload.items() if v is not None}
    if unknown := sorted(set(payload) - ACCEPTED):
        raise ValueError(f"not supported for Claude models here: {', '.join(unknown)}")
    if "max_tokens" not in payload:
        raise ValueError("max_tokens is required for Claude models")
    system, messages, after_tool = [], [], False
    for message in payload["messages"]:
        role = message.get("role")
        if role in ("system", "developer"):
            system.append(_text(message.get("content")))
        elif role == "user":
            messages.append({"role": "user", "content": _text(message.get("content"))})
        elif role == "assistant":
            messages.append({"role": "assistant", "content": _assistant(message, recall)})
        elif role == "tool":
            result = {"type": "tool_result", "tool_use_id": message["tool_call_id"],
                      "content": _text(message.get("content"))}
            if after_tool:  # results of parallel calls belong in one message
                messages[-1]["content"].append(result)
            else:
                messages.append({"role": "user", "content": [result]})
        else:
            raise ValueError(f"not supported for Claude models here: {role} messages")
        after_tool = role == "tool"

    request = {"model": payload["model"], "max_tokens": payload["max_tokens"], "messages": messages}
    if system:
        request["system"] = "\n\n".join(system)
    if "output_config" in payload:
        request["output_config"] = payload["output_config"]
    if payload.get("tools"):
        request["tools"] = [_tool(t) for t in payload["tools"]]
        choice = payload.get("tool_choice", "auto")
        if choice not in ("auto", "none"):
            raise ValueError("not supported for Claude models here: forcing a tool call")
        request["tool_choice"] = {"type": choice}
        if choice == "auto" and payload.get("parallel_tool_calls") is False:
            request["tool_choice"]["disable_parallel_tool_use"] = True
        # An agent resends the same tool list on every turn, so cache it, and the run so far.
        if system:
            request["system"] = [{"type": "text", "text": request["system"], "cache_control": CACHE}]
        else:
            request["tools"][-1]["cache_control"] = CACHE
        request["cache_control"] = CACHE
    return request


def saved_blocks(message: Message) -> list[dict]:
    """The reply exactly as Claude must get it back."""
    return [block.to_dict() for block in message.content]


def from_claude(message: Message) -> dict:
    """The reply in chat-completions form. Thinking is left out, but its tokens are counted."""
    usage = message.usage
    written, read = usage.cache_creation_input_tokens or 0, usage.cache_read_input_tokens or 0
    prompt = usage.input_tokens + written + read
    reply = {"role": "assistant", "content": "".join(b.text for b in message.content if b.type == "text")}
    if message.stop_reason == "tool_use":  # a call in a reply that was cut off may be incomplete
        reply["content"] = reply["content"] or None
        reply["tool_calls"] = [
            {"id": b.id, "type": "function",
             "function": {"name": b.name, "arguments": json.dumps(b.input, ensure_ascii=False)}}
            for b in message.content if b.type == "tool_use"]
    return {
        "id": message.id,
        "object": "chat.completion",
        "created": 0,
        "model": message.model,
        "choices": [{"index": 0, "finish_reason": FINISH.get(message.stop_reason, "stop"), "message": reply}],
        "usage": {"prompt_tokens": prompt, "completion_tokens": usage.output_tokens,
                  "total_tokens": prompt + usage.output_tokens,
                  "prompt_tokens_details": {"cached_tokens": read, "cache_write_tokens": written}},
        "claude_stop_reason": message.stop_reason,
    }
