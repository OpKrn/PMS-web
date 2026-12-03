"""Formatting helpers shared by the routes and the templates."""


def indian_group(value):
    """Format an integer with Indian digit grouping: 1234567 -> 12,34,567."""
    value = int(value)
    sign = "-" if value < 0 else ""
    digits = str(abs(value))
    if len(digits) <= 3:
        return sign + digits
    head, tail = digits[:-3], digits[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return sign + ",".join(parts) + "," + tail


def inr(value):
    """Rupee string with Indian grouping, rounded to the rupee."""
    return "\u20b9 " + indian_group(round(float(value)))
