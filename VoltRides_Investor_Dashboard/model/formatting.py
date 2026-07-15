from __future__ import annotations


def pkr(value: float, decimals: int = 1) -> str:
    sign = "(" if value < 0 else ""
    close = ")" if value < 0 else ""
    amount = abs(value)
    if amount >= 1_000_000_000:
        return f"{sign}PKR {amount / 1_000_000_000:.{decimals}f}bn{close}"
    if amount >= 1_000_000:
        return f"{sign}PKR {amount / 1_000_000:.{decimals}f}m{close}"
    if amount >= 1_000:
        return f"{sign}PKR {amount / 1_000:.{decimals}f}k{close}"
    return f"{sign}PKR {amount:,.0f}{close}"


def pct(value: float, decimals: int = 1) -> str:
    return f"{value * 100:.{decimals}f}%"


def multiple(value: float, decimals: int = 1) -> str:
    return "—" if value != value else f"{value:.{decimals}f}x"


def years(value: float | None) -> str:
    if value is None:
        return "Not reached"
    return f"{value:.1f} years"
