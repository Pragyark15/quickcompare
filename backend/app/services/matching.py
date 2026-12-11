"""Decide whether two listings from different platforms are the same product.

Rule: pack size must be identical, variant words must not conflict, and the
remaining words must be similar enough. A wrong match shows a wrong price, so
the matcher prefers "no match" when unsure.
"""
import re
from dataclasses import dataclass

UNITS = {
    "ml": ("ml", 1), "l": ("ml", 1000), "ltr": ("ml", 1000), "litre": ("ml", 1000), "liter": ("ml", 1000),
    "g": ("g", 1), "gm": ("g", 1), "gms": ("g", 1), "gram": ("g", 1), "grams": ("g", 1),
    "kg": ("g", 1000), "kgs": ("g", 1000),
}
SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*(" + "|".join(sorted(UNITS, key=len, reverse=True)) + r")\b")
MULTI = re.compile(r"(?:pack of\s*(\d+)|(\d+)\s*x\s*(?=\d))")
SYNONYMS = {"aashirwad": "aashirvaad", "ashirvad": "aashirvaad", "doodh": "milk", "namak": "salt", "wheat": "atta"}
# Words that do not change which product it is.
NOISE = {"pouch", "pack", "packet", "bottle", "fresh", "iodised", "iodized", "refined", "instant", "whole", "the", "of", "chakki", "vacuum", "evaporated"}
# Words that DO change which product it is.
VARIANTS = {"toned", "full", "cream", "taaza", "gold", "slim", "lite", "masala", "atta", "multigrain", "sunflower", "mustard", "soyabean", "groundnut", "rock", "oats"}


@dataclass(frozen=True)
class Parsed:
    words: frozenset
    size: tuple | None  # (base unit, amount per pack, number of packs)


def parse(title: str) -> Parsed:
    text = title.lower()
    packs = 1
    if multi := MULTI.search(text):
        packs = int(multi.group(1) or multi.group(2))
        text = text[: multi.start()] + " " + text[multi.end():]
    size = None
    if match := SIZE.search(text):
        unit, factor = UNITS[match.group(2)]
        size = (unit, round(float(match.group(1)) * factor, 3), packs)
        text = text[: match.start()] + " " + text[match.end():]
    words = {SYNONYMS.get(w, w) for w in re.findall(r"[a-z]+", text)}
    return Parsed(frozenset(words - NOISE), size)


def similarity(a: str, b: str) -> float:
    """0.0 means definitely different; 1.0 means identical after normalising."""
    x, y = parse(a), parse(b)
    if x.size is None or x.size != y.size or not x.words or not y.words:
        return 0.0
    difference = x.words ^ y.words
    # "atta noodles" vs "noodles", or "toned" vs "full cream" -> different products.
    # "atta" is the product itself when both titles have it, so only differences count.
    if difference & VARIANTS:
        return 0.0
    return len(x.words & y.words) / len(x.words | y.words)


def best_match(title: str, candidates, threshold: float = 0.6):
    """candidates: iterable of objects with a .name. Returns the best one or None."""
    scored = [(similarity(title, c.name), c) for c in candidates]
    score, candidate = max(scored, key=lambda pair: pair[0], default=(0.0, None))
    return candidate if score >= threshold else None
