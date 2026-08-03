# ¿Las columnas existen?

# Valida:
#  columnas obligatorias.
from app.exceptions.validation_exception import (
    ValidationException
)


def validate_required_columns(
    dataframe,
    required_columns
):

    missing_columns = []

    for column in required_columns:

        if column not in dataframe.columns:

            missing_columns.append(
                column
            )

    if missing_columns:

        raise ValidationException(

            f"Columnas faltantes: "
            f"{missing_columns}"
        )