"""Normalise tickers and fiscal-year labels."""
import re

import pandas as pd

PARSE_ERROR = "PARSE_ERROR"
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
_TICKER_RE = re.compile(r"^[A-Z0-9&-]{2,12}$")


def _full_year(y: str) -> int:
    """Expand 2-digit years: 00-69 -> 20xx, 70-99 -> 19xx."""
    n = int(y)
    return n if n >= 100 else (2000 + n if n < 70 else 1900 + n)


def normalize_ticker(raw):
    """Return clean NSE ticker or None if invalid (DQ-08: 2-12 chars, A-Z 0-9 & -)."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    t = str(raw).strip().upper()
    return t if _TICKER_RE.match(t) else None


def normalize_year(raw) -> str:
    """Return YYYY-MM or PARSE_ERROR."""
    s = str(raw).strip()
    if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", s):
        return s
    m = re.fullmatch(r"(\d{4})(?:\.0)?", s)
    if m:
        return f"{m[1]}-03"
    m = re.fullmatch(r"FY\s*-?(\d{2}|\d{4})", s, re.I)
    if m:
        return f"{_full_year(m[1])}-03"
    m = re.fullmatch(r"([A-Za-z]{3})[A-Za-z]*[\s-]+(\d{2}|\d{4})(?:\s+\d{1,2}m?)?", s)
    if m and m[1].title() in MONTHS:
        return f"{_full_year(m[2])}-{MONTHS[m[1].title()]:02d}"
    return PARSE_ERROR