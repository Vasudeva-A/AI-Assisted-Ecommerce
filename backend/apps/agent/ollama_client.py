import json
import time
from collections.abc import Generator

import requests
from django.conf import settings
from django.core.cache import cache

OLLAMA_HEALTH_CACHE_KEY = "agent_ollama_health_v1"
OLLAMA_HEALTH_CACHE_TTL = 15


class OllamaUnavailableError(Exception):
    pass


def get_ollama_base_url() -> str:
    return getattr(settings, "OLLAMA_HOST", "http://127.0.0.1:11435").rstrip("/")


def get_ollama_model() -> str:
    return getattr(settings, "OLLAMA_MODEL", "qwen2.5:1.5b").strip()


def check_ollama_health(use_cache: bool = True) -> dict:
    model_name = get_ollama_model()
    if use_cache:
        cached = cache.get(OLLAMA_HEALTH_CACHE_KEY)
        if cached is not None:
            return cached

    result = {"available": False, "model": model_name, "model_installed": False}
    try:
        response = requests.get(f"{get_ollama_base_url()}/api/tags", timeout=2)
        if response.ok:
            data = response.json()
            names = [item.get("name", "") for item in data.get("models", [])]
            installed = any(
                name == model_name
                or name.startswith(f"{model_name}:")
                or name == f"{model_name}:latest"
                for name in names
            )
            result = {
                "available": installed,
                "model": model_name,
                "model_installed": installed,
                "service_reachable": True,
            }
    except requests.RequestException:
        result["service_reachable"] = False

    if use_cache:
        cache.set(OLLAMA_HEALTH_CACHE_KEY, result, OLLAMA_HEALTH_CACHE_TTL)
    return result


def stream_chat_round(
    messages: list[dict],
    tools: list[dict] | None = None,
    *,
    num_ctx: int | None = None,
    timeout: int | None = None,
) -> Generator[dict, None, None]:
    req_timeout = timeout or getattr(settings, "OLLAMA_TIMEOUT_SECONDS", 60)
    num_predict = int(getattr(settings, "OLLAMA_NUM_PREDICT", 320))
    payload = {
        "model": get_ollama_model(),
        "messages": messages,
        "stream": True,
        "options": {
            "num_ctx": num_ctx or getattr(settings, "OLLAMA_NUM_CTX", 4096),
            "num_predict": num_predict,
            "repeat_penalty": 1.1,
            "temperature": 0.2,
        },
    }
    if tools:
        payload["tools"] = tools

    deadline = time.monotonic() + req_timeout
    try:
        with requests.post(
            f"{get_ollama_base_url()}/api/chat",
            json=payload,
            stream=True,
            timeout=(5, req_timeout),
        ) as response:
            if response.status_code == 404:
                raise OllamaUnavailableError(
                    "The AI model is not installed in the local Ollama folder."
                )
            if not response.ok:
                raise OllamaUnavailableError(f"Ollama returned an error ({response.status_code}).")
            for raw_line in response.iter_lines(decode_unicode=True):
                if time.monotonic() > deadline:
                    raise OllamaUnavailableError(
                        "The AI assistant took too long to respond. Please try again."
                    )
                if not raw_line:
                    continue
                try:
                    yield json.loads(raw_line)
                except json.JSONDecodeError:
                    continue
    except requests.Timeout as exc:
        raise OllamaUnavailableError(
            "The AI assistant took too long to respond. Please try again."
        ) from exc
    except requests.ConnectionError as exc:
        raise OllamaUnavailableError(
            "The AI assistant is currently offline. You can still browse and shop normally."
        ) from exc
    except requests.RequestException as exc:
        raise OllamaUnavailableError(
            "Could not reach the AI assistant right now. Please try again shortly."
        ) from exc
