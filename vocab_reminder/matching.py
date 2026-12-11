"""Forgiving check of a typed Vietnamese meaning against the saved one.

Deliberately lenient: accents, case and punctuation are ignored, any one of several
listed meanings is enough, and small typos or a shared keyword pass.
"""

import re
import unicodedata
from difflib import SequenceMatcher

# Very common Vietnamese function words that must not make a wrong answer pass.
STOPWORDS = {"la", "cua", "va", "mot", "nhung", "cac", "duoc", "thi", "rat", "con", "cai",
             "chiec", "su", "viec", "de", "den", "o", "trong", "bi", "se", "da", "dang"}


def normalize(text):
    """Lowercase, drop accents and punctuation, collapse spaces."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def alternatives(meaning):
    """Split 'chạy; vận hành (máy)' into separately acceptable meanings."""
    parts = re.split(r"[;,/|\n()]|\bhoặc\b", meaning, flags=re.IGNORECASE)
    result = [normalize(p) for p in parts]
    result.append(normalize(meaning))
    return [p for p in dict.fromkeys(result) if p]


def keywords(text):
    return [w for w in text.split() if w not in STOPWORDS] or text.split()


def tokens_match(a, b):
    return a == b or (len(a) >= 4 and len(b) >= 4 and SequenceMatcher(None, a, b).ratio() >= 0.85)


def is_close(answer, meaning):
    """True when the typed answer is close enough to any acceptable meaning."""
    typed = normalize(answer)
    if not typed:
        return False
    typed_keys = keywords(typed)
    for alt in alternatives(meaning):
        if typed == alt:
            return True
        alt_keys = keywords(alt)
        shared = sum(any(tokens_match(t, k) for t in typed_keys) for k in alt_keys)
        if shared and shared / len(alt_keys) >= 0.5:
            return True
    return False
