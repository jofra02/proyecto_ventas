/**
 * Argentine tax ID validators (CUIT/DNI).
 * Mirrors backend/core/validators.py — keep in sync.
 */

const CUIT_MULTIPLIERS = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2];

const normalizeDigits = (value) => String(value ?? '').replace(/[\s\-\.]/g, '');

export const isValidCuit = (value) => {
    const digits = normalizeDigits(value);
    if (!/^\d{11}$/.test(digits)) return false;
    const body = digits.slice(0, 10);
    const check = parseInt(digits[10], 10);
    let total = 0;
    for (let i = 0; i < 10; i++) {
        total += parseInt(body[i], 10) * CUIT_MULTIPLIERS[i];
    }
    let expected = 11 - (total % 11);
    if (expected === 11) expected = 0;
    else if (expected === 10) return false;
    return check === expected;
};

export const isValidDni = (value) => {
    const digits = normalizeDigits(value);
    return /^\d{7,8}$/.test(digits);
};

/** Empty string / null is considered valid (tax_id is optional). */
export const isValidTaxId = (value) => {
    if (value === null || value === undefined || value === '') return true;
    const digits = normalizeDigits(value);
    if (digits.length === 11) return isValidCuit(value);
    if (digits.length === 7 || digits.length === 8) return isValidDni(value);
    return false;
};

/** Formats an 11-digit CUIT as XX-XXXXXXXX-X. Returns the input unchanged if invalid. */
export const formatCuit = (value) => {
    const digits = normalizeDigits(value);
    if (digits.length !== 11) return value;
    return `${digits.slice(0, 2)}-${digits.slice(2, 10)}-${digits.slice(10)}`;
};
