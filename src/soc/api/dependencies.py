from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from soc.config import Settings
from soc.llm.anthropic_client import AnthropicLLM
from soc.llm.types import LLMClient
from soc.worker import TaskWorker


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_worker(request: Request) -> TaskWorker:
    return request.app.state.worker  # type: ignore[no-any-return]


def get_llm(
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> LLMClient:
    return AnthropicLLM(api_key=settings.anthropic_api_key, model=settings.anthropic_model)
