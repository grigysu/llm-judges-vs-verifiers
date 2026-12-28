"""A pretend hosted API: scripted failures, a real per-minute limit and simple judge replies.

Runs in-process for unit tests, or as a server: python -m tests.fake_provider PORT
"""

import json
import sys
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse


def completion(model: str, content: str, **extra) -> dict:
    return {
        "id": "chatcmpl-fake", "object": "chat.completion", "created": 0, "model": model,
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}, **extra,
    }


def claude_error(kind: str, message: str) -> dict:
    return {"type": "error", "error": {"type": kind, "message": message}, "request_id": "req_fake"}


def claude_message(model: str, text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_fake", "type": "message", "role": "assistant", "model": model, "stop_reason": stop_reason,
        "stop_sequence": None,
        "content": [{"type": "thinking", "thinking": "", "signature": "s"}, {"type": "text", "text": text}],
        "usage": {"input_tokens": 1000, "output_tokens": 200},
    }


def judge_reply(messages: list[dict]) -> str:
    """A crude judge: passes any run whose final message sounds finished."""
    text = messages[1]["content"] if len(messages) > 1 else messages[0]["content"]
    if '"winner"' in text:
        return json.dumps({"reason": "always the first", "winner": "A", "confidence": 70})
    scores = {c: 1 for c in ("target", "complete", "arguments", "no_extra", "grounded")}
    return "Here is my answer:\n" + json.dumps(
        {"reason": "looks fine", "criteria": scores, "verdict": "pass", "confidence": 80})


class FakeProvider:
    def __init__(self, rpm: int | None = None, clock=time.monotonic):
        self.rpm, self.clock = rpm, clock
        self.script: dict[str, deque] = defaultdict(deque)  # model -> replies to give first
        self.seen: list[dict] = []
        self.times: dict[str, deque] = defaultdict(deque)
        self.gate = None  # set to an asyncio.Event to hold replies back
        self.app = FastAPI()
        self.app.post("/v1/chat/completions")(self.chat)
        self.app.post("/v1/messages")(self.messages)
        self.batches: dict[str, dict] = {}
        self.batch_polls = 2  # how often a batch is asked about before it is done
        self.batch_errors: dict[str, deque] = defaultdict(deque)  # "create" or "poll" -> errors to give first
        self.app.post("/v1/messages/batches")(self.create_batch)
        self.app.get("/v1/messages/batches/{batch_id}")(self.get_batch)
        self.app.get("/v1/messages/batches/{batch_id}/results")(self.batch_results)
        self.app.get("/seen")(lambda: {"count": len(self.seen)})

    async def chat(self, request: Request):
        body = await request.json()
        model = body["model"]
        self.seen.append({"body": body, "auth": request.headers.get("authorization"), "at": self.clock()})
        if self.gate:
            await self.gate.wait()
        if self.script[model]:
            step = self.script[model].popleft()
            if isinstance(step, Exception):
                raise step
            status, payload, headers = step
            if isinstance(payload, str):
                return PlainTextResponse(payload, status_code=status, headers=headers)
            return JSONResponse(payload, status_code=status, headers=headers)
        if self.rpm:
            recent, now = self.times[model], self.clock()
            while recent and now - recent[0] >= 60:
                recent.popleft()
            if len(recent) >= self.rpm:
                return JSONResponse({"status": 429, "title": "Too Many Requests"}, status_code=429)
            recent.append(now)
        return completion(model, judge_reply(body["messages"]))

    async def messages(self, request: Request):
        """Claude's Messages API, with the rules that matter to us."""
        body = await request.json()
        self.seen.append({"body": body, "auth": request.headers.get("authorization"), "at": self.clock()})
        if self.script[body["model"]]:
            status, payload, headers = self.script[body["model"]].popleft()
            return JSONResponse(payload, status_code=status, headers=headers)
        if "temperature" in body or any(m["role"] == "system" for m in body["messages"]):
            return JSONResponse(claude_error("invalid_request_error", "rejected field"), status_code=400)
        return claude_message(body["model"], judge_reply([{}, *body["messages"]]))

    def _batch(self, batch_id: str) -> dict:
        done = self.batches[batch_id]["polls"] >= self.batch_polls
        n = len(self.batches[batch_id]["requests"])
        return {"id": batch_id, "type": "message_batch", "processing_status": "ended" if done else "in_progress",
                "request_counts": {"processing": 0 if done else n, "succeeded": n if done else 0, "errored": 0,
                                   "canceled": 0, "expired": 0},
                "created_at": "2026-01-01T00:00:00Z", "expires_at": "2026-01-02T00:00:00Z", "ended_at": None,
                "archived_at": None, "cancel_initiated_at": None,
                "results_url": f"https://fake/v1/messages/batches/{batch_id}/results" if done else None}

    async def create_batch(self, request: Request):
        if self.batch_errors["create"]:
            status, payload = self.batch_errors["create"].popleft()
            return JSONResponse(payload, status_code=status)
        batch_id = f"msgbatch_{len(self.batches) + 1}"
        self.batches[batch_id] = {"requests": (await request.json())["requests"], "polls": 0}
        return self._batch(batch_id)

    async def get_batch(self, batch_id: str):
        if self.batch_errors["poll"]:
            status, payload = self.batch_errors["poll"].popleft()
            return JSONResponse(payload, status_code=status)
        self.batches[batch_id]["polls"] += 1
        return self._batch(batch_id)

    async def batch_results(self, batch_id: str):
        lines = []
        for r in reversed(self.batches[batch_id]["requests"]):  # Anthropic promises no order
            model = r["params"]["model"]
            if self.script[model]:
                result = self.script[model].popleft()
            else:
                result = {"type": "succeeded",
                          "message": claude_message(model, judge_reply([{}, *r["params"]["messages"]]))}
            lines.append(json.dumps({"custom_id": r["custom_id"], "result": result}))
        return PlainTextResponse("\n".join(lines) + "\n", media_type="application/x-jsonl")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(FakeProvider().app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
