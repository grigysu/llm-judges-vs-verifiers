"""Half-price Claude calls through Anthropic's Message Batches API.

Calls for a model marked `batch: true` are gathered for a few seconds and sent as one
batch. The callers wait until the batch is done: usually minutes, at most 24 hours.

Every batch is written to the database first thing. If the gateway stops meanwhile, the
next one collects the results, and repeating the same request joins the running batch
instead of paying again.
"""

import asyncio
import time
from collections import defaultdict
from dataclasses import dataclass

import anthropic

from .claude import from_claude, saved_blocks, to_claude
from .config import Model, Provider
from .errors import NO_REPLY, GatewayError

DISCOUNT = 0.5
GATHER_S = 5  # send once no new call has come in for this long
POLL_S = 15
MAX_CALLS = 10_000  # Anthropic allows 100,000 or 256 MB


@dataclass
class Item:
    key: str  # also the custom_id at Anthropic
    provider: str
    model: str
    model_id: str
    sample: int
    run: str
    payload: dict
    attempt_id: int = 0


class Batcher:
    def __init__(self, config, store, client_for, sleep):
        self.config, self.store, self.client_for, self.sleep = config, store, client_for, sleep
        self.waiting: dict[str, asyncio.Future] = {}
        self.queue: dict[str, list[Item]] = defaultdict(list)
        self.tasks: dict[str, asyncio.Task] = {}

    async def ask(self, model: Model, payload: dict, key: str, run: str, sample: int) -> dict:
        future = self.waiting[key] = asyncio.get_running_loop().create_future()
        try:
            if batch := self.store.open_batch_of(key):
                self._start(batch["id"], self._collect(batch["id"], batch["provider"]))
            else:
                self.queue[model.provider].append(
                    Item(key, model.provider, model.alias, model.id, sample, run, payload))
                self._start(f"gather {model.provider}", self._gather(self.config.providers[model.provider]))
            return await future
        finally:
            self.waiting.pop(key, None)

    def resume(self) -> None:
        """Collect batches that an earlier gateway left behind."""
        for batch in self.store.open_batches():
            self._start(batch["id"], self._collect(batch["id"], batch["provider"]))

    def close(self) -> None:
        for task in self.tasks.values():
            task.cancel()

    def _start(self, name: str, work) -> None:
        if name in self.tasks and not self.tasks[name].done():
            work.close()
            return
        self.tasks[name] = task = asyncio.create_task(work)
        task.add_done_callback(lambda t: self._finished(name, t))

    def _finished(self, name: str, task: asyncio.Task) -> None:
        if self.tasks.get(name) is task:
            del self.tasks[name]
        if not task.cancelled() and (e := task.exception()):  # a bug here must not leave callers waiting
            for key in list(self.waiting):
                self._answer(key, GatewayError(500, "batch_bug", f"{name}: {type(e).__name__}: {e}"))

    def _answer(self, key: str, reply: dict | GatewayError) -> None:
        future = self.waiting.get(key)
        if future is None or future.done():
            return
        if isinstance(reply, GatewayError):
            future.set_exception(reply)
        else:
            future.set_result(reply)

    async def _gather(self, provider: Provider) -> None:
        queue = self.queue[provider.name]
        while queue:
            seen = 0
            while seen < len(queue) < MAX_CALLS:
                seen = len(queue)
                await self.sleep(GATHER_S)
            items = queue[:MAX_CALLS]
            del queue[:MAX_CALLS]
            try:
                await self._submit(provider, items)
            except GatewayError as e:
                for item in items:
                    self._answer(item.key, e)

    async def _submit(self, provider: Provider, items: list[Item]) -> None:
        # The bill comes only when the batch ends, so check a rough estimate against the cap
        # now, and count it as spent until the real cost is known.
        guesses = [self.config.models[i.model].guess_usd(i.payload) * DISCOUNT for i in items]
        left = None if provider.max_usd is None else provider.max_usd - self.store.spent(provider.name)
        if left is not None and sum(guesses) > left:
            raise GatewayError(429, "insufficient_quota",
                               f"{provider.name}: this batch of {len(items)} would cost about ${sum(guesses):.2f}, "
                               f"and ${max(left, 0):.2f} is left under max_usd. Nothing was sent")
        requests = [{"custom_id": i.key, "params": to_claude(i.payload, self.store.recall_turn)} for i in items]
        client = self.client_for(provider)
        for item, usd in zip(items, guesses):
            item.attempt_id = self.store.start_attempt(item.run, item.provider, item.model, usd)
        try:
            batch = await client.messages.batches.create(requests=requests)
        except anthropic.AnthropicError as e:
            status = getattr(e, "status_code", NO_REPLY)
            for item in items:
                self.store.finish_attempt(item.attempt_id, status, 0, 0)
            code = 401 if status in (401, 403) else 400 if 400 <= status < 500 and status != 429 else 503
            raise GatewayError(code, "batch_not_accepted", f"batch not accepted: {e}"[:400]) from None
        self.store.save_batch(batch.id, provider.name, [vars(i) for i in items])
        print(f"Sent {len(items)} calls at half price ({batch.id}). Waiting for Anthropic.", flush=True)
        self._start(batch.id, self._collect(batch.id, provider.name))

    async def _collect(self, batch_id: str, provider_name: str) -> None:
        items = {i["key"]: Item(**i) for i in self.store.batch_items(batch_id)}
        began = time.monotonic()
        try:
            client = self.client_for(self.config.providers[provider_name])
            while True:
                try:
                    if (await client.messages.batches.retrieve(batch_id)).processing_status == "ended":
                        results = [r async for r in await client.messages.batches.results(batch_id)]
                        break
                except (anthropic.APIConnectionError, anthropic.InternalServerError, anthropic.RateLimitError):
                    pass  # try again at the next poll
                await self.sleep(POLL_S)
        except (anthropic.AnthropicError, GatewayError) as e:
            signed_out = getattr(e, "status_code", 401) in (401, 403)  # no status: the sign-in itself is broken
            problem = GatewayError(401 if signed_out else 503, "batch_not_collected",
                                   f"batch {batch_id} is safe at Anthropic but could not be collected: {e}"[:400])
            for key in items:
                self._answer(key, problem)
            return

        seconds, failed = round(time.monotonic() - began, 3), 0
        for entry in results:
            item, result = items.pop(entry.custom_id), entry.result
            if result.type == "succeeded":
                reply = from_claude(result.message) | {"claude_batch": batch_id}
                usd = self.config.models[item.model].cost(reply["usage"]) * DISCOUNT
                self.store.save_turn(saved_blocks(result.message))
                self.store.put(item.key, item.provider, item.model_id, item.sample, item.payload, reply)
                self.store.finish_attempt(item.attempt_id, 200, seconds, usd)
                self._answer(item.key, reply)
                continue
            failed += 1
            error = result.error.error if result.type == "errored" else None
            rejected = error is not None and error.type == "invalid_request_error"
            self.store.finish_attempt(item.attempt_id, 400 if rejected else 503, seconds, 0)  # not billed
            self._answer(item.key, GatewayError(
                400 if rejected else 503, "upstream_rejected" if rejected else "batch_call_failed",
                f"{item.model}: {result.type} in batch {batch_id}. {error.message if error else 'Ask again.'}"))
        for item in items.values():  # not in the results at all
            self.store.finish_attempt(item.attempt_id, NO_REPLY, seconds, 0)
            self._answer(item.key, GatewayError(503, "batch_call_failed", f"no result in batch {batch_id}. Ask again."))
        self.store.close_batch(batch_id)
        print(f"Batch {batch_id} is done: {len(results) - failed} answered, {failed} failed.", flush=True)
