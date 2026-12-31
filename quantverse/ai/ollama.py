"""Client for the local Ollama server."""
import json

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


def chat(system: str, user: str, schema: dict, timeout: float = 90) -> dict:
    """Ask for JSON matching `schema`. Temperature 0, so the same evidence gives the same answer."""
    reply = _post("/api/chat", {
        "model": settings.llm_model, "stream": False, "format": schema, "keep_alive": "15m",
        "options": {"temperature": 0, "seed": 7, "num_ctx": 8192, "num_predict": 700},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}, timeout)
    try:
        return json.loads(reply["message"]["content"])
    except json.JSONDecodeError as e:
        raise Unavailable("The model returned an incomplete answer") from e


def embed(texts: list[str], timeout: float = 60) -> list[list[float]]:
    return _post("/api/embed", {"model": settings.embed_model, "input": texts, "keep_alive": "15m"}, timeout)["embeddings"]


def status() -> dict:
    try:
        r = httpx.get(settings.ollama_url + "/api/tags", timeout=2)
        names = {m["name"].removesuffix(":latest") for m in r.json()["models"]}
    except (httpx.HTTPError, ValueError, KeyError):
        return {"running": False, "llm": False, "embeddings": False}
    return {"running": True, "llm": settings.llm_model in names, "embeddings": settings.embed_model in names}
