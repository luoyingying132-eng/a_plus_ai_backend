from __future__ import annotations

import json
import logging
import re
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from models.image_plan import (
    APlusImageAgentInput,
    APlusImageAgentOutput,
    GenerateAPlusResponse,
    SecondaryImageAgentInput,
    SecondaryImageAgentOutput,
)
from models.marketing import GenerateAPlusRequest, MarketingAgentInput, MarketingAgentOutput
from models.marketing import MarketingClothingAnalysisRequest
from models.stage2 import APlusImageAgentRequest, SecondaryImageAgentRequest, VisualPlanOutput
from services.llm_client import LLMError, call_llm
from services.prompt_loader import PromptLoadError, load_prompt


logger = logging.getLogger(__name__)


class AgentOutputParseError(RuntimeError):
    pass


_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _extract_json(text: str) -> str:
    stripped = text.strip()
    stripped = _JSON_FENCE_RE.sub("", stripped).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise AgentOutputParseError(f"未找到 JSON 对象边界: preview={stripped[:200]}")
    return stripped[start : end + 1]


ModelT = TypeVar("ModelT", bound=BaseModel)


def _parse_and_validate(model: type[ModelT], text: str) -> ModelT:
    try:
        json_text = _extract_json(text)
        data = json.loads(json_text)
    except AgentOutputParseError:
        raise
    except Exception as exc:
        raise AgentOutputParseError(f"JSON 解析失败: error={exc} preview={text[:200]}") from exc

    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise AgentOutputParseError(f"Pydantic 校验失败: {exc}") from exc


def _build_prompt(prompt_body: str, payload: dict[str, Any]) -> str:
    return f"{prompt_body}\n\nINPUT_JSON:\n{json.dumps(payload, ensure_ascii=False)}\n\nOUTPUT_JSON:"


def _build_marketing_summary(m: MarketingAgentOutput, brand_color: str | None) -> str:
    points = []
    for p in m.core_selling_points[:6]:
        points.append(f"- {p.title}: {p.description}")
    scenes = f"- {m.styling.best_scenes}"
    keywords = m.styling.style_keywords
    return (
        f"产品名：{m.product_name}\n"
        f"目标受众：{m.target_audience}\n"
        f"核心卖点：\n{chr(10).join(points)}\n"
        f"风格关键词：{keywords}\n"
        f"最佳场景：\n{scenes}\n"
        f"品牌色：{brand_color or ''}"
    )

def _normalize_visual_plan_output(out: VisualPlanOutput, *, count: int, brand_color: str | None) -> VisualPlanOutput:
    bc = (brand_color or "").strip() or None
    raw_groups = list(out.groups or [])
    if len(raw_groups) < count:
        raise AgentOutputParseError(f"groups 数量不足: expected={count} actual={len(raw_groups)}")
    raw_groups = raw_groups[:count]

    normalized_groups = []
    for idx, g in enumerate(raw_groups, start=1):
        theme = (g.theme or "").strip()
        layout_type = (g.layout_type or "").strip()
        drawing_prompt = (g.drawing_prompt or "").strip()
        if not drawing_prompt:
            raise AgentOutputParseError(f"drawing_prompt 不能为空: group={idx}")
        if not theme:
            raise AgentOutputParseError(f"theme 不能为空: group={idx}")
        if not layout_type:
            raise AgentOutputParseError(f"layout_type 不能为空: group={idx}")
        normalized_groups.append(
            g.model_copy(
                update={
                    "group": idx,
                    "theme": theme,
                    "layout_type": layout_type,
                    "drawing_prompt": drawing_prompt,
                }
            )
        )

    return VisualPlanOutput.model_validate(
        {
            "user_id": "USER_ID_PLACEHOLDER",
            "count": count,
            "brand_color": bc,
            "groups": [g.model_dump(mode="json") for g in normalized_groups],
        }
    )


def run_marketing_clothing_analysis(req: MarketingClothingAnalysisRequest) -> MarketingAgentOutput:
    marketing_in = MarketingAgentInput.model_validate(req.model_dump())
    logger.info("Agent: MarketingAgent start")
    marketing_asset = load_prompt("marketing_clothing_analysis")
    marketing_prompt = _build_prompt(marketing_asset.prompt_body, marketing_in.model_dump(mode="json"))
    imgs = [str(marketing_in.image_url)]
    marketing_raw = call_llm(marketing_prompt, image_urls=imgs)
    marketing_out = _parse_and_validate(MarketingAgentOutput, marketing_raw)
    logger.info("Agent: MarketingAgent done")
    return marketing_out


def run_generate_a_plus(req: GenerateAPlusRequest) -> GenerateAPlusResponse:
    marketing_in = MarketingAgentInput.model_validate(req.model_dump())
    logger.info("Agent: MarketingAgent start")
    marketing_asset = load_prompt("marketing_clothing_analysis")
    marketing_prompt = _build_prompt(marketing_asset.prompt_body, marketing_in.model_dump(mode="json"))
    marketing_raw = call_llm(marketing_prompt, image_url=str(marketing_in.image_url))
    marketing_out = _parse_and_validate(MarketingAgentOutput, marketing_raw)
    logger.info("Agent: MarketingAgent done")

    marketing_summary = _build_marketing_summary(marketing_out, marketing_in.brand_color)
    aplus_in = APlusImageAgentInput.model_validate(
        {
            "image_url": marketing_in.image_url,
            "brand_color": marketing_in.brand_color,
            "count": marketing_in.count,
            "marketing_analysis": marketing_out.model_dump(),
            "marketing_summary": marketing_summary,
        }
    )
    logger.info("Agent: APlusImageAgent start")
    aplus_asset = load_prompt("a_plus_image_agent")
    aplus_prompt = _build_prompt(aplus_asset.prompt_body, aplus_in.model_dump(mode="json"))
    aplus_raw = call_llm(aplus_prompt, image_url=str(aplus_in.image_url))
    aplus_out = _parse_and_validate(APlusImageAgentOutput, aplus_raw)
    logger.info("Agent: APlusImageAgent done")

    secondary_in = SecondaryImageAgentInput.model_validate(
        {
            "brand_color": aplus_in.brand_color,
            "count": aplus_in.count,
            "marketing_analysis": aplus_in.marketing_analysis.model_dump(),
            "marketing_summary": aplus_in.marketing_summary,
            "drafts": [d.model_dump() for d in aplus_out.drafts],
        }
    )
    logger.info("Agent: SecondaryImageAgent start")
    secondary_asset = load_prompt("secondary_image_agent")
    secondary_prompt = _build_prompt(secondary_asset.prompt_body, secondary_in.model_dump(mode="json"))
    secondary_raw = call_llm(secondary_prompt)
    secondary_out = _parse_and_validate(SecondaryImageAgentOutput, secondary_raw)
    logger.info("Agent: SecondaryImageAgent done")

    return GenerateAPlusResponse.model_validate(
        {
            "marketing_analysis": marketing_out.model_dump(),
            "image_plan": [p.model_dump() for p in secondary_out.image_plan],
        }
    )


def run_a_plus_image_agent(req: APlusImageAgentRequest) -> VisualPlanOutput:
    logger.info("Agent: APlusImageAgent start")
    asset = load_prompt("a_plus_image_agent_groups")
    prompt = _build_prompt(asset.prompt_body, req.model_dump(mode="json"))
    imgs = [str(req.image_url)]
    if req.model_url:
        imgs.append(str(req.model_url))
    if req.refer_url:
        imgs.append(str(req.refer_url))
    raw = call_llm(prompt, image_urls=imgs, temperature=0.0)
    out = _parse_and_validate(VisualPlanOutput, raw)
    logger.info("Agent: APlusImageAgent done")
    return _normalize_visual_plan_output(out, count=req.count, brand_color=req.brand_color)


def run_secondary_image_agent(req: SecondaryImageAgentRequest) -> VisualPlanOutput:
    logger.info("Agent: SecondaryImageAgent start")
    asset = load_prompt("secondary_image_agent_groups")
    prompt = _build_prompt(asset.prompt_body, req.model_dump(mode="json"))
    imgs = [str(req.image_url)]
    if req.model_url:
        imgs.append(str(req.model_url))
    if req.refer_url:
        imgs.append(str(req.refer_url))
    raw = call_llm(prompt, image_urls=imgs, temperature=0.0)
    out = _parse_and_validate(VisualPlanOutput, raw)
    logger.info("Agent: SecondaryImageAgent done")
    return _normalize_visual_plan_output(out, count=req.count, brand_color=req.brand_color)


__all__ = [
    "AgentOutputParseError",
    "LLMError",
    "PromptLoadError",
    "run_generate_a_plus",
    "run_marketing_clothing_analysis",
    "run_a_plus_image_agent",
    "run_secondary_image_agent",
]
