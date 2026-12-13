
from django import template
from decimal import Decimal, InvalidOperation

register = template.Library()


@register.filter
def vnd(value):
    """
    Hiển thị tiền Việt Nam:
    5000000 -> 5.000.000
    150000 -> 150.000
    """

    if value is None:
        return "0"

    try:
        number = Decimal(str(value))

        # Không làm tròn mất phần thập phân nếu có giá trị lẻ.
        if number == number.to_integral_value():
            return f"{int(number):,}".replace(",", ".")

        formatted = f"{number:,.2f}"

        return (
            formatted
            .replace(",", "_")
            .replace(".", ",")
            .replace("_", ".")
        )

    except (InvalidOperation, ValueError, TypeError):
        return value
