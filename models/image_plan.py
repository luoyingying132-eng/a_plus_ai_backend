from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl, field_validator

from models.marketing import MarketingAgentOutput


class ImageDraft(BaseModel):
    index: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=120)
    scene_description: str = Field(min_length=1, max_length=1200)
    key_elements: list[str] = Field(default_factory=list)
    text_overlay: str = Field(default="", max_length=200)
    color_palette: list[str] = Field(default_factory=list)
    negative_constraints: list[str] = Field(default_factory=list)


class ImagePlanItem(BaseModel):
    index: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=120)
    purpose: str = Field(min_length=1, max_length=300)
    composition: str = Field(min_length=1, max_length=1200)
    copywriting: str = Field(min_length=1, max_length=300)
    color_palette: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class APlusImageAgentInput(BaseModel):
    image_url: HttpUrl
    brand_color: str = Field(default="white", max_length=32)
    count: int = Field(ge=1, le=12)
    marketing_analysis: MarketingAgentOutput
    marketing_summary: str = Field(min_length=1, max_length=4000)

    @field_validator("brand_color", mode="before")
    @classmethod
    def _normalize_brand_color(cls, v: object) -> object:
        if v is None:
            return "white"
        if isinstance(v, str):
            s = v.strip()
            return s if s else "white"
        return v


class APlusImageAgentOutput(BaseModel):
    drafts: list[ImageDraft] = Field(default_factory=list)


class SecondaryImageAgentInput(BaseModel):
    brand_color: str = Field(default="white", max_length=32)
    count: int = Field(ge=1, le=12)
    marketing_analysis: MarketingAgentOutput
    marketing_summary: str = Field(min_length=1, max_length=4000)
    drafts: list[ImageDraft] = Field(default_factory=list)

    @field_validator("brand_color", mode="before")
    @classmethod
    def _normalize_brand_color(cls, v: object) -> object:
        if v is None:
            return "white"
        if isinstance(v, str):
            s = v.strip()
            return s if s else "white"
        return v


class SecondaryImageAgentOutput(BaseModel):
    image_plan: list[ImagePlanItem] = Field(default_factory=list)


class GenerateAPlusResponse(BaseModel):
    marketing_analysis: MarketingAgentOutput
    image_plan: list[ImagePlanItem]
