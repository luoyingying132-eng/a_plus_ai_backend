from __future__ import annotations

import os
from typing import Any

from openai import OpenAI


import logging

logger = logging.getLogger(__name__)

class LLMError(RuntimeError):
    pass


def _get_required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise LLMError(f"缺少环境变量: {name}")
    return value


def _parse_bool_env(value: str | None) -> bool | None:
    if value is None:
        return None
    s = value.strip().lower()
    if not s:
        return None
    if s in {"1", "true", "yes", "y", "on"}:
        return True
    if s in {"0", "false", "no", "n", "off"}:
        return False
    return None


def call_llm(
    prompt: str,
    image_url: str | None = None,
    image_urls: list[str] | None = None,
    temperature: float = 0.2,
) -> str:
    api_key = _get_required_env("OPENAI_API_KEY")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    base_url = os.getenv("OPENAI_BASE_URL", "").strip() or None
    if base_url:
        normalized = base_url.rstrip("/")
        if normalized.lower().endswith("/chat/completions"):
            base_url = normalized[: -len("/chat/completions")]
        else:
            base_url = normalized
    if base_url and "api.zhizengzeng.com" in base_url:
        normalized = base_url.rstrip("/")
        model_key = model.strip().lower()
        if model_key.startswith("qwen") and normalized.endswith("/google"):
            base_url = normalized.rsplit("/", 1)[0] + "/alibaba"
        elif model_key.startswith("gemini") and normalized.endswith("/alibaba"):
            base_url = normalized.rsplit("/", 1)[0] + "/google"
    force_json_env = _parse_bool_env(os.getenv("OPENAI_FORCE_JSON"))
    if force_json_env is not None:
        force_json = force_json_env
    else:
        force_json = base_url is None or "openai.com" in (base_url or "")

    try:
        urls = [u.strip() for u in (image_urls or []) if (u or "").strip()]
        if image_url and image_url.strip():
            urls = [image_url.strip(), *urls]
        urls = list(dict.fromkeys(urls))

        logger.info(f"Calling LLM: model={model} base_url={base_url} images={len(urls)} prompt_len={len(prompt)}")
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=120.0)

        content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
        for url in urls:
            content.append({"type": "image_url", "image_url": {"url": url}})

        kwargs: dict[str, Any] = {}
        if force_json:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "user", "content": content},
                ],
                temperature=temperature,
                **kwargs,
            )
            logger.info("LLM response received successfully")
        except Exception as exc:
            logger.warning(f"LLM primary call failed (force_json={force_json}): {exc}")
            if not force_json:
                raise
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "user", "content": content},
                ],
                temperature=temperature,
            )
            logger.info("LLM secondary call (no force_json) received successfully")
        text = (resp.choices[0].message.content or "").strip()
        logger.info(f"LLM output preview: {text[:200]}...")
        if not text:
            raise LLMError("LLM 返回空内容")
        return text
    except Exception as exc:
        logger.error(f"LLM 调用出错: {exc}")
        if isinstance(exc, LLMError):
            raise
        raise LLMError(f"LLM 调用失败: {exc}") from exc
