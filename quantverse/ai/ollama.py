"""Client for the local Ollama server."""
import json
import time
from dataclasses import dataclass

import httpx

from ..config import settings


class Unavailable(Exception):
    """Ollama is off or the model is not installed."""


def _post(path: str, body: dict, timeout: float) -> dict:
    try:
        r = httpx.post(settings.ollama_url + path, json=body, timeout=httpx.Timeout(timeout, connect=2))
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        raise Unavailable(f"Ollama: {e.response.text[:200]}") from e
    except httpx.HTTPError as e:
        raise Unavailable(f"Ollama is not reachable at {settings.ollama_url} ({type(e).__name__})") from e


@dataclass
class Reply:
    text: str
    calls: list[dict]      # [{"name": ..., "arguments": {...}}]
    tokens: int
    seconds: float

    def json(self) -> dict:
        try:
            return json.loads(self.text)
        except json.JSONDecodeError as e:
            raise Unavailable("The model returned an incomplete answer") from e


def talk(model: str, messages: list[dict], schema: dict | None = None, tools: list[dict] | None = None,
         limit: int = 700, timeout: float = 120) -> Reply:
    """One model turn. With `schema` the reply is JSON; with `tools` the model may ask for lookups."""
    started = time.monotonic()
    body = {"model": model, "stream": False, "keep_alive": "15m", "messages": messages,
            "options": {"temperature": 0, "seed": 7, "num_ctx": 8192, "num_predict": limit}}
    if model.startswith("qwen3"):
        body["think"] = False
    if schema:
        body["format"] = schema
    if tools:
        body["tools"] = tools
    reply = _post("/api/chat", body, timeout)
    message = reply["message"]
    calls = [c["function"] for c in message.get("tool_calls") or []]
    return Reply(message.get("content") or "", calls, reply.get("prompt_eval_count", 0) + reply.get("eval_count", 0),
                 round(time.monotonic() - started, 2))


def embed(texts: list[str], timeout: float = 60) -> list[list[float]]:
    return _post("/api/embed", {"model": settings.embed_model, "input": texts, "keep_alive": "15m"}, timeout)["embeddings"]


def status() -> dict:
    try:
        r = httpx.get(settings.ollama_url + "/api/tags", timeout=2)
        names = {m["name"].removesuffix(":latest") for m in r.json()["models"]}
    except (httpx.HTTPError, ValueError, KeyError):
        return {"running": False, "llm": False, "embeddings": False, "team": False}
    return {"running": True, "llm": {settings.lead_model, settings.writer_model} <= names, "embeddings": settings.embed_model in names,
            "team": {settings.planner_model, settings.specialist_model, settings.writer_model, settings.skeptic_model} <= names}
