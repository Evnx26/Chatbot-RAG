"""Parse a catalog CSV into validated Products. Pure: no database, no network.

Real exports are messy: Excel with an Indonesian locale saves with ';' (the comma is the
decimal separator there), Notepad saves Windows-1252, prices come as 'Rp149.000'. The whole
file is validated first and every problem is reported with its row number, so an Admin can
fix the file in one pass instead of discovering errors one upload at a time.
"""

import csv
import io
import re
from dataclasses import dataclass, field

from app.catalog.constants import (
    CATEGORIES,
    GENDERS,
    MAX_COLOR,
    MAX_DESCRIPTION,
    MAX_IMAGE_URL,
    MAX_NAME,
    MAX_PRICE,
    MAX_SIZE,
    MAX_STOCK,
    MAX_VARIANTS,
)
from app.catalog.normalize import PriceError, format_rupiah, normalize_color, normalize_size, parse_price
from app.catalog.schemas import validate_image_url
from app.knowledge.extract import UnreadableFile, decode_text

MAX_ROWS = 2000

# Canonical column -> accepted header spellings (Indonesian first: that is who fills it in).
_ALIASES = {
    "name": {"nama", "name", "nama_produk", "produk", "product"},
    "category": {"kategori", "category"},
    "gender": {"gender", "jenis_kelamin", "untuk"},
    "price": {"harga", "price"},
    "description": {"deskripsi", "description", "keterangan"},
    "image_url": {"gambar", "image", "image_url", "foto"},
    "color": {"warna", "color", "colour"},
    "size": {"ukuran", "size"},
    "stock": {"stok", "stock"},
    "active": {"aktif", "active"},
}
_REQUIRED = ("name", "category", "gender", "price", "color", "size", "stock")
# What an error message calls each column: the header an Indonesian Admin actually typed.
_DISPLAY = {
    "name": "nama", "category": "kategori", "gender": "gender", "price": "harga",
    "color": "warna", "size": "ukuran", "stock": "stok",
}
_TRUE = {"ya", "yes", "true", "1", "aktif", "y"}
_FALSE = {"tidak", "no", "false", "0", "nonaktif", "n"}

TEMPLATE = (
    "nama,kategori,gender,harga,deskripsi,gambar,warna,ukuran,stok\n"
    "Rok Plisket,rok,wanita,Rp149.000,Rok plisket bahan katun,,hitam,M,5\n"
    "Rok Plisket,rok,wanita,Rp149.000,Rok plisket bahan katun,,hitam,L,0\n"
    "Kaos Polos,baju,pria,89000,Kaos katun combed,,putih,L,12\n"
)


@dataclass
class RowError:
    row: int  # 1 = the header, data starts at 2: the numbers a spreadsheet shows
    message: str


@dataclass
class ParsedProduct:
    name: str
    category: str
    gender: str
    price: int
    description: str = ""
    image_url: str | None = None
    is_active: bool | None = None  # None: the file says nothing, so a stored value is kept
    variants: list[tuple[str, str, int]] = field(default_factory=list)  # (color, size, stock)


@dataclass
class ParsedCatalog:
    products: list[ParsedProduct]
    errors: list[RowError]


def _detect_delimiter(text: str) -> str:
    header = next((line for line in text.splitlines() if line.strip()), "")
    counts = {d: header.count(d) for d in (",", ";", "\t")}
    best = max(counts, key=counts.get)
    return best if counts[best] else ","


def _canonical_header(raw: str) -> str | None:
    key = re.sub(r"[\s-]+", "_", raw.strip().lower().lstrip("﻿"))
    for canonical, spellings in _ALIASES.items():
        if key in spellings:
            return canonical
    return None


def parse_catalog_csv(data: bytes) -> ParsedCatalog:
    try:
        text = decode_text(data)
    except UnreadableFile:
        return ParsedCatalog([], [RowError(1, "File tidak bisa dibaca sebagai teks (encoding tidak dikenal)")])
    if not text.strip():
        return ParsedCatalog([], [RowError(1, "File kosong")])

    reader = csv.reader(io.StringIO(text), delimiter=_detect_delimiter(text))
    rows = [(number, row) for number, row in enumerate(reader, start=1) if any(c.strip() for c in row)]
    if not rows:
        return ParsedCatalog([], [RowError(1, "File kosong")])

    header_number, header = rows[0]
    columns: dict[str, int] = {}
    for index, raw in enumerate(header):
        canonical = _canonical_header(raw)
        if canonical and canonical not in columns:
            columns[canonical] = index
    missing = [c for c in _REQUIRED if c not in columns]
    if missing:
        names = ", ".join(_DISPLAY[c] for c in missing)
        return ParsedCatalog([], [RowError(header_number, "Kolom wajib tidak ada: " + names)])
    data_rows = rows[1:]
    if not data_rows:
        return ParsedCatalog([], [RowError(header_number, "File hanya berisi judul kolom, tanpa baris data")])
    if len(data_rows) > MAX_ROWS:
        return ParsedCatalog([], [RowError(header_number, f"Terlalu banyak baris (maksimal {MAX_ROWS})")])

    def cell(row: list[str], column: str) -> str:
        index = columns.get(column)
        return row[index].strip() if index is not None and index < len(row) else ""

    errors: list[RowError] = []
    products: dict[str, ParsedProduct] = {}
    first_row: dict[str, int] = {}
    seen_variants: dict[tuple[str, str, str], int] = {}

    for number, row in data_rows:
        row_errors: list[str] = []
        name = cell(row, "name")
        if not name:
            row_errors.append("nama Product kosong")
        elif len(name) > MAX_NAME:
            row_errors.append(f"nama Product terlalu panjang (maksimal {MAX_NAME} karakter)")
        category = cell(row, "category").lower()
        if category not in CATEGORIES:
            row_errors.append(f"kategori '{cell(row, 'category')}' tidak dikenal (pilih: {', '.join(CATEGORIES)})")
        gender = cell(row, "gender").lower()
        if gender not in GENDERS:
            row_errors.append(f"gender '{cell(row, 'gender')}' tidak dikenal (pilih: {', '.join(GENDERS)})")
        price = 0
        try:
            if len(cell(row, "price")) > 30:  # int() of a huge digit string is slow or raises
                raise PriceError(f"harga terlalu besar (maksimal {format_rupiah(MAX_PRICE)})")
            price = parse_price(cell(row, "price"))
        except PriceError as exc:
            row_errors.append(str(exc))
        else:
            if price > MAX_PRICE:
                row_errors.append(f"harga terlalu besar (maksimal {format_rupiah(MAX_PRICE)})")
        color = normalize_color(cell(row, "color"))
        size = normalize_size(cell(row, "size"))
        if not color:
            row_errors.append("warna kosong")
        elif len(color) > MAX_COLOR:
            row_errors.append(f"warna terlalu panjang (maksimal {MAX_COLOR} karakter)")
        if not size:
            row_errors.append("ukuran kosong")
        elif len(size) > MAX_SIZE:
            row_errors.append(f"ukuran terlalu panjang (maksimal {MAX_SIZE} karakter)")
        stock = 0
        raw_stock = cell(row, "stock")
        if not re.fullmatch(r"\d+", raw_stock):
            row_errors.append(f"stok '{raw_stock}' harus bilangan bulat 0 atau lebih")
        elif len(raw_stock.lstrip("0")) > 9 or int(raw_stock) > MAX_STOCK:  # length first: huge digit strings
            row_errors.append(f"stok terlalu besar (maksimal {MAX_STOCK})")
        else:
            stock = int(raw_stock)
        raw_active = cell(row, "active").lower()
        if raw_active and raw_active not in _TRUE | _FALSE:
            row_errors.append(f"kolom aktif '{raw_active}' harus ya atau tidak")
        description, image = cell(row, "description"), cell(row, "image_url")
        if len(description) > MAX_DESCRIPTION:
            row_errors.append(f"deskripsi terlalu panjang (maksimal {MAX_DESCRIPTION} karakter)")
        if len(image) > MAX_IMAGE_URL:
            row_errors.append(f"gambar terlalu panjang (maksimal {MAX_IMAGE_URL} karakter)")
        else:
            try:
                image = validate_image_url(image) or ""
            except ValueError as exc:
                row_errors.append(str(exc))

        if row_errors:
            errors.extend(RowError(number, message) for message in row_errors)
            continue

        key = name.casefold()
        product = products.get(key)
        if product is None:
            products[key] = ParsedProduct(
                name=name,
                category=category,
                gender=gender,
                price=price,
                description=description,
                image_url=image or None,
                is_active=None if not raw_active else raw_active in _TRUE,
            )
            first_row[key] = number
            product = products[key]
        else:
            # Every row of one Product must agree on what the Product is.
            for label, mine, theirs in (
                ("kategori", category, product.category),
                ("gender", gender, product.gender),
                ("harga", price, product.price),
            ):
                if mine != theirs:
                    errors.append(RowError(number, f"{label} berbeda dengan baris {first_row[key]} untuk Product '{name}'"))
            if description and product.description and description != product.description:
                errors.append(RowError(number, f"deskripsi berbeda dengan baris {first_row[key]} untuk Product '{name}'"))
            product.description = product.description or description
            product.image_url = product.image_url or image or None

        variant_key = (key, color, size)
        if variant_key in seen_variants:
            errors.append(
                RowError(number, f"Variant {color}/{size} untuk '{name}' sudah ada di baris {seen_variants[variant_key]}")
            )
            continue
        if len(product.variants) >= MAX_VARIANTS:
            errors.append(RowError(number, f"Product '{name}' punya lebih dari {MAX_VARIANTS} Variant"))
            continue
        seen_variants[variant_key] = number
        product.variants.append((color, size, stock))

    return ParsedCatalog(list(products.values()), errors)
