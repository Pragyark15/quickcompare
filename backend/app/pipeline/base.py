from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


class SourceError(Exception):
    """Raised when a source cannot be read. Old prices are kept."""


class BlockedError(SourceError):
    """The site refused us (403, CAPTCHA, robots.txt). We stop; we never try to get around it."""


@dataclass(frozen=True)
class RawListing:
    external_id: str
    title: str
    price: Decimal
    mrp: Decimal | None = None
    available: bool = True
    image_url: str = ""


def to_money(value) -> Decimal | None:
    """Accepts 34, "34", "₹1,265.50", "Rs. 40"."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).replace("₹", "").replace(",", "").replace("Rs.", "").replace("Rs", "").strip()
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    return number if number.is_finite() and 0 < number <= 1_000_000 else None


def to_listing(item: dict, fields: dict | None = None) -> RawListing | None:
    """Validate one JSON object. `fields` maps our names to the source's names."""
    fields = fields or {}
    get = lambda key: item.get(fields.get(key, key))  # noqa: E731
    external_id, title, price = get("id"), get("title"), to_money(get("price"))
    if external_id in (None, "") or not title or price is None:
        return None
    available = get("available")
    return RawListing(
        external_id=str(external_id)[:100],
        title=str(title).strip()[:200],
        price=price,
        mrp=to_money(get("mrp")),
        available=True if available is None else str(available).lower() not in ("false", "0", "no", "out_of_stock"),
        image_url=str(get("image_url") or "")[:500],
    )


class Source:
    platform: str
    name: str

    def fetch(self) -> Iterable[RawListing]:
        raise NotImplementedError
