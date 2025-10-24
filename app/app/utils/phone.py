from typing import Optional

DEFAULT_MOBILE_DIGITS = 10


def _only_digits(raw: Optional[str]) -> str:
    return "".join(ch for ch in (raw or "") if ch.isdigit())


def normalize_phone_number(raw: str, digits: int = DEFAULT_MOBILE_DIGITS) -> str:
    """
    Normalize a phone number by stripping non-digits and returning the last `digits`.
    Raises ValueError if there are not enough digits to satisfy the length.
    """
    cleaned = _only_digits(raw)
    if not cleaned:
        raise ValueError("Phone number is required.")

    if len(cleaned) < digits:
        raise ValueError(f"Phone number must contain at least {digits} digits.")

    return cleaned[-digits:]


def is_probable_phone_query(raw: Optional[str]) -> bool:
    """
    Decide whether a free-form search string should be treated as a phone query.
    """
    cleaned = _only_digits(raw)
    return len(cleaned) >= 7
