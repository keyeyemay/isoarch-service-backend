from datetime import datetime
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator


# Только печатные символы ASCII: модель SigLIP в transformers.js понимает лишь английский текст.
ENGLISH_TEXT = r"^[ -~]+$"


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: str | None
    email: str | None


class ServiceDraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str | None
    description_en: str | None = Field(default=None, description="Краткое описание на английском (50–100 символов) для поиска по картинке")
    delta_n15: float | None
    delta_c13: float | None
    image_file: str | None
    video_file: str | None
    image_url: str
    video_url: str


class ServiceResponse(ServiceDraftResponse):
    status: Literal["published"]
    created_at: datetime
    creator_id: int
    moderator_id: int | None
    formed_at: datetime | None
    completed_at: datetime | None
    is_creator: Literal[0, 1]
    is_liked: Literal[0, 1]
    likes_count: int


class ServicePageResponse(BaseModel):
    total: int = Field(description="Всего записей, подходящих под фильтры")
    page: int = Field(description="Номер страницы, начиная с 1")
    limit: int = Field(description="Размер страницы")
    data: list[ServiceResponse]


class ClipCandidatesResponse(BaseModel):
    total: int = Field(description="Число опубликованных услуг с английским описанием под фильтрами")
    data: list[ServiceResponse]


class RandomFeedResponse(BaseModel):
    batch: int = Field(description="Номер набора из 100 карточек в этой сессии, начиная с 1")
    ordinal: int = Field(description="Порядковый номер карточки в наборе, 1..size")
    size: int = Field(description="Размер набора (100 или меньше, если услуг меньше)")
    item: ServiceResponse


class PublishRequest(InputModel):
    title: str | None = Field(default=None, min_length=1, max_length=255, description="Название; если не задано, сохраняется прежнее")
    description: str = Field(min_length=1, max_length=10000, description="Описание рациона и результатов исследования")
    delta_n15: float = Field(description="Значение δ¹⁵N, ‰")
    delta_c13: float = Field(description="Значение δ¹³C, ‰")
    description_en: str | None = Field(default=None, min_length=50, max_length=100, pattern=ENGLISH_TEXT,
                                       description="Краткое описание на английском, 50–100 символов ASCII; если не задано, сохраняется прежнее")


class LikeRequest(InputModel):
    like: Annotated[StrictInt, Field(ge=0, le=1)]


class UserLogin(InputModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=255)

    @field_validator("username")
    @classmethod
    def clean_username(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Username must not be blank")
        return value


class UserRegister(UserLogin):
    full_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, min_length=3, max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class LikeResponse(BaseModel):
    like: Literal[0, 1]
    likes_count: int
