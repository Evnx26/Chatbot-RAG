import re
import unicodedata


def normalize_color(value: str) -> str:
    """Canonical color: lowercase, single spaces. Matches the CHECK in migration 0003."""
    return re.sub(r"\s+", " ", value).strip().lower()


def normalize_size(value: str) -> str:
    """Canonical size: uppercase, single spaces ("all size" becomes "ALL SIZE")."""
    return re.sub(r"\s+", " ", value).strip().upper()


def slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-") or "product"


class PriceError(ValueError):
    pass


_THOUSANDS = re.compile(r"^\d{1,3}([.,]\d{3})+$")  # 149.000 / 1,500 / 1.250.000
_WHOLE = re.compile(r"^\d+$")
_ZERO_DECIMALS = re.compile(r"^(\d+)[.,]0+$")  # 149000.00 / 149000,00


def parse_price(raw: str) -> int:
    """Whole rupiah from what people actually type: 'Rp149.000', '149.000', '149000'.

    The dot is a thousands separator in Indonesian (and the delimiter of the CSV may be a
    semicolon for the same reason), so '149.000' is one hundred forty-nine thousand, not 149.
    Anything with real decimals is rejected rather than rounded.
    """
    cleaned = re.sub(r"(?i)^\s*(rp|idr)\.?", "", raw.replace(" ", " "))
    cleaned = cleaned.replace(" ", "").strip()
    if _WHOLE.match(cleaned):
        return int(cleaned)
    if _THOUSANDS.match(cleaned):
        return int(re.sub(r"[.,]", "", cleaned))
    zero_decimals = _ZERO_DECIMALS.match(cleaned)
    if zero_decimals:
        return int(zero_decimals.group(1))
    raise PriceError("harga harus bilangan bulat rupiah, misalnya 149000 atau Rp149.000")


def format_rupiah(amount: int) -> str:
    """149000 -> 'Rp149.000'. Used wherever a price reaches a human or the bot's prompt."""
    return "Rp" + f"{amount:,}".replace(",", ".")
