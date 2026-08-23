"""
Argentine tax ID validators (CUIT/DNI).
- CUIT: 11 digits, with mod-11 check digit. Format may include dashes (XX-XXXXXXXX-X) or be plain digits.
- DNI: 7-8 digits, no checksum.
"""
import re

_CUIT_MULTIPLIERS = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)


class TaxIdValidationError(ValueError):
    pass


def _normalize_digits(value: str) -> str:
    """Strip dashes, dots and spaces; return digits only."""
    if value is None:
        raise TaxIdValidationError("Tax ID is required")
    return re.sub(r"[\s\-\.]", "", str(value))


def validate_cuit(value: str) -> str:
    """
    Validates an Argentine CUIT/CUIL. Accepts with or without dashes.
    Returns the normalized 11-digit string. Raises TaxIdValidationError on invalid input.
    """
    digits = _normalize_digits(value)
    if not digits.isdigit():
        raise TaxIdValidationError("CUIT must contain only digits (and optional dashes)")
    if len(digits) != 11:
        raise TaxIdValidationError("CUIT must have 11 digits")

    # Verify check digit (mod 11)
    body = digits[:10]
    check = int(digits[10])
    total = sum(int(d) * m for d, m in zip(body, _CUIT_MULTIPLIERS))
    remainder = total % 11
    expected = 11 - remainder
    if expected == 11:
        expected = 0
    elif expected == 10:
        # Per AFIP, this case is rare and historically remapped; treat as invalid.
        raise TaxIdValidationError("Invalid CUIT check digit")
    if check != expected:
        raise TaxIdValidationError("Invalid CUIT check digit")
    return digits


def validate_dni(value: str) -> str:
    """
    Validates an Argentine DNI: 7 or 8 digits.
    Returns the normalized digits string.
    """
    digits = _normalize_digits(value)
    if not digits.isdigit():
        raise TaxIdValidationError("DNI must contain only digits")
    if len(digits) not in (7, 8):
        raise TaxIdValidationError("DNI must have 7 or 8 digits")
    return digits


def validate_tax_id(value: str | None) -> str | None:
    """
    Accepts None / empty (returns None — tax_id is optional on Customer).
    For non-empty values: tries CUIT first (11 digits), then DNI (7-8 digits).
    Raises TaxIdValidationError if the value is non-empty but matches neither format.
    """
    if value is None or value == "":
        return None
    digits = _normalize_digits(value)
    if len(digits) == 11:
        return validate_cuit(value)
    if len(digits) in (7, 8):
        return validate_dni(value)
    raise TaxIdValidationError(
        "tax_id must be a valid CUIT (11 digits) or DNI (7-8 digits)"
    )
