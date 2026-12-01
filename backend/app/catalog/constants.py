"""Fixed vocabulary of the catalog. The same values are enforced by CHECK constraints in
migration 0003, so a typo can never become a new category."""

CATEGORIES = ("baju", "celana", "rok", "aksesoris")
GENDERS = ("pria", "wanita", "unisex")

# Size limits shared by the API schemas and the CSV importer, so a file cannot store what the
# API would refuse (and the integer columns cannot overflow).
MAX_NAME = 120
MAX_COLOR = 40
MAX_SIZE = 20
MAX_DESCRIPTION = 2000
MAX_IMAGE_URL = 500
MAX_PRICE = 100_000_000
MAX_STOCK = 1_000_000
MAX_VARIANTS = 200

# A Variant with this much stock or less (but not zero) is shown as "tinggal sedikit".
LOW_STOCK_MAX = 5

AVAILABLE = "tersedia"
LOW = "tinggal sedikit"
SOLD_OUT = "habis"


def availability(stock: int) -> str:
    """What a Visitor may know about stock: a label, never the exact number."""
    if stock <= 0:
        return SOLD_OUT
    if stock <= LOW_STOCK_MAX:
        return LOW
    return AVAILABLE
