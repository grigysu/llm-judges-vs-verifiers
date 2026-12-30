"""Load config/models.yaml and .env."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    rpm: float
    max_concurrent: int
    api_key_env: str | None = None  # none for your own local server
    requests_per_day: int | None = None
    api: str = "openai"  # or "anthropic"
    max_usd: float | None = None  # stop calling once this much has been spent, ever


@dataclass(frozen=True)
class Model:
    alias: str
    provider: str
    id: str
    rpm: float
    max_concurrent: int
    extra_body: dict = field(default_factory=dict)
    omit: list[str] = field(default_factory=list)  # request fields this model rejects
    price: dict | None = None  # USD per million tokens: {input: , output: , cache_read: , cache_write: }
    batch: bool = False  # Claude only: half price for calls without tools, but replies take minutes to hours

    def guess_usd(self, payload: dict) -> float:
        """Rough price of a call before it is sent: 3 characters a token, 600 tokens of reply."""
        if not self.price:
            return 0.0
        return (self.price["input"] * len(json.dumps(payload, ensure_ascii=False)) / 3
                + self.price["output"] * 600) / 1e6

    def cost(self, usage: dict) -> float:
        if not self.price:
            return 0.0
        details = usage.get("prompt_tokens_details") or {}
        read, written = details.get("cached_tokens") or 0, details.get("cache_write_tokens") or 0
        return (self.price["input"] * ((usage.get("prompt_tokens") or 0) - read - written)
                + self.price["cache_read"] * read + self.price["cache_write"] * written
                + self.price["output"] * (usage.get("completion_tokens") or 0)) / 1e6


@dataclass(frozen=True)
class Retry:
    max_attempts: int = 8
    timeout_s: float = 600
    cooldown_s: float = 30
    max_cooldown_s: float = 600
    open_after: int = 5
    open_for_s: float = 900


@dataclass(frozen=True)
class Config:
    providers: dict[str, Provider]
    models: dict[str, Model]
    retry: Retry

    def resolve(self, name: str) -> Model | None:
        """Find a model by alias or by full ID."""
        if name in self.models:
            return self.models[name]
        return next((m for m in self.models.values() if m.id == name), None)


def from_env(value: str) -> str:
    """"$LOCAL_URL" stands for that line in .env. If it is not set it stays as it is, and the
    gateway says so when somebody calls the model."""
    return os.environ.get(value[1:], value) if value.startswith("$") else value


def parse_config(raw: dict) -> Config:
    providers = {name: Provider(name=name, **{**p, "base_url": from_env(p["base_url"]).rstrip("/")})
                 for name, p in raw["providers"].items()}
    models = {alias: Model(alias=alias, **{**m, "id": from_env(m["id"])}) for alias, m in raw["models"].items()}
    for model in models.values():
        if model.provider not in providers:
            raise ValueError(f"model {model.alias!r} uses unknown provider {model.provider!r}")
        if providers[model.provider].max_usd is not None and not model.price:
            raise ValueError(f"model {model.alias!r} needs a price, because {model.provider!r} has a max_usd")
        if model.batch and providers[model.provider].api != "anthropic":
            raise ValueError(f"model {model.alias!r}: batch works only with Anthropic")
        if model.price and set(model.price) != {"input", "output", "cache_read", "cache_write"}:
            raise ValueError(f"model {model.alias!r}: price needs input, output, cache_read and cache_write")
    ids = [m["id"] for m in raw["models"].values()]  # as written: a local copy may share a hosted model's name
    if len(ids) != len(set(ids)):
        raise ValueError("two models share the same id")
    return Config(providers, models, Retry(**raw.get("retry", {})))


def load_config(path: Path = ROOT / "config" / "models.yaml") -> Config:
    return parse_config(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def load_env(path: Path = ROOT / ".env") -> None:
    """Read KEY=value lines into the environment. Existing variables win."""
    if not Path(path).exists():
        return
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and not key.startswith("#") and value.strip():
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
