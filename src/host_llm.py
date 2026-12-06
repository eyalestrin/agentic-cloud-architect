"""Use the connected MCP client's model through sampling."""

import asyncio
import json
from concurrent.futures import TimeoutError
from dataclasses import dataclass
from typing import TypeVar

import anyio
from langgraph.types import interrupt
from mcp import types
from mcp.server.mcpserver.context import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.shared.exceptions import NoBackChannelError
from pydantic import BaseModel, ValidationError

from . import llm

T = TypeVar("T", bound=BaseModel)


@dataclass
class HostModels:
    research_hint: str
    review_hint: str
    research_model: str = ""
    review_model: str = ""


async def _running_loop() -> asyncio.AbstractEventLoop:
    return asyncio.get_running_loop()


class HostBackend:
    def __init__(self, models: HostModels, ctx: Context | None) -> None:
        if ctx is None or ctx.client_capabilities is None or ctx.client_capabilities.sampling is None:
            raise ToolError("This MCP client does not advertise sampling. Use a sampling-capable host or endpoint mode.")
        self.models = models
        self.ctx = ctx
        self.modern = bool(ctx.protocol_version and ctx.protocol_version >= "2026-07-28")
        self.loop = None if self.modern else anyio.from_thread.run(_running_loop)

    def model_name(self, secondary: bool = False) -> str:
        model = self.models.review_model if secondary else self.models.research_model
        if not model:
            raise ToolError("The host did not report a model for this stage.")
        return model

    def ask(self, skill: str, data: dict, schema: type[T], *, secondary: bool = False) -> T:
        hint = self.models.review_hint if secondary else self.models.research_hint
        params = types.CreateMessageRequestParams(
            messages=[types.SamplingMessage(role="user", content=types.TextContent(
                type="text", text=json.dumps(data, ensure_ascii=False)))],
            system_prompt=llm.system_prompt(skill, schema),
            max_tokens=16384,
            model_preferences=types.ModelPreferences(hints=[types.ModelHint(name=hint)]),
        )
        if self.modern:
            request = types.CreateMessageRequest(params=params)
            rendered = request.model_dump(mode="json", by_alias=True, exclude_none=True)
            raw = interrupt({"type": "host_sampling", "request": rendered})
            if not isinstance(raw, dict) or raw.get("request") != rendered:
                raise ToolError("The sampling request changed while awaiting the IDE response; start a new session.")
            try:
                response = types.CreateMessageResult.model_validate(raw.get("response"))
            except ValidationError as exc:
                raise ToolError("The IDE returned an invalid sampling response.") from exc
        else:
            assert self.loop is not None
            call = self.ctx.session.create_message(
                messages=params.messages, system_prompt=params.system_prompt, max_tokens=params.max_tokens,
                model_preferences=params.model_preferences, related_request_id=self.ctx.request_context.request_id,
            )
            future = asyncio.run_coroutine_threadsafe(call, self.loop)
            try:
                response = future.result(timeout=600)
            except TimeoutError as exc:
                future.cancel()
                raise ToolError("The IDE model request timed out.") from exc
            except NoBackChannelError as exc:
                raise ToolError("This MCP connection cannot send sampling requests. Use a compatible host or endpoint mode.") from exc
        model = response.model.strip()
        if not model:
            raise ToolError("The IDE did not report the model it used; cannot verify the review.")
        if response.role != "assistant" or response.content.type != "text":
            raise ToolError("The IDE returned a non-text model response.")
        if response.stop_reason == "maxTokens":
            raise ToolError("The IDE model response was truncated; try a model with a larger output limit.")
        content = response.content.text.strip()
        if not content:
            raise ToolError(
                "The IDE model returned an empty response. This may indicate:\n"
                "• The model crashed or timed out\n"
                "• The request was cancelled\n"
                "• The model is overloaded\n"
                "Try again or select a different model and start a new session."
            )
        if secondary:
            if model.casefold() == self.models.research_model.casefold():
                raise ToolError("The IDE selected the research model for review. Select a different review model and start a new session.")
            if self.models.review_model and model != self.models.review_model:
                raise ToolError("The IDE changed the review model during this session.")
        elif self.models.research_model and model != self.models.research_model:
            raise ToolError("The IDE changed the research model during this session.")
        try:
            result = llm.validate_response(content, schema)
        except ValidationError as exc:
            raise ToolError(f"The IDE model returned invalid {schema.__name__} JSON: {exc}") from exc
        if secondary:
            self.models.review_model = model
        else:
            self.models.research_model = model
        return result
