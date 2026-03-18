from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl, ConfigDict, field_validator, model_validator


AspectRatio = Literal["auto", "1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]
Stage2Flow = Literal["a_plus_image_agent", "secondary_image_agent"]


class Stage2BaseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_url: HttpUrl
    aspect_ratio: AspectRatio
    marketing_analysis: Any = Field(min_length=1, max_length=200000)
    count: int = Field(default=1, ge=1, le=12)
    model_url: HttpUrl | None = None
    refer_url: HttpUrl | None = None
    brand_color: str | None = Field(default=None, max_length=32)

    @field_validator("brand_color", mode="before")
    @classmethod
    def _default_brand_color(cls, v: object) -> object:
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v


class APlusImageAgentRequest(Stage2BaseInput):
    pass


class SecondaryImageAgentRequest(Stage2BaseInput):
    pass


class VisualPlanGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group: int = Field(ge=1)
    theme: str = Field(min_length=1, max_length=200)
    layout_type: str = Field(min_length=1, max_length=400)
    drawing_prompt: str = Field(min_length=1, max_length=20000)


class VisualPlanOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(min_length=1, max_length=200)
    count: int = Field(ge=1, le=50)
    brand_color: str | None = Field(default=None, max_length=32)
    groups: list[VisualPlanGroup] = Field(default_factory=list)

    @field_validator("brand_color", mode="before")
    @classmethod
    def _default_brand_color(cls, v: object) -> object:
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v


class SecondaryVisualPlanOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(min_length=1, max_length=200)
    count: int = Field(ge=1, le=4)
    groups: list[VisualPlanGroup] = Field(default_factory=list)


class Stage2RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flows: list[Stage2Flow] = Field(min_length=1)
    payload: Stage2BaseInput | None = None
    payload_by_flow: dict[Stage2Flow, Stage2BaseInput] | None = None

    @model_validator(mode="after")
    def _validate_payloads(self) -> "Stage2RunRequest":
        if self.payload is None and not self.payload_by_flow:
            raise ValueError("payload 或 payload_by_flow 至少提供一个")
        return self


class Stage2RunError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: str
    message: str


class Stage2RunResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    results: dict[str, VisualPlanOutput | Stage2RunError]
