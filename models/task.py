from __future__ import annotations

from enum import Enum
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from models.stage2 import AspectRatio, Stage2Flow
from models.marketing import MarketingAgentOutput


class TaskStatus(str, Enum):
    ANALYZING = "analyzing"
    PLANNING = "planning"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class ImageGroupExecution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group: int = Field(ge=1)
    flow: Stage2Flow | None = None
    drawing_prompt: str = Field(min_length=1, max_length=20000)
    image_url: Optional[str] = None
    status: str = Field(pattern="^(pending|success|failed)$")
    attempt: int = Field(default=0, ge=0)
    error_message: Optional[str] = Field(default=None, max_length=2000)
    aspect_ratio: AspectRatio | None = None
    model_url: Optional[str] = None
    output_format: Literal["png", "jpg", "jpeg"] | None = None
    resolution: Literal["1k", "2k", "4k"] | None = None


class TaskExecution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=200)
    status: TaskStatus
    groups: List[ImageGroupExecution] = Field(default_factory=list)


class GenerateAPlusTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_url: HttpUrl
    selling_points_raw: str = Field(min_length=1, max_length=2000)
    brand_color: str | None = Field(default=None, max_length=32)
    count: int = Field(default=4, ge=1, le=12)
    aspect_ratio: AspectRatio = Field(default="3:4")
    model_url: HttpUrl | None = None
    output_format: Literal["png", "jpg", "jpeg"] = Field(default="png")
    resolution: Literal["1k", "2k", "4k"] = Field(default="1k")
    max_concurrency: int | None = Field(default=None, ge=1, le=8)

    @field_validator("output_format", mode="before")
    @classmethod
    def _normalize_output_format(cls, v: object) -> object:
        if isinstance(v, str) and v.strip().lower() == "jpeg":
            return "jpg"
        return v


class APlusImageAgentGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_url: HttpUrl
    marketing_analysis: Any = Field(min_length=1, max_length=200000)
    aspect_ratio: AspectRatio = Field(default="3:4")
    count: int = Field(default=4, ge=1, le=12)
    brand_color: str | None = Field(default=None, max_length=32)
    model_url: HttpUrl | None = None
    output_format: Literal["png", "jpg", "jpeg"] = Field(default="jpg")
    resolution: Literal["1k", "2k", "4k"] = Field(default="1k")
    max_concurrency: int | None = Field(default=None, ge=1, le=8)

    @field_validator("output_format", mode="before")
    @classmethod
    def _normalize_output_format(cls, v: object) -> object:
        if isinstance(v, str) and v.strip().lower() == "jpeg":
            return "jpg"
        return v

    @field_validator("brand_color", mode="before")
    @classmethod
    def _normalize_brand_color(cls, v: object) -> object:
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v


class SecondaryImageAgentGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_url: HttpUrl
    marketing_analysis: Any = Field(min_length=1, max_length=200000)
    aspect_ratio: AspectRatio = Field(default="3:4")
    count: int = Field(default=4, ge=1, le=12)
    brand_color: str | None = Field(default=None, max_length=32)
    model_url: HttpUrl | None = None
    output_format: Literal["png", "jpg", "jpeg"] = Field(default="jpg")
    resolution: Literal["1k", "2k", "4k"] = Field(default="1k")
    max_concurrency: int | None = Field(default=None, ge=1, le=8)

    @field_validator("output_format", mode="before")
    @classmethod
    def _normalize_output_format(cls, v: object) -> object:
        if isinstance(v, str) and v.strip().lower() == "jpeg":
            return "jpg"
        return v

    @field_validator("brand_color", mode="before")
    @classmethod
    def _normalize_brand_color(cls, v: object) -> object:
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v


class ImageResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group: int = Field(ge=1)
    prompt: str = Field(min_length=1, max_length=20000)
    image_url: str
    aspect_ratio: AspectRatio
    output_format: Literal["png", "jpg", "jpeg"]
    resolution: Literal["1k", "2k", "4k"]


class APlusImageAgentGenerateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=200)
    status: TaskStatus
    marketing_analysis: Any
    visual_plan: Any
    generated_images: List[ImageResult] = Field(default_factory=list)


class SecondaryImageAgentGenerateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=200)
    status: TaskStatus
    marketing_analysis: Any
    visual_plan: Any
    generated_images: List[ImageResult] = Field(default_factory=list)


class GenerateOnlyTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompts: List[str] | None = None
    plans: List["GenerateOnlyPlan"] | None = None
    image_url: HttpUrl
    aspect_ratio: AspectRatio = Field(default="3:4")
    model_url: HttpUrl | None = None
    output_format: Literal["png", "jpg", "jpeg"] = Field(default="png")
    resolution: Literal["1k", "2k", "4k"] = Field(default="1k")
    max_concurrency: int | None = Field(default=None, ge=1, le=8)

    @model_validator(mode="after")
    def _validate_payloads(self) -> "GenerateOnlyTaskRequest":
        if not self.prompts and not self.plans:
            raise ValueError("prompts 或 plans 至少提供一个")
        return self

    @field_validator("output_format", mode="before")
    @classmethod
    def _normalize_output_format(cls, v: object) -> object:
        if isinstance(v, str) and v.strip().lower() == "jpeg":
            return "jpg"
        return v


class GenerateOnlyPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flow: Stage2Flow
    prompts: List[str] = Field(min_length=1, max_length=50)
    aspect_ratio: AspectRatio = Field(default="3:4")
    model_url: HttpUrl | None = None
    output_format: Literal["png", "jpg", "jpeg"] = Field(default="png")
    resolution: Literal["1k", "2k", "4k"] = Field(default="1k")

    @field_validator("output_format", mode="before")
    @classmethod
    def _normalize_output_format(cls, v: object) -> object:
        if isinstance(v, str) and v.strip().lower() == "jpeg":
            return "jpg"
        return v


class MarketingClothingAnalysisResponse(BaseModel):
    """营销分析响应模型"""
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=200)
    status: TaskStatus
    marketing_analysis: MarketingAgentOutput
