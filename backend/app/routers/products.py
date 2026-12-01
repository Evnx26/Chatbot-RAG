import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.catalog import service
from app.catalog.csv_import import TEMPLATE, parse_catalog_csv
from app.catalog.schemas import ImportResultOut, ProductIn, ProductOut, VariantOut
from app.deps import get_auth_context, get_business_db, get_current_admin
from app.security import AuthContext

MAX_IMPORT_BYTES = 2 * 1024 * 1024

# Every endpoint here depends on get_current_admin, so anonymous callers are rejected.
router = APIRouter(prefix="/products", tags=["products"], dependencies=[Depends(get_current_admin)])

Auth = Annotated[AuthContext, Depends(get_auth_context)]
Db = Annotated[Session, Depends(get_business_db)]


def _out(item: service.ProductWithVariants) -> ProductOut:
    p = item.product
    return ProductOut(
        id=p.id,
        name=p.name,
        slug=p.slug,
        category=p.category,
        gender=p.gender,
        price=p.price,
        description=p.description,
        image_url=p.image_url,
        is_active=p.is_active,
        created_at=p.created_at,
        updated_at=p.updated_at,
        variants=[VariantOut.model_validate(v) for v in item.variants],
    )


@router.get("", response_model=list[ProductOut])
def list_products(auth: Auth, session: Db) -> list[ProductOut]:
    return [_out(item) for item in service.list_products(session, auth.business_id)]


# Static paths come before "/{product_id}" so "import" is never read as an id.
@router.get("/import-template")
def import_template() -> Response:
    return Response(
        TEMPLATE,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="template-produk.csv"'},
    )


@router.post("/import", response_model=ImportResultOut)
def import_products(file: Annotated[UploadFile, File()], auth: Auth, session: Db) -> ImportResultOut:
    data = file.file.read(MAX_IMPORT_BYTES + 1)
    if len(data) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"File terlalu besar (maksimal {MAX_IMPORT_BYTES // (1024 * 1024)} MB)",
        )
    parsed = parse_catalog_csv(data)
    if parsed.errors:
        # All or nothing: the file has to be fixed as a whole, and every problem is listed.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": f"{len(parsed.errors)} masalah ditemukan. Tidak ada yang diimpor.",
                "errors": [{"row": e.row, "message": e.message} for e in parsed.errors],
            },
        )
    result = service.import_products(session, auth.business_id, parsed.products)
    session.commit()
    return ImportResultOut(created=result.created, updated=result.updated, variants=result.variants)


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(body: ProductIn, auth: Auth, session: Db) -> ProductOut:
    try:
        product_id = service.create_product(session, auth.business_id, body)
    except service.DuplicateProduct:
        raise HTTPException(status.HTTP_409_CONFLICT, "Product dengan nama itu sudah ada") from None
    # Read back BEFORE committing: a commit ends the transaction and with it the Business
    # context, after which RLS would hide the row we just wrote.
    item = service.get_product(session, auth.business_id, product_id)
    session.commit()
    return _out(item)


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: uuid.UUID, auth: Auth, session: Db) -> ProductOut:
    item = service.get_product(session, auth.business_id, product_id)
    if item is None:
        # A Product of another Business looks identical to a nonexistent one.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product tidak ditemukan")
    return _out(item)


@router.put("/{product_id}", response_model=ProductOut)
def update_product(product_id: uuid.UUID, body: ProductIn, auth: Auth, session: Db) -> ProductOut:
    try:
        found = service.update_product(session, auth.business_id, product_id, body)
    except service.DuplicateProduct:
        raise HTTPException(status.HTTP_409_CONFLICT, "Product dengan nama itu sudah ada") from None
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product tidak ditemukan")
    item = service.get_product(session, auth.business_id, product_id)  # before commit, see create_product
    session.commit()
    return _out(item)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: uuid.UUID, auth: Auth, session: Db) -> None:
    if not service.delete_product(session, auth.business_id, product_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product tidak ditemukan")
    session.commit()
