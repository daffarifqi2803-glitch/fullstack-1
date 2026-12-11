import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator

TAG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,28}[a-z0-9]$|^[a-z0-9]{2}$")


def normalize_and_validate_tags(raw_tags: list[str]) -> list[str]:
    if not raw_tags:
        raise ValueError("At least 1 tag is required.")
    if len(raw_tags) > 8:
        raise ValueError("At most 8 tags are allowed.")

    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in raw_tags:
        tag = raw.strip().lower()
        if not tag:
            continue
        if len(tag) < 2 or len(tag) > 30:
            raise ValueError(f"Tag '{tag}' must be between 2 and 30 characters.")
        if not TAG_PATTERN.match(tag):
            raise ValueError(
                f"Tag '{tag}' may only contain lowercase letters, numbers, and hyphens (no leading/trailing hyphen)."
            )
        if tag not in seen:
            seen.add(tag)
            cleaned.append(tag)

    if not cleaned:
        raise ValueError("At least 1 valid non-empty tag is required.")
    return cleaned


class ArticleCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    summary: str = Field(..., min_length=10, max_length=300)
    content: str = Field(..., min_length=20, max_length=10000)
    tags: list[str] = Field(..., min_length=1, max_length=8)
    status: Literal["draft", "published"] = "published"
    author_name: str = Field(..., min_length=2, max_length=60)

    @field_validator("title", "summary", "content", "author_name", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        return normalize_and_validate_tags(value)


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    summary: str | None = Field(default=None, min_length=10, max_length=300)
    content: str | None = Field(default=None, min_length=20, max_length=10000)
    tags: list[str] | None = Field(default=None, min_length=1, max_length=8)
    status: Literal["draft", "published"] | None = None
    author_name: str | None = Field(default=None, min_length=2, max_length=60)

    @field_validator("title", "summary", "content", "author_name", mode="before")
    @classmethod
    def strip_optional_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("tags")
    @classmethod
    def validate_optional_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return normalize_and_validate_tags(value)


class ArticleOut(BaseModel):
    id: int
    title: str
    summary: str
    content: str
    tags: list[str]
    status: Literal["draft", "published"]
    author_name: str
    created_at: str
    updated_at: str


class TagOut(BaseModel):
    name: str
    count: int


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=1, max_length=200)
