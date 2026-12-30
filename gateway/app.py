"""OpenAI-compatible local proxy: cache, throttle, retry, log.

Use http://127.0.0.1:8080/v1 as the base URL, or put a run name and a sample number
in it: http://127.0.0.1:8080/r/collect/0/v1. The run name labels the cost log. The
sample number separates deliberate repeats, which would otherwise hit the cache.

Status codes are chosen for NeMo Gym's client, which retries 404, 408, 429 and 5xx:
problems that a retry cannot fix come back as 400, 401 or 409, and a spent daily quota
as 429 with code "insufficient_quota", which makes Gym stop.
"""

import asyncio
import os
import time
from collections.abc import Mapping
from contextlib import asynccontextmanager
from email.utils import parsedate_to_datetime

import anthropic
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .batch import Batcher
from .claude import from_claude, saved_blocks, to_claude
from .config import Config, Model, Provider
from .errors import NO_REPLY, GatewayError
from .limiter import Limiter, ModelBlocked
from .store import Store, request_key

def retry_after_seconds(headers: Mapping[str, str]) -> float | None:
    """Seconds to wait, from Retry-After or X-RateLimit-Reset (epoch s or ms)."""
    if value := headers.get("retry-after"):
        try:
            return max(0.0, float(value))
        except ValueError:
            try:
                return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
            except ValueError:
                pass
    try:
        reset = float(headers["x-ratelimit-reset"])
    except (KeyError, ValueError):
        return None
    if reset > 1e11:
        reset /= 1000
    return max(0.0, reset - time.time()) if reset > 1e9 else None


def reply_error(data) -> tuple[int, str] | None:
    """Find an error inside an HTTP 200 body. OpenRouter reports some failures this way."""
    if not isinstance(data, dict):
        return 502, "reply is not a JSON object"
    choices = data.get("choices")
    error = data.get("error") or (choices[0].get("error") if choices else None)
    if error:
        code = error.get("code") if isinstance(error, dict) else None
        return (code if isinstance(code, int) else 502), str(error)[:300]
    return None if choices else (502, "reply has no choices")


class Gateway:
    def __init__(self, config: Config, store: Store, client: httpx.AsyncClient, limiter: Limiter | None = None,
                 offline: bool = False, claude_http=None):
        self.claude_http, self.claude = claude_http, {}  # Anthropic clients, made when first needed
        self.config, self.store, self.client, self.offline = config, store, client, offline
        self.limiter = limiter or Limiter(config)
        self.in_flight: dict[str, asyncio.Task] = {}
        self.batcher = Batcher(
            config, store, lambda p: self._claude_client(p, os.environ.get(p.api_key_env or "")), self.limiter.sleep)

    async def complete(self, body: dict, run: str, sample: int) -> tuple[dict, str]:
        """Return the reply and where it came from: "cache", "shared" or "fresh"."""
        model = self.config.resolve(str(body.get("model")))
        if model is None:
            raise GatewayError(400, "unknown_model", f"{body.get('model')!r} is not in config/models.yaml")
        if body.get("stream"):
            raise GatewayError(400, "no_streaming", "the gateway does not support stream=true")

        payload = {**model.extra_body, **body, "model": model.id}
        for name in model.omit:
            payload.pop(name, None)
        if self.config.providers[model.provider].api == "anthropic":
            try:
                to_claude(payload, self.store.recall_turn)
            except (ValueError, KeyError, TypeError) as e:
                raise GatewayError(400, "bad_request", str(e)) from None
        key = request_key(model.provider, payload, sample)
        began, source, response, error = time.monotonic(), "cache", None, None
        try:
            response = self.store.get(key)
            if response is None:
                if self.offline:
                    raise GatewayError(409, "not_cached", "offline mode, and this request is not in the cache")
                task, source = self.in_flight.get(key), "shared"
                if task is None:
                    source = "fresh"
                    task = asyncio.create_task(self._fetch(model, payload, key, run, sample))
                    self.in_flight[key] = task
                    task.add_done_callback(lambda _: self.in_flight.pop(key, None))
                # Shielded: if the caller goes away, the reply is still paid for and cached.
                response = await asyncio.shield(task)
            return response, source
        except GatewayError as e:
            error = e
            raise
        finally:
            if response is not None or error is not None:
                self.store.log_call(
                    run=run, sample=sample, provider=model.provider, model=model.alias, source=source,
                    status=error.status if error else 200, seconds=round(time.monotonic() - began, 3),
                    response=response, error=str(error) if error else None,
                )

    async def _fetch(self, model: Model, payload: dict, key: str, run: str, sample: int) -> dict:
        provider = self.config.providers[model.provider]
        for setting in (provider.base_url, model.id):
            if setting.startswith("$"):
                raise GatewayError(400, "not_set_up", f"{setting[1:]} is not set; add it to .env and restart the gateway")
        api_key = os.environ.get(provider.api_key_env or "")
        if provider.api == "anthropic":
            self._claude_client(provider, api_key)  # fails here when there is no key and no sign-in
        elif provider.api_key_env and not api_key:
            raise GatewayError(401, "invalid_api_key", f"{provider.api_key_env} is not set; add it to .env")
        if model.batch and not payload.get("tools"):  # an agent needs each reply before its next turn
            return await self.batcher.ask(model, payload, key, run, sample)

        retry, problem = self.config.retry, "no tries made"
        for attempt in range(1, retry.max_attempts + 1):
            pause = 0.0
            try:
                async with self.limiter.slot(model) as started_at:
                    limit = provider.requests_per_day
                    if limit is not None and self.store.attempts_today(provider.name) >= limit:
                        raise GatewayError(429, "insufficient_quota",
                                           f"{provider.name}: used all {limit} requests for today (UTC)")
                    if provider.max_usd is not None and self.store.spent(provider.name) >= provider.max_usd:
                        raise GatewayError(429, "insufficient_quota",
                                           f"{provider.name}: reached the ${provider.max_usd:g} cap (max_usd in the config)")
                    status, headers, data, problem = await self._send(provider, api_key, model, payload, run)
            except ModelBlocked as e:
                raise GatewayError(503, "model_blocked", str(e)) from None

            if status == 200:
                self.limiter.succeeded(model)
                self.store.put(key, model.provider, model.id, sample, payload, data)
                return data
            if status == 429:
                wait = retry_after_seconds(headers)
                if wait is not None and wait > retry.max_cooldown_s:
                    raise GatewayError(429, "insufficient_quota",
                                       f"{model.alias}: provider says to wait {wait / 3600:.1f} h. {problem}")
                self.limiter.limited(model, started_at, wait)
            elif status in (NO_REPLY, 408) or status >= 500:
                pause = min(2.0 ** attempt, 60)
            else:
                code = 401 if status in (401, 403) else 400
                raise GatewayError(code, "invalid_api_key" if status == 401 else "upstream_rejected",
                                   f"{model.alias}: provider answered {status}. {problem}")
            if pause and attempt < retry.max_attempts:
                await self.limiter.sleep(pause)
        raise GatewayError(503, "gave_up", f"{model.alias}: failed {retry.max_attempts} times. Last: {problem}")

    async def _send(self, provider: Provider, api_key: str | None, model: Model, payload: dict, run: str):
        """One logged try. Returns (status, headers, data, problem)."""
        attempt_id = self.store.start_attempt(run, model.provider, model.alias)
        began = time.monotonic()
        status, usd = NO_REPLY, 0.0
        try:
            call = self._call_claude if provider.api == "anthropic" else self._call_openai
            status, headers, data, problem = await call(provider, api_key, payload)
            if isinstance(data, dict):
                usd = model.cost(data.get("usage") or {})
            return status, headers, data, problem
        finally:
            self.store.finish_attempt(attempt_id, status, round(time.monotonic() - began, 3), usd)

    async def _call_openai(self, provider: Provider, api_key: str | None, payload: dict):
        try:
            reply = await self.client.post(
                f"{provider.base_url}/chat/completions", json=payload,
                headers={"Authorization": f"Bearer {api_key}"} if api_key else {}, timeout=self.config.retry.timeout_s,
            )
        except httpx.HTTPError as e:
            if isinstance(e, httpx.ConnectError) and not provider.api_key_env:  # waiting will not start it
                raise GatewayError(400, "server_down", f"no model server answers at {provider.base_url}. Is it running?") from None
            return NO_REPLY, {}, None, f"{type(e).__name__}: {e}"
        if reply.status_code != 200:
            return reply.status_code, reply.headers, None, reply.text[:300]
        try:
            data = reply.json()
        except ValueError:
            return 502, reply.headers, None, "reply is not JSON"
        status, problem = reply_error(data) or (200, "")
        return status, reply.headers, data, problem

    def _claude_client(self, provider: Provider, api_key: str | None) -> anthropic.AsyncAnthropic:
        """Uses the API key if there is one, otherwise the `ant auth login` sign-in."""
        if provider.name not in self.claude:
            try:
                # The gateway does its own retries, so that every try is paced and logged.
                client = anthropic.AsyncAnthropic(
                    api_key=api_key or None, base_url=provider.base_url, max_retries=0,
                    timeout=self.config.retry.timeout_s, http_client=self.claude_http)
            except anthropic.AnthropicError as e:
                raise GatewayError(401, "invalid_api_key", f"the Anthropic sign-in cannot be read: {e}") from None
            if not api_key and client.credentials is None:
                raise GatewayError(401, "invalid_api_key",
                                   f"no Claude access: run `ant auth login`, or set {provider.api_key_env} in .env")
            self.claude[provider.name] = client
        return self.claude[provider.name]

    async def _call_claude(self, provider: Provider, api_key: str | None, payload: dict):
        try:
            message = await self._claude_client(provider, api_key).messages.create(
                **to_claude(payload, self.store.recall_turn))
        except anthropic.APIStatusError as e:
            return e.status_code, e.response.headers, None, str(e)[:300]
        except anthropic.APIConnectionError as e:  # timeouts too
            return NO_REPLY, {}, None, f"{type(e).__name__}: {e}"
        except anthropic.AnthropicError as e:  # the sign-in has run out or is broken
            return 401, {}, None, f"{type(e).__name__}: {e}"[:300]
        self.store.save_turn(saved_blocks(message))
        return 200, {}, from_claude(message), ""

    async def close(self) -> None:
        self.batcher.close()
        await self.client.aclose()
        for client in self.claude.values():
            await client.close()


def create_app(config: Config, store: Store, client: httpx.AsyncClient | None = None,
               limiter: Limiter | None = None, offline: bool = False, claude_http=None) -> FastAPI:
    gateway = Gateway(config, store, client or httpx.AsyncClient(), limiter, offline, claude_http)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if not offline:
            gateway.batcher.resume()
        yield
        await gateway.close()

    app = FastAPI(title="Project G gateway", lifespan=lifespan)
    app.state.gateway = gateway

    @app.exception_handler(GatewayError)
    async def on_error(_: Request, e: GatewayError):
        return JSONResponse({"error": {"message": str(e), "type": e.code, "code": e.code}}, status_code=e.status)

    @app.post("/v1/chat/completions")
    @app.post("/r/{run}/{sample}/v1/chat/completions")
    async def chat(request: Request, run: str = "default", sample: int = 0):
        # Requiring this header stops web pages open in a browser from using the gateway.
        is_json = request.headers.get("content-type", "").startswith("application/json")
        try:
            body = await request.json() if is_json else None
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise GatewayError(400, "bad_request", "send a JSON object with Content-Type: application/json")
        response, source = await gateway.complete(body, run, sample)
        return JSONResponse(response, headers={"X-Gateway-Source": source})

    @app.get("/v1/models")
    @app.get("/r/{run}/{sample}/v1/models")
    async def models():
        return {"object": "list", "data": [
            {"id": m.id, "object": "model", "owned_by": m.provider, "alias": m.alias} for m in config.models.values()
            if not m.id.startswith("$")
        ]}

    @app.get("/health")
    async def health():
        return {"ok": True, "offline": offline}

    @app.get("/last_error/{run}/{model}")
    async def last_error(run: str, model: str):
        return {"error": store.last_error(run, model)}

    @app.get("/stats")
    async def stats():
        return {"models": gateway.limiter.state(), "runs": store.summary()}

    return app
