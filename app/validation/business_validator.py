# ¿Los datos tienen sentido operacional?

# Valida:

# stock negativo
# ventas negativas
# barcode vacío
# talles inválidos

from app.exceptions.validation_exception import (
    ValidationException
)


def validate_stock_value(
    stock
):

    if stock < 0:

        raise ValidationException(
            "Stock negativo detectado"
        )


def normalize_sales_value(
    sales
):

    if sales < 0:

        print(
            "[WARNING] "
            "Ventas negativas detectadas. "
            "Normalizando a 0."
        )

        return 0

    return sales


def validate_barcode(
    barcode
):

    if not barcode:

        raise ValidationException(
            "Barcode vacío"
        )


def validate_size(
    value
):

    if value is None:
        raise ValueError(
            "El talle es obligatorio"
        )

    text = str(
        value
    ).strip()

    if text == "":
        raise ValueError(
            "El talle es obligatorio"
        )

    invalid_values = [
        "nan",
        "none",
        "null"
    ]

    if text.lower() in invalid_values:
        raise ValueError(
            "El talle es obligatorio"
        )

    return True