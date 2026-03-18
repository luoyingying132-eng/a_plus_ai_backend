from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


def _clean_url(v: object) -> object:
    if isinstance(v, str):
        s = v.strip()
        if s.startswith("`") and s.endswith("`") and len(s) >= 2:
            s = s[1:-1].strip()
        return s
    return v


class GenerateAPlusRequest(BaseModel):
    image_url: HttpUrl
    selling_points_raw: str = Field(min_length=1, max_length=2000)
    brand_color: str | None = Field(default=None, max_length=32)
    count: int = Field(default=4, ge=1, le=12)

    @field_validator("image_url", mode="before")
    @classmethod
    def _clean_image_url(cls, v: object) -> object:
        return _clean_url(v)

    @field_validator("brand_color", mode="before")
    @classmethod
    def _normalize_brand_color(cls, v: object) -> object:
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v


class MarketingClothingAnalysisRequest(BaseModel):
    image_url: HttpUrl
    selling_points_raw: str = Field(min_length=1, max_length=2000)

    @field_validator("image_url", mode="before")
    @classmethod
    def _clean_urls(cls, v: object) -> object:
        return _clean_url(v)


class MarketingAgentInput(BaseModel):
    image_url: HttpUrl
    model_url: HttpUrl | None = None
    selling_points_raw: str = Field(min_length=1, max_length=2000)
    brand_color: str | None = Field(default=None, max_length=32)
    count: int = Field(default=1, ge=1, le=12)

    @field_validator("image_url", "model_url", mode="before")
    @classmethod
    def _clean_image_url(cls, v: object) -> object:
        return _clean_url(v)


class MarketingCoreSellingPoint(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=1200)


class MarketingBasicProfile(BaseModel):
    material: str = Field(min_length=1, max_length=2000)
    glossiness: str = Field(min_length=1, max_length=500)
    silhouette: str = Field(min_length=1, max_length=800)


class MarketingCraftDetails(BaseModel):
    cut_structure: str = Field(min_length=1, max_length=2000)
    stitching: str = Field(min_length=1, max_length=2000)
    hardware: str = Field(min_length=1, max_length=1000)
    special_design: str = Field(min_length=1, max_length=2000)


class MarketingFunctionality(BaseModel):
    breathability: str = Field(min_length=1, max_length=1200)
    elasticity: str = Field(min_length=1, max_length=1200)
    durability: str = Field(min_length=1, max_length=1200)
    seasonal_fit: str = Field(min_length=1, max_length=800)


class MarketingOutfitSuggestions(BaseModel):
    bottoms: str = Field(min_length=1, max_length=1200)
    shoes_accessories: str = Field(min_length=1, max_length=1200)


class MarketingStyling(BaseModel):
    best_scenes: str = Field(min_length=1, max_length=200)
    style_keywords: str = Field(min_length=1, max_length=100)
    outfit_suggestions: MarketingOutfitSuggestions


class MarketingAgentOutput(BaseModel):
    product_name: str = Field(min_length=1, max_length=200)
    target_audience: str = Field(min_length=1, max_length=1200)
    core_selling_points: list[MarketingCoreSellingPoint] = Field(default_factory=list)
    basic_profile: MarketingBasicProfile
    craft_details: MarketingCraftDetails
    functionality: MarketingFunctionality
    styling: MarketingStyling
