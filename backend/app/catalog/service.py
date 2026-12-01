"""Catalog reads and writes. Every query filters on business_id itself; RLS is the second
safety net (ADR 0001). The caller owns the transaction and commits."""

import uuid
from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.catalog.constants import AVAILABLE, LOW, SOLD_OUT, availability
from app.catalog.csv_import import ParsedProduct
from app.catalog.normalize import slugify
from app.catalog.schemas import ProductIn, PublicProductOut, PublicVariantOut
from app.models import Product, ProductVariant

PRODUCT_NAME_CONSTRAINT = "uq_product_business_name"


class DuplicateProduct(Exception):
    """A Product with that name already exists in this Business."""


@dataclass
class ImportResult:
    created: int
    updated: int
    variants: int


@dataclass
class ProductWithVariants:
    product: Product
    variants: list[ProductVariant]


def _unique_slug(session: Session, business_id: uuid.UUID, name: str, exclude: uuid.UUID | None = None) -> str:
    base = slugify(name)
    query = select(Product.slug).where(Product.business_id == business_id, Product.slug.like(f"{base}%"))
    if exclude is not None:
        query = query.where(Product.id != exclude)
    taken = set(session.scalars(query))
    if base not in taken:
        return base
    suffix = 2
    while f"{base}-{suffix}" in taken:
        suffix += 1
    return f"{base}-{suffix}"


def _find_by_name(session: Session, business_id: uuid.UUID, name: str) -> Product | None:
    return session.scalar(
        select(Product).where(Product.business_id == business_id, func.lower(Product.name) == name.lower())
    )


def _replace_variants(
    session: Session, business_id: uuid.UUID, product_id: uuid.UUID, variants: list[tuple[str, str, int]]
) -> None:
    session.execute(
        delete(ProductVariant).where(
            ProductVariant.business_id == business_id, ProductVariant.product_id == product_id
        )
    )
    session.flush()
    session.add_all(
        ProductVariant(business_id=business_id, product_id=product_id, color=color, size=size, stock=stock)
        for color, size, stock in variants
    )
    session.flush()


def import_products(session: Session, business_id: uuid.UUID, products: list[ParsedProduct]) -> ImportResult:
    """Upsert by name. A listed Product gets its fields and ALL its Variants replaced by the
    file's; Products missing from the file are left alone."""
    created = updated = variant_count = 0
    for parsed in products:
        product = _find_by_name(session, business_id, parsed.name)
        if product is None:
            product = Product(
                business_id=business_id,
                name=parsed.name,
                slug=_unique_slug(session, business_id, parsed.name),
                category=parsed.category,
                gender=parsed.gender,
                price=parsed.price,
                description=parsed.description,
                image_url=parsed.image_url,
                is_active=True if parsed.is_active is None else parsed.is_active,
            )
            session.add(product)
            session.flush()
            created += 1
        else:
            product.category, product.gender, product.price = parsed.category, parsed.gender, parsed.price
            product.description = parsed.description or product.description
            product.image_url = parsed.image_url or product.image_url
            if parsed.is_active is not None:  # a file without the column must not re-activate
                product.is_active = parsed.is_active
            product.updated_at = func.now()
            updated += 1
        _replace_variants(session, business_id, product.id, parsed.variants)
        variant_count += len(parsed.variants)
    return ImportResult(created, updated, variant_count)


def create_product(session: Session, business_id: uuid.UUID, data: ProductIn) -> uuid.UUID:
    # The unique index is case-sensitive but import matches names ignoring case, so creating
    # "rok a" next to "Rok A" would make the next import ambiguous. Refuse it here.
    if _find_by_name(session, business_id, data.name) is not None:
        raise DuplicateProduct
    product = Product(
        business_id=business_id,
        name=data.name,
        slug=_unique_slug(session, business_id, data.name),
        category=data.category,
        gender=data.gender,
        price=data.price,
        description=data.description,
        image_url=data.image_url,
        is_active=data.is_active,
    )
    session.add(product)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == PRODUCT_NAME_CONSTRAINT:
            raise DuplicateProduct from None
        raise
    _replace_variants(session, business_id, product.id, [(v.color, v.size, v.stock) for v in data.variants])
    return product.id


def update_product(session: Session, business_id: uuid.UUID, product_id: uuid.UUID, data: ProductIn) -> bool:
    product = session.scalar(
        select(Product).where(Product.id == product_id, Product.business_id == business_id)
    )
    if product is None:
        return False
    other = _find_by_name(session, business_id, data.name)
    if other is not None and other.id != product.id:
        raise DuplicateProduct
    if data.name != product.name:  # the slug is a stable URL part: only a rename may change it
        product.name = data.name
        product.slug = _unique_slug(session, business_id, data.name, exclude=product.id)
    product.category, product.gender, product.price = data.category, data.gender, data.price
    product.description, product.image_url, product.is_active = data.description, data.image_url, data.is_active
    product.updated_at = func.now()
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == PRODUCT_NAME_CONSTRAINT:
            raise DuplicateProduct from None
        raise
    _replace_variants(session, business_id, product.id, [(v.color, v.size, v.stock) for v in data.variants])
    return True


def delete_product(session: Session, business_id: uuid.UUID, product_id: uuid.UUID) -> bool:
    product = session.scalar(
        select(Product).where(Product.id == product_id, Product.business_id == business_id)
    )
    if product is None:
        return False
    session.delete(product)  # variants go with it (ON DELETE CASCADE)
    session.flush()
    return True


def list_products(
    session: Session,
    business_id: uuid.UUID,
    *,
    only_active: bool = False,
    category: str | None = None,
    gender: str | None = None,
) -> list[ProductWithVariants]:
    query = select(Product).where(Product.business_id == business_id)
    if only_active:
        query = query.where(Product.is_active.is_(True))
    if category:
        query = query.where(Product.category == category)
    if gender:
        # "unisex" Products fit everyone, so a gender filter keeps them too.
        query = query.where(Product.gender.in_([gender, "unisex"]))
    products = list(session.scalars(query.order_by(func.lower(Product.name))))
    return _attach_variants(session, business_id, products)


def get_product(session: Session, business_id: uuid.UUID, product_id: uuid.UUID) -> ProductWithVariants | None:
    product = session.scalar(
        select(Product).where(Product.id == product_id, Product.business_id == business_id)
    )
    return _attach_variants(session, business_id, [product])[0] if product else None


def _attach_variants(session: Session, business_id: uuid.UUID, products: list[Product]) -> list[ProductWithVariants]:
    if not products:
        return []
    rows = session.scalars(
        select(ProductVariant)
        .where(ProductVariant.business_id == business_id, ProductVariant.product_id.in_([p.id for p in products]))
        .order_by(ProductVariant.color, ProductVariant.size)
    )
    grouped: dict[uuid.UUID, list[ProductVariant]] = {p.id: [] for p in products}
    for variant in rows:
        grouped[variant.product_id].append(variant)
    return [ProductWithVariants(p, grouped[p.id]) for p in products]


def to_public(item: ProductWithVariants) -> PublicProductOut:
    """Visitor-safe view: labels instead of stock numbers."""
    product, variants = item.product, item.variants
    labels = [availability(v.stock) for v in variants]
    overall = AVAILABLE if AVAILABLE in labels else LOW if LOW in labels else SOLD_OUT
    return PublicProductOut(
        name=product.name,
        slug=product.slug,
        category=product.category,
        gender=product.gender,
        price=product.price,
        description=product.description,
        image_url=product.image_url,
        colors=sorted({v.color for v in variants}),
        sizes=sorted({v.size for v in variants}),
        availability=overall,
        variants=[PublicVariantOut(color=v.color, size=v.size, availability=a) for v, a in zip(variants, labels)],
    )
