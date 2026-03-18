from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError


class PromptLoadError(RuntimeError):
    pass


class PromptAsset(BaseModel):
    id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    description: str = Field(min_length=1)
    prompt_body: str = Field(min_length=1)


_BASE_DIR = Path(__file__).resolve().parents[1]
_PROMPTS_DIR = _BASE_DIR / "prompts"


@lru_cache(maxsize=128)
def load_prompt(prompt_id: str) -> PromptAsset:
    prompt_path = _PROMPTS_DIR / f"{prompt_id}.json"
    if not prompt_path.exists():
        raise PromptLoadError(f"Prompt 文件不存在: prompt_id={prompt_id} path={prompt_path}")

    try:
        raw = json.loads(prompt_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise PromptLoadError(f"Prompt JSON 读取失败: prompt_id={prompt_id} path={prompt_path} error={exc}") from exc

    raw_prompt_body = raw.get("prompt_body")
    if isinstance(raw_prompt_body, list):
        raw["prompt_body"] = "\n".join([str(x) for x in raw_prompt_body])
    elif raw_prompt_body is None:
        raw_prompt_content = raw.get("prompt_content")
        if isinstance(raw_prompt_content, list):
            raw["prompt_body"] = "\n".join([str(x) for x in raw_prompt_content])

    try:
        asset = PromptAsset.model_validate(raw)
    except ValidationError as exc:
        raise PromptLoadError(
            f"Prompt JSON 结构校验失败: prompt_id={prompt_id} path={prompt_path} error={exc}"
        ) from exc

    if asset.id != prompt_id:
        raise PromptLoadError(
            f"Prompt id 不匹配: prompt_id={prompt_id} file_id={asset.id} path={prompt_path}"
        )

    return asset
