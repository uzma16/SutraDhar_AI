from django.utils import timezone


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    """Clamp a numeric value into an inclusive range."""
    return max(low, min(high, value))


def rounded(value: float, digits: int = 1) -> float:
    return round(float(value), digits)


def percentage(part: float, whole: float) -> float:
    """Safe percentage helper; returns 0 when the denominator is zero."""
    if not whole or whole <= 0:
        return 0.0
    return (part / whole) * 100.0


def risk_classification(score: float) -> str:
    """Prototype classification only, not an official government scale."""
    if score <= 25:
        return "LOW"
    if score <= 50:
        return "MODERATE"
    if score <= 75:
        return "HIGH"
    return "CRITICAL"


def now_iso() -> str:
    return timezone.now().isoformat()