"""Model backend for a locally connected VS Code extension."""

import logging
import os
import time
from typing import TypeVar
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel

from .. import llm

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def bridge_config() -> tuple[str, str] | None:
    url = os.environ.get("ARCHITECT_VSCODE_BRIDGE_URL")
    token = os.environ.get("ARCHITECT_VSCODE_TOKEN")
    if not url and not token:
        return None
    if not url or not token:
        raise RuntimeError("Invalid VS Code bridge configuration.")
    parsed = urlsplit(url)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.username or parsed.password
            or not parsed.port or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise RuntimeError("Invalid VS Code bridge configuration.")
    return url.rstrip("/"), token


def bridge_request(path: str, payload: dict | None = None) -> object:
    config = bridge_config()
    if config is None:
        raise RuntimeError("The VS Code model bridge is not running.")
    url, token = config
    with httpx.Client(timeout=600, trust_env=False) as client:
        response = client.post(url + path, headers={"Authorization": f"Bearer {token}"}, json=payload or {})
        if response.is_error:
            try:
                error = response.json().get("error")
            except ValueError:
                error = None
            raise RuntimeError(f"VS Code model bridge failed: {error or response.reason_phrase}")
        return response.json()


class VSCodeBackend:
    def __init__(self, research: str, review: str) -> None:
        if not research or not review or research == review:
            raise ValueError("Select two different VS Code models for research and review.")
        models = bridge_request("/models")
        if not isinstance(models, list):
            raise ValueError("VS Code returned an invalid model list.")
        available = {model["key"] for model in models if isinstance(model, dict) and isinstance(model.get("key"), str)}
        if research not in available or review not in available:
            raise ValueError("A selected model is no longer available in VS Code.")
        self.research = research
        self.review = review

    def model_name(self, secondary: bool = False) -> str:
        return self.review if secondary else self.research

    def ask(self, skill: str, data: dict, schema: type[T], *, secondary: bool = False) -> T:
        model_name = self.model_name(secondary)
        max_attempts = 3
        last_error = None
        
        for attempt in range(max_attempts):
            try:
                result = bridge_request("/completion", {
                    "model": model_name,
                    "instructions": llm.system_prompt(skill, schema),
                    "data": data,
                })
                if not isinstance(result, dict) or not isinstance(result.get("content"), str):
                    raise ValueError("VS Code returned an invalid model response.")
                content = result["content"].strip()
                if not content:
                    if attempt < max_attempts - 1:
                        wait_time = 2 ** attempt
                        logger.warning(f"VS Code model {model_name} returned empty response (attempt {attempt + 1}/{max_attempts}). Retrying in {wait_time}s...")
                        time.sleep(wait_time)
                        continue
                    raise ValueError("VS Code model returned an empty response after all retry attempts.")
                return llm.validate_response(content, schema)
            except Exception as exc:
                last_error = exc
                if attempt < max_attempts - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"VS Code model request failed (attempt {attempt + 1}/{max_attempts}): {exc}. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                raise
        
        raise ValueError(f"VS Code model request failed after {max_attempts} attempts: {last_error}")
