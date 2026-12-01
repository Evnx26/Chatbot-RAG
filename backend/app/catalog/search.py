"""Catalog search for the chatbot's tool. Results are authoritative and arrive as finished text:
prices are formatted here ("Rp149.000") and stock is a label, so the model never formats or
invents a number. Every query filters on business_id itself (ADR 0001)."""

import difflib
import re
import uuid
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.catalog.constants import availability
from app.catalog.normalize import format_rupiah, normalize_color, normalize_size
from app.models import Product, ProductVariant

MAX_PRODUCTS = 8
_STOPWORDS = {"yang", "dan", "atau", "ada", "apa", "dengan", "untuk", "the", "and", "any", "have", "you"}

# Visitors write English, slang and typos; the database holds one canonical spelling.
_COLOR_SYNONYMS = {
    "black": "hitam", "hitem": "hitam", "white": "putih", "red": "merah", "blue": "biru",
    "green": "hijau", "grey": "abu-abu", "gray": "abu-abu", "abu": "abu-abu", "brown": "cokelat",
    "coklat": "cokelat", "cream": "krem", "pink": "merah muda", "yellow": "kuning",
}
_SIZE_SYNONYMS = {
    "SMALL": "S", "MEDIUM": "M", "LARGE": "L", "EXTRA LARGE": "XL",
    "ALLSIZE": "ALL SIZE", "ALL-SIZE": "ALL SIZE", "ONE SIZE": "ALL SIZE", "FREE SIZE": "ALL SIZE",
}


class SearchCatalogArgs(BaseModel):
    """Arguments of the search_catalog tool. Every field is optional; at least one is needed."""

    # The real model sends `size: 32` as a NUMBER for trouser sizes. Without this the call
    # failed validation and the question silently fell back to the Knowledge path.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    category: Literal["baju", "celana", "rok", "aksesoris"] | None = Field(
        default=None, description="Jenis Product."
    )
    gender: Literal["pria", "wanita", "unisex"] | None = Field(default=None, description="Untuk siapa.")
    color: str | None = Field(default=None, description="Warna, persis seperti di daftar warna yang tersedia.")
    size: str | None = Field(default=None, description="Ukuran, persis seperti di daftar ukuran yang tersedia.")
    keyword: str | None = Field(
        default=None, description="Nama atau jenis Product, misalnya 'kaos', 'kemeja', 'plisket', 'tas'."
    )
    min_price: int | None = Field(default=None, ge=0, description="Harga minimum dalam rupiah.")
    max_price: int | None = Field(default=None, ge=0, description="Harga maksimum dalam rupiah.")


@dataclass
class Vocabulary:
    colors: list[str] = field(default_factory=list)
    sizes: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.categories


@dataclass
class VariantHit:
    color: str
    size: str
    availability: str


@dataclass
class ProductHit:
    name: str
    slug: str
    category: str
    gender: str
    price: int
    description: str
    matched: list[VariantHit]  # satisfy the color/size filter (all of them when there is none)
    all_variants: list[VariantHit]


@dataclass
class CatalogResult:
    filters: dict[str, str]
    products: list[ProductHit]
    identity_matches: int  # Products matching category/gender/keyword, ignoring price/color/size
    total_matches: int

    @property
    def product_not_found(self) -> bool:
        """No Product of that kind exists at all: a demand signal for the Admin."""
        return self.identity_matches == 0


def catalog_vocabulary(session: Session, business_id: uuid.UUID) -> Vocabulary:
    """What this Business actually sells, so the tool description can use the real spellings."""
    # Outer join: a Product without Variants still counts as something the Business sells.
    rows = session.execute(
        select(Product.category, ProductVariant.color, ProductVariant.size)
        .join(
            ProductVariant,
            (ProductVariant.product_id == Product.id) & (ProductVariant.business_id == Product.business_id),
            isouter=True,
        )
        .where(Product.business_id == business_id, Product.is_active.is_(True))
    ).all()
    return Vocabulary(
        colors=sorted({r.color for r in rows if r.color}),
        sizes=sorted({r.size for r in rows if r.size}),
        categories=sorted({r.category for r in rows}),
    )


def _closest_color(color: str, known: list[str]) -> str:
    """Fix a typo in a color name ("hitaam"), never turn one color into another.

    A whole-string similarity cutoff maps "biru muda" onto "biru tua" and tells the Visitor a
    color is sold when it is not. So the words are compared one by one: the same number of
    words, and each word identical or a near miss of a word long enough to have typos.
    """
    if color in known:
        return color
    words = color.split()
    for candidate in known:
        theirs = candidate.split()
        if len(theirs) != len(words):
            continue
        if all(
            mine == other or (len(other) >= 4 and difflib.SequenceMatcher(None, mine, other).ratio() >= 0.8)
            for mine, other in zip(words, theirs, strict=True)
        ):
            return candidate
    return color  # unknown: left as is, so the answer is "no such color"


def normalize_args(args: SearchCatalogArgs, vocabulary: Vocabulary) -> SearchCatalogArgs:
    """Map what the model passed on to what the database holds."""
    data = args.model_copy()
    if data.color:
        color = _COLOR_SYNONYMS.get(normalize_color(data.color), normalize_color(data.color))
        data.color = _closest_color(color, vocabulary.colors)
    if data.size:
        size = normalize_size(data.size)
        data.size = _SIZE_SYNONYMS.get(size, size)
    if data.keyword:
        data.keyword = data.keyword.strip() or None
    return data


def has_usable_filter(args: SearchCatalogArgs) -> bool:
    """A call with nothing to filter on would dump the whole catalog into the prompt."""
    return bool(
        args.category
        or args.gender
        or args.color
        or args.size
        or _keyword_tokens(args.keyword)  # "  ", "%" and "apa" leave no usable token
        or args.min_price is not None
        or args.max_price is not None
    )


def _like_pattern(token: str) -> str:
    escaped = token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _keyword_tokens(keyword: str | None) -> list[str]:
    return [t for t in re.findall(r"[\w-]+", (keyword or "").lower()) if len(t) >= 3 and t not in _STOPWORDS]


def _color_matches(variant_color: str, wanted: str) -> bool:
    # "merah" also matches "merah muda": a Visitor asking for red should see the pinks too.
    return variant_color == wanted or variant_color.startswith(wanted + " ")


def search_catalog(session: Session, business_id: uuid.UUID, args: SearchCatalogArgs) -> CatalogResult:
    if not has_usable_filter(args):
        # Defensive: the caller gates on this too. Returning the whole catalog is never right.
        return CatalogResult({}, [], identity_matches=0, total_matches=0)
    identity = select(Product).where(Product.business_id == business_id, Product.is_active.is_(True))
    if args.category:
        identity = identity.where(Product.category == args.category)
    if args.gender:
        identity = identity.where(Product.gender.in_([args.gender, "unisex"]))  # unisex fits everyone
    for token in _keyword_tokens(args.keyword):
        pattern = _like_pattern(token)
        identity = identity.where(
            or_(Product.name.ilike(pattern, escape="\\"), Product.description.ilike(pattern, escape="\\"))
        )
    candidates = list(session.scalars(identity.order_by(func.lower(Product.name))))

    priced = [
        p for p in candidates
        if (args.min_price is None or p.price >= args.min_price) and (args.max_price is None or p.price <= args.max_price)
    ]
    variants = {p.id: [] for p in priced}
    if priced:
        for variant in session.scalars(
            select(ProductVariant)
            .where(ProductVariant.business_id == business_id, ProductVariant.product_id.in_(list(variants)))
            .order_by(ProductVariant.color, ProductVariant.size)
        ):
            variants[variant.product_id].append(variant)

    hits = []
    for product in priced:
        every = variants[product.id]
        matched = [
            v for v in every
            if (not args.color or _color_matches(v.color, args.color)) and (not args.size or v.size == args.size)
        ]
        hits.append(
            ProductHit(
                name=product.name,
                slug=product.slug,
                category=product.category,
                gender=product.gender,
                price=product.price,
                description=product.description,
                matched=[VariantHit(v.color, v.size, availability(v.stock)) for v in matched],
                all_variants=[VariantHit(v.color, v.size, availability(v.stock)) for v in every],
            )
        )
    identity_given = bool(args.category or args.gender or _keyword_tokens(args.keyword))
    if not identity_given and (args.color or args.size):
        # "Which ones come in red?" lists only Products that do. When the Visitor named a kind of
        # Product, all of them are kept so a missing color or size can be explained.
        hits = [h for h in hits if h.matched]
    # Products that actually have a matching Variant come first.
    hits.sort(key=lambda h: (not h.matched, h.name.lower()))
    filters = {
        k: str(v)
        for k, v in (
            ("kategori", args.category), ("gender", args.gender), ("warna", args.color), ("ukuran", args.size),
            ("kata kunci", args.keyword), ("harga minimum", args.min_price), ("harga maksimum", args.max_price),
        )
        if v not in (None, "")
    }
    return CatalogResult(filters, hits[:MAX_PRODUCTS], identity_matches=len(candidates), total_matches=len(hits))


def _variants_text(variants: list[VariantHit]) -> str:
    return "; ".join(f"{v.color} {v.size}: {v.availability}" for v in variants) or "(tidak ada)"


def format_for_prompt(result: CatalogResult) -> str:
    """Finished text for the answer prompt. The model quotes it; it does not compute from it."""
    header = "Filter pencarian: " + (", ".join(f"{k}={v}" for k, v in result.filters.items()) or "tidak ada")
    if not result.products:
        if result.product_not_found:
            return header + "\nHasil: tidak ada Product jenis itu di katalog."
        return header + "\nHasil: tidak ada Product yang cocok dengan filter warna, ukuran, atau harga tersebut."
    lines = [header, f"Jumlah Product yang cocok: {result.total_matches} (ditampilkan {len(result.products)})."]
    for number, hit in enumerate(result.products, start=1):
        lines.append(f"{number}. {hit.name} ({hit.category}, {hit.gender}) {format_rupiah(hit.price)}")
        if hit.description:
            lines.append(f"   Deskripsi: {hit.description}")
        if result.filters.keys() & {"warna", "ukuran"}:
            if hit.matched:
                lines.append(f"   Sesuai warna/ukuran yang diminta: {_variants_text(hit.matched)}")
            else:
                lines.append("   Tidak ada Variant yang sesuai warna/ukuran yang diminta.")
        lines.append(f"   Semua Variant: {_variants_text(hit.all_variants)}")
    return "\n".join(lines)
