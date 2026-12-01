import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.catalog.constants import (
    MAX_COLOR,
    MAX_DESCRIPTION,
    MAX_IMAGE_URL,
    MAX_NAME,
    MAX_PRICE,
    MAX_SIZE,
    MAX_STOCK,
    MAX_VARIANTS,
)
from app.catalog.normalize import normalize_color, normalize_size

# Mirrors app.catalog.constants and the CHECK constraints (tests/test_catalog_schemas.py
# fails if they drift apart).
Category = Literal["baju", "celana", "rok", "aksesoris"]
Gender = Literal["pria", "wanita", "unisex"]


def validate_image_url(value: str | None) -> str | None:
    """Only http(s) links or a site-relative path: an image URL ends up in an <img src>."""
    if value is None or not value.strip():
        return None
    value = value.strip()
    if value.startswith(("http://", "https://")) or (value.startswith("/") and not value.startswith("//")):
        return value
    raise ValueError("gambar harus berupa tautan http(s) atau alamat yang diawali /")


class VariantIn(BaseModel):
    color: str = Field(min_length=1, max_length=MAX_COLOR)
    size: str = Field(min_length=1, max_length=MAX_SIZE)
    stock: int = Field(ge=0, le=MAX_STOCK)

    @field_validator("color")
    @classmethod
    def _canonical_color(cls, value: str) -> str:
        value = normalize_color(value)
        if not value:
            raise ValueError("warna tidak boleh kosong")
        return value

    @field_validator("size")
    @classmethod
    def _canonical_size(cls, value: str) -> str:
        value = normalize_size(value)
        if not value:
            raise ValueError("ukuran tidak boleh kosong")
        return value


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME)
    category: Category
    gender: Gender
    price: int = Field(ge=0, le=MAX_PRICE, description="Whole rupiah")
    description: str = Field(default="", max_length=MAX_DESCRIPTION)
    image_url: str | None = Field(default=None, max_length=MAX_IMAGE_URL)
    is_active: bool = True
    variants: list[VariantIn] = Field(default_factory=list, max_length=MAX_VARIANTS)

    @field_validator("name")
    @classmethod
    def _stripped_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("nama tidak boleh kosong")
        return value

    @field_validator("image_url")
    @classmethod
    def _safe_image_url(cls, value: str | None) -> str | None:
        return validate_image_url(value)

    @model_validator(mode="after")
    def _no_duplicate_variants(self) -> "ProductIn":
        seen = set()
        for variant in self.variants:
            key = (variant.color, variant.size)
            if key in seen:
                raise ValueError(f"Variant {variant.color}/{variant.size} muncul dua kali")
            seen.add(key)
        return self


class VariantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    color: str
    size: str
    stock: int


class ProductOut(BaseModel):
    """What the Admin sees, including exact stock."""

    id: uuid.UUID
    name: str
    slug: str
    category: str
    gender: str
    price: int
    description: str
    image_url: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    variants: list[VariantOut]


class ImportResultOut(BaseModel):
    created: int
    updated: int
    variants: int


class PublicVariantOut(BaseModel):
    color: str
    size: str
    availability: str  # tersedia / tinggal sedikit / habis. Never a number.


class PublicProductOut(BaseModel):
    """What a Visitor may see. There is deliberately no stock field here, only labels."""

    name: str
    slug: str
    category: str
    gender: str
    price: int
    description: str
    image_url: str | None
    colors: list[str]
    sizes: list[str]
    availability: str
    variants: list[PublicVariantOut]


class PublicBusinessOut(BaseModel):
    name: str
    slug: str
