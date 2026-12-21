"""Pure parsing helpers for the price scraper (no Django, easy to test)."""
import json
import re
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup

PACK_RE = re.compile(
    r"(?:(\d+)\s*[xX\u00d7]\s*)?(\d+(?:\.\d+)?)\s*"
    r"(kgs|kg|gms|gm|grams|gram|g|ml|ltrs|ltr|litres|litre|liters|liter|l|pcs|pc|pieces|piece)\b",
    re.IGNORECASE,
)

# unit text -> (our unit, multiplier)
UNIT_MAP = {
    "kg": ("g", 1000), "kgs": ("g", 1000),
    "g": ("g", 1), "gm": ("g", 1), "gms": ("g", 1), "gram": ("g", 1), "grams": ("g", 1),
    "ml": ("ml", 1),
    "l": ("ml", 1000), "ltr": ("ml", 1000), "ltrs": ("ml", 1000),
    "litre": ("ml", 1000), "litres": ("ml", 1000), "liter": ("ml", 1000), "liters": ("ml", 1000),
    "pc": ("pc", 1), "pcs": ("pc", 1), "piece": ("pc", 1), "pieces": ("pc", 1),
}


def parse_pack(name):
    """'LuLu White Rice 5 kg' -> (Decimal('5000'), 'g'); '2 x 500 g' -> (1000, 'g'). None if no size found."""
    matches = list(PACK_RE.finditer(name or ""))
    if not matches:
        return None
    m = matches[-1]  # the pack size is normally at the end of the product name
    count = int(m.group(1)) if m.group(1) else 1
    unit, factor = UNIT_MAP[m.group(3).lower()]
    return Decimal(m.group(2)) * factor * count, unit


def _find_product(node):
    if isinstance(node, list):
        for item in node:
            found = _find_product(item)
            if found:
                return found
    elif isinstance(node, dict):
        kind = node.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if "Product" in kinds:
            return node
        for value in node.values():
            if isinstance(value, (list, dict)):
                found = _find_product(value)
                if found:
                    return found
    return None


def _offer(offers):
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    if not isinstance(offers, dict):
        return None, None
    price = offers.get("price")
    if price in (None, ""):
        price = offers.get("lowPrice")
    return price, offers.get("priceCurrency")


def parse_product_page(html):
    """Return {'name', 'price' (Decimal BHD), 'source'} or None.
    Tries schema.org JSON-LD first, then falls back to the first 'x.xxx BHD' in the page text."""
    soup = BeautifulSoup(html, "html.parser")

    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        product = _find_product(data)
        if not product:
            continue
        price, currency = _offer(product.get("offers"))
        if price is None or (currency and currency.upper() != "BHD"):
            continue
        try:
            value = Decimal(str(price)).quantize(Decimal("0.001"))
        except InvalidOperation:
            continue
        return {"name": product.get("name"), "price": value, "source": "json-ld"}

    text = soup.get_text(" ", strip=True)
    match = re.search(r"(\d+\.\d{3})\s*BHD", text)
    if not match:
        return None
    heading = soup.find("h1")
    og = soup.find("meta", property="og:title")
    name = (
        heading.get_text(" ", strip=True) if heading
        else og["content"] if og and og.get("content")
        else soup.title.get_text(strip=True) if soup.title else None
    )
    return {"name": name, "price": Decimal(match.group(1)), "source": "page text"}